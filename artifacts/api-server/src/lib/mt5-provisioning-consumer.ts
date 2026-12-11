import {ProvisioningNotStartedError} from './mt5-provisioning-errors';
import {resolveAppSessionAccess} from "./app-session-access";
/** Inactive queue consumer contract. No SDK imports, endpoints or automatic startup.
 * A separately approved private supervisor must supply the dedicated-worker port.
 */
import {bindClientAccount} from "./bind-client-account";
import {pool} from "@workspace/db";
import {decryptMT5Password} from "./mt5-crypto";
import {readBoundAccount} from "./mt5-account-status";
export interface DedicatedWorkerPort {
 stopRetain?(requestId:string):Promise<void>;
 verifyNoAllocation?(requestId:string,login:string,server:string):Promise<boolean>;
 provisionDedicatedWorker(input:{requestId:string;ownerKind:"client"|"mentor";ownerId:number;broker:string;login:string;server:string;password:string;role:"client"|"mentor";accountMode:"demo"|"live"|"auto";executionEnabled:false;signal:AbortSignal}):Promise<void>;
}
// Raw pg rows use snake_case; the shared licence resolver consumes app DTO names.
const clientAccess=(row:any)=>({status:row.status,email:row.email,mentorId:row.mentor_id??row.mentorId??null,licenseKey:row.license_key??row.licenseKey??null});
export async function processNextProvisioning(port:DedicatedWorkerPort){
 if(process.env.MT5_SELF_SERVICE_PROVISIONING!=="1")throw Error("PROVISIONING_NOT_CONFIGURED");
 const db=await pool.connect();let row:any;
 try{
  await db.query("BEGIN");
  // Only queued intents are claimable. Crashed provisioning intents are NEVER retried.
  const result=await db.query("SELECT * FROM mt5_provisioning_requests WHERE state='queued' AND expires_at>now() ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1");row=result.rows[0];
  if(!row){await db.query("COMMIT");return {processed:false};}
  await db.query("UPDATE mt5_provisioning_requests SET state='provisioning',error_code=NULL,updated_at=now() WHERE id=$1",[row.id]);
  await db.query("INSERT INTO mt5_provisioning_audit(request_id,event) VALUES($1,'provisioning')",[row.id]);
  await db.query("COMMIT");
 }catch(e){await db.query("ROLLBACK");throw e;}finally{db.release();}
 let dispatched=false;
 const controller=new AbortController();let timer:ReturnType<typeof setTimeout>|undefined;
 try{
  // Revocation/mentor reassignment can occur after submission. Recheck at dispatch.
  const ownerResult=await pool.query(row.owner_kind==="client"?"SELECT * FROM app_access WHERE id=$1":"SELECT * FROM users WHERE id=$1",[row.owner_id]);
  const owner=ownerResult.rows[0];
  if(!owner)throw Error("OWNERSHIP_VERIFICATION_REQUIRED");
  if(row.owner_kind==="client"){
   const access=await resolveAppSessionAccess(clientAccess(owner));
   if("code" in access)throw Error("OWNERSHIP_VERIFICATION_REQUIRED");
  }else if(!["mentor","superadmin"].includes(owner.role) || !["active","approved"].includes(owner.status))throw Error("OWNERSHIP_VERIFICATION_REQUIRED");
  const authorizationSnapshot=JSON.stringify([owner.id,owner.status,owner.role??null,owner.mentorId??owner.mentor_id??null]);
  if(row.account_mode==="live" && process.env.MT5_LIVE_READONLY_ACCOUNTS!=="1")throw Error("OWNERSHIP_VERIFICATION_REQUIRED");
  const password=decryptMT5Password(row.encrypted_password);
  await Promise.race([
   (async()=>{
    dispatched=true;
    await port.provisionDedicatedWorker({requestId:row.id,ownerKind:row.owner_kind,ownerId:row.owner_id,broker:row.broker,login:row.login,server:row.server,password,role:row.account_role==="master"?"mentor":"client",accountMode:row.account_mode??"demo",executionEnabled:false,signal:controller.signal});
    if(controller.signal.aborted)throw Error("PROVISIONING_OUTCOME_UNCERTAIN");
    const proof=await readBoundAccount(row.login,row.server,password,{kind:row.owner_kind,id:row.owner_id});
    const currentResult=await pool.query(row.owner_kind==="client"?"SELECT * FROM app_access WHERE id=$1":"SELECT * FROM users WHERE id=$1",[row.owner_id]);
    const current=currentResult.rows[0];
    if(!current || authorizationSnapshot!==JSON.stringify([current.id,current.status,current.role??null,current.mentorId??current.mentor_id??null]))throw Error("OWNERSHIP_VERIFICATION_REQUIRED");
    if(row.owner_kind==="client" && "code" in await resolveAppSessionAccess(clientAccess(current)))throw Error("OWNERSHIP_VERIFICATION_REQUIRED");
    if(controller.signal.aborted || (row.account_mode!=="auto" && proof.account_mode!==(row.account_mode??"demo")) || proof.broker!==row.broker || proof.role!==(row.account_role==="master"?"mentor":"client") || proof.execution_enabled!==false || proof.read_only!==true)throw Error("PROVISIONING_OUTCOME_UNCERTAIN");
    if(proof.account_mode==='live' && process.env.MT5_LIVE_READONLY_ACCOUNTS!=='1')throw Error('OWNERSHIP_VERIFICATION_REQUIRED');
    await pool.query("UPDATE mt5_provisioning_requests SET account_mode=$2 WHERE id=$1 AND state='provisioning'",[row.id,proof.account_mode]);
    if(row.owner_kind==='mentor'){
      const {linkOwnedAccount,selectOwnedAccount}=await import('./mt5-account-inventory');
      const owner={kind:'mentor' as const,id:row.owner_id};const linked=await linkOwnedAccount(owner,{login:row.login,server:row.server,password,broker:row.broker});await selectOwnedAccount(owner,linked.id);
    }
    if(row.owner_kind==="client"){
      await bindClientAccount(row.owner_id,{login:row.login,server:row.server,broker:row.broker},row.encrypted_password,{pauseCopying:true,signal:controller.signal});
    }

   })(),
   new Promise<never>((_,reject)=>{timer=setTimeout(()=>{controller.abort();reject(Error("PROVISIONING_OUTCOME_UNCERTAIN"));},420000);})
  ]);
  // Only fresh read-only proof + authorized profile binding can finish client onboarding.
  const state="connected";
  await pool.query("WITH changed AS (UPDATE mt5_provisioning_requests SET state=$2,error_code=NULL,encrypted_password=NULL,updated_at=now() WHERE id=$1 AND state='provisioning' RETURNING id) INSERT INTO mt5_provisioning_audit(request_id,event) SELECT id,$2 FROM changed",[row.id,state]);
  return {processed:true,state,executionEnabled:false};
 }catch(error){
  controller.abort();
  if(!dispatched){
   const code=error instanceof Error && error.message==="OWNERSHIP_VERIFICATION_REQUIRED"?"OWNERSHIP_VERIFICATION_REQUIRED":"PROVISIONING_NOT_STARTED";
   await pool.query("WITH changed AS (UPDATE mt5_provisioning_requests SET state='failed',error_code=$2,encrypted_password=NULL,updated_at=now() WHERE id=$1 AND state='provisioning' RETURNING id) INSERT INTO mt5_provisioning_audit(request_id,event) SELECT id,'failed_before_allocation' FROM changed",[row.id,code]);
   return {processed:true,state:"failed",executionEnabled:false};
  }
  if(error instanceof ProvisioningNotStartedError){
   const deferred=['PROVISIONING_CAPACITY_UNAVAILABLE','PROVISIONER_BUSY'].includes(error.message),state=deferred?'queued':'failed',code=error.message==='PROVISIONER_BUSY'?'PROVISIONING_CAPACITY_UNAVAILABLE':error.message;
   await pool.query("WITH changed AS (UPDATE mt5_provisioning_requests SET state=$2,error_code=$3,encrypted_password=CASE WHEN $4 THEN encrypted_password ELSE NULL END,updated_at=now() WHERE id=$1 AND state='provisioning' RETURNING id) INSERT INTO mt5_provisioning_audit(request_id,event) SELECT id,$5 FROM changed",[row.id,state,code,deferred,deferred?'capacity_deferred_no_allocation':'failed_before_allocation']);
   return {processed:true,state,executionEnabled:false};
  }
  if(port.stopRetain)try{await port.stopRetain(row.id);}catch{/* State stays uncertain and never automatically requeued. */}
  await pool.query("WITH changed AS (UPDATE mt5_provisioning_requests SET state='review_required',error_code='PROVISIONING_OUTCOME_UNCERTAIN',encrypted_password=NULL,updated_at=now() WHERE id=$1 AND state='provisioning' RETURNING id) INSERT INTO mt5_provisioning_audit(request_id,event) SELECT id,'review_required' FROM changed",[row.id]);
  return {processed:true,state:"review_required",executionEnabled:false};
 }finally{clearTimeout(timer);}
}
/** Explicit maintenance hook; no timer or service is installed here. */
export async function expireQueuedProvisioning(){
 await pool.query("UPDATE mt5_provisioning_requests SET state='failed',error_code='REQUEST_EXPIRED',encrypted_password=NULL,updated_at=now() WHERE state='queued' AND expires_at<=now()");
}
/** Recover abandoned supervisor claims without replaying provisioning or deleting resources. */
export async function recoverAbandonedProvisioning(port:DedicatedWorkerPort){
 const stale=await pool.query("SELECT id FROM mt5_provisioning_requests WHERE state='provisioning' AND updated_at<now()-interval '10 minutes' ORDER BY updated_at LIMIT 32");
 for(const row of stale.rows){
  if(port.stopRetain)try{await port.stopRetain(row.id);}catch{/* An uncertain read-only resource stays for operator review. */}
  await pool.query("WITH changed AS (UPDATE mt5_provisioning_requests SET state='review_required',error_code='PROVISIONING_OUTCOME_UNCERTAIN',encrypted_password=NULL,updated_at=now() WHERE id=$1 AND state='provisioning' AND updated_at<now()-interval '10 minutes' RETURNING id) INSERT INTO mt5_provisioning_audit(request_id,event) SELECT id,'review_required' FROM changed",[row.id]);
 }
 return stale.rows.length;
}


// A retry always uses a new, owner-submitted intent. A sealed request never
// starts a terminal again, even if its original HTTP submission arrives late.
export async function reconcileUnallocatedProvisioning(port:DedicatedWorkerPort){
 if(!port.verifyNoAllocation)return 0;
 const claimed=await pool.query(`
   WITH candidate AS (
     SELECT id FROM mt5_provisioning_requests
     WHERE state='review_required' AND encrypted_password IS NULL
       AND updated_at < now()-interval '10 minutes'
       AND (reconciliation_checked_at IS NULL OR reconciliation_checked_at < now()-interval '30 minutes')
     ORDER BY reconciliation_checked_at NULLS FIRST, updated_at, id
     LIMIT 1 FOR UPDATE SKIP LOCKED
   )
   UPDATE mt5_provisioning_requests AS request SET reconciliation_checked_at=now()
   FROM candidate WHERE request.id=candidate.id
   RETURNING request.id, request.login, request.server, request.updated_at::text AS version`);
 const row=claimed.rows[0];
 if(!row)return 0;
 try{if(!await port.verifyNoAllocation(row.id,row.login,row.server))return 0;}
 catch{return 0;}
 const changed=await pool.query(`
   WITH changed AS (
     UPDATE mt5_provisioning_requests
     SET state='failed',error_code='PROVISIONING_NOT_STARTED',updated_at=now()
     WHERE id=$1 AND state='review_required' AND encrypted_password IS NULL AND updated_at=$2
     RETURNING id
   )
   INSERT INTO mt5_provisioning_audit(request_id,event)
   SELECT id,'no_allocation_confirmed_retry_allowed' FROM changed RETURNING request_id`,[row.id,row.version]);
 return changed.rows.length;
}
