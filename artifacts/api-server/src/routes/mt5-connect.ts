import { isSupportedMt5Broker } from "../../../../lib/mt5-ui/supported-brokers.mjs";
import {selectedMentorAccount} from '../lib/mentor-source-account';
import {linkOwnedAccount,selectOwnedAccount,disconnectOwnedAccount} from '../lib/mt5-account-inventory';
import {ensureConnectionRequest,provisioningStatus,markProvisioningBound} from "../lib/mt5-provisioning";
import {encryptMT5Password,decryptMT5Password} from "../lib/mt5-crypto";
import {requireAuth} from "../middlewares/auth";
import {accountBindingFailure, readBoundAccount } from "../lib/mt5-account-status";
import { Router } from "express";
import { db, mt5ConnectionsTable, usersTable,clientSettingsTable,pool } from "@workspace/db";
import { eq, desc, and,ne,sql } from "drizzle-orm";

const router = Router();


// ─── POST /api/admin/mt5/connect ──────────────────────────────────────────────
// Proxies credentials to the external MT5 backend, then saves the result.
router.post("/admin/mt5/connect", requireAuth, async (req: any, res) => {
  try {
    const mentor = ["mentor","superadmin"].includes(req.userRole) ? {id:req.userId} : null;
    if (!mentor) { res.status(401).json({ error: "Unauthorized" }); return; }

    const { login, password, server } = req.body as {
      login?: unknown; password?: string; server?: string;
    };

    if (!login || !password || !server) {
      res.status(400).json({ error: "login, password, and server are required" }); return;
    }

    const loginNum = Number(login);
    if (!Number.isInteger(loginNum) || loginNum <= 0) {
      res.status(400).json({ error: "login must be a valid positive integer" }); return;
    }

    if(typeof password!=="string" || password.length>1024 || typeof server!=="string" || server.length>256 || !Number.isSafeInteger(loginNum)){res.status(400).json({error:"Invalid account credentials"});return;}
    if (req.body.broker !== undefined && !isSupportedMt5Broker(req.body.broker)) {
      res.status(422).json({code:"UNSUPPORTED_ACCOUNT_CONFIGURATION",connected:false,error:"This broker needs an approved private terminal profile before assignment"});return;
    }
    let account;
    try{account=await readBoundAccount(loginNum,server,password,{kind:'mentor',id:req.userId});}
    catch(e){const failure=accountBindingFailure(e);if(failure.code!=='ACCOUNT_NOT_ASSIGNED'){res.status(failure.status).json({code:failure.code,error:'Master account verification unavailable'});return;}
     try{const provisioning=await ensureConnectionRequest({kind:'mentor',id:req.userId},{login:String(loginNum),server,password,broker:req.body.broker});res.status(202).json({status:'provisioning',connected:false,executionEnabled:false,provisioning});}catch(error){const code=error instanceof Error&&['PROVISIONING_ALREADY_PENDING','PROVISIONING_REQUEST_CONFLICT','INVALID_PROVISIONING_REQUEST','PROVISIONING_NOT_CONFIGURED','OWNERSHIP_CONFIRMATION_REQUIRED'].includes(error.message)?error.message:'PROVISIONING_STORAGE_UNAVAILABLE';res.status(503).json({code,error:'Master account connection could not be prepared'});}return;}
    if(loginNum>2147483647){
      if(process.env.MT5_ACCOUNT_INVENTORY!=="1"){res.status(503).json({code:"ACCOUNT_MANAGEMENT_UNAVAILABLE",error:"Account inventory must be configured for this source login"});return;}
      const linked=await linkOwnedAccount({kind:"mentor",id:mentor.id},{login:String(loginNum),server,password,...(req.body.broker?{broker:req.body.broker}:{})});
      await selectOwnedAccount({kind:"mentor",id:mentor.id},linked.id);
      await markProvisioningBound({kind:"mentor",id:mentor.id},String(loginNum),server);
      res.setHeader("Cache-Control","no-store");res.json({status:"connected",id:linked.id,mt5Login:loginNum,server,balance:null,connectedAt:new Date().toISOString(),accountMode:linked.accountMode,executionEnabled:false});return;
    }
    if(req.body.broker!==undefined && req.body.broker!==account.broker){res.status(422).json({error:"Selected broker does not match verified account"});return;}
    if(account.role!=="mentor"){res.status(403).json({error:"A dedicated mentor-role worker is required"});return;}
    const saved=await db.transaction(async tx=>{
      await tx.execute(sql`SELECT pg_advisory_xact_lock(hashtext(${"ea-account:"+server+":"+loginNum}))`);
      if(process.env.MT5_ACCOUNT_INVENTORY==="1"){
       const claims=await tx.execute(sql`SELECT owner_kind,owner_id FROM mt5_account_inventory WHERE login=${String(loginNum)} AND server=${server}`);
       if(claims.rows.some((r:any)=>r.owner_kind!=="mentor"||r.owner_id!==mentor.id))return null;
      }
      const [receiver]=await tx.select({id:clientSettingsTable.id}).from(clientSettingsTable).where(and(eq(clientSettingsTable.mt5Login,String(loginNum)),eq(clientSettingsTable.mt5Server,server))).limit(1);
      if(receiver)return null;
      const [other]=await tx.select({id:mt5ConnectionsTable.id}).from(mt5ConnectionsTable).where(and(eq(mt5ConnectionsTable.mt5Login,loginNum),eq(mt5ConnectionsTable.mt5Server,server),ne(mt5ConnectionsTable.mentorId,mentor.id))).limit(1);
      if(other)return null;
      const [row]=await tx.insert(mt5ConnectionsTable).values({mentorId:mentor.id,mt5Login:loginNum,mt5Server:server,encryptedMt5Password:encryptMT5Password(password),balance:account.balance===null?null:String(account.balance),status:"connected",rawResponse:JSON.stringify({verified:true,accountMode:account.account_mode,executionEnabled:false})}).returning();return row;
    });
    if(!saved){res.status(409).json({error:"Account is already assigned to another mentor"});return;}
    try{await markProvisioningBound({kind:"mentor",id:mentor.id},String(loginNum),server);}catch{req.log.warn({code:"PROVISIONING_STATUS_UPDATE_UNAVAILABLE"},"Connection verified; provisioning status update pending");}
    res.setHeader("Cache-Control","no-store");
    res.json({status:"connected",id:saved.id,mt5Login:loginNum,server,balance:saved.balance,connectedAt:saved.connectedAt,accountMode:account.account_mode,executionEnabled:account.execution_enabled});
  } catch {res.status(503).json({error:"Account verification or storage temporarily unavailable"});}
});

// ─── GET /api/admin/mt5/connections ───────────────────────────────────────────
// List all connection attempts for the authenticated mentor (newest first).
router.get("/admin/mt5/connections", requireAuth, async (req: any, res) => {
  try {
    const mentor = ["mentor","superadmin"].includes(req.userRole) ? {id:req.userId} : null;
    if (!mentor) { res.status(401).json({ error: "Unauthorized" }); return; }

    const rows = await db
      .select({
        id: mt5ConnectionsTable.id,
        mt5Login: mt5ConnectionsTable.mt5Login,
        mt5Server: mt5ConnectionsTable.mt5Server,
        balance: mt5ConnectionsTable.balance,
        status: mt5ConnectionsTable.status,
        connectedAt: mt5ConnectionsTable.connectedAt,
      })
      .from(mt5ConnectionsTable)
      .where(eq(mt5ConnectionsTable.mentorId, mentor.id))
      .orderBy(desc(mt5ConnectionsTable.connectedAt))
      .limit(50);

    const inventory=process.env.MT5_ACCOUNT_INVENTORY==="1"?(await pool.query("SELECT id,login,server,state,verified_at FROM mt5_account_inventory WHERE owner_kind='mentor' AND owner_id=$1 AND login::numeric>2147483647 ORDER BY verified_at DESC LIMIT 50",[mentor.id])).rows.map((r:any)=>({id:r.id,mt5Login:Number(r.login),mt5Server:r.server,balance:null,status:r.state==='linked'?'connected':'disconnected',connectedAt:r.verified_at})):[];
    res.json([...rows,...inventory]);
  } catch (err) {
    req.log.error({ err }, "MT5GetConnections error");
    res.status(500).json({ error: "Internal server error" });
  }
});

router.get("/admin/mt5/status",requireAuth,async(req:any,res)=>{
 res.setHeader("Cache-Control","no-store");if(!["mentor","superadmin"].includes(req.userRole)){res.status(403).json({error:"Forbidden"});return;}
 try{
  const row=await selectedMentorAccount(req.userId);
  if(!row?.encryptedPassword){const jobs=process.env.MT5_SELF_SERVICE_PROVISIONING==='1'?await provisioningStatus({kind:'mentor',id:req.userId}):[];const job=jobs[0];res.json({connected:false,verified:false,connecting:!!job&&['queued','provisioning'].includes(job.state),code:'MENTOR_ACCOUNT_NOT_CONFIGURED',connectionCode:job?.errorCode??null,provisioningState:job?.state??null});return;}
  const proof=await readBoundAccount(row.login,row.server,decryptMT5Password(row.encryptedPassword),{kind:"mentor",id:req.userId});
  if(proof.role!=="mentor"||(row.broker&&row.broker!==proof.broker)||(row.accountMode&&row.accountMode!==proof.account_mode))throw Error();
  // Refresh only proof freshness after actual credential-bound broker verification.
  // Do not reconnect, replace credentials or alter the owner's selected account.
  if(process.env.MT5_ACCOUNT_INVENTORY==='1')await pool.query("UPDATE mt5_account_inventory SET verified_at=clock_timestamp() WHERE owner_kind='mentor' AND owner_id=$1 AND login=$2 AND server=$3 AND account_role='mentor' AND state='linked' AND account_mode=$4 AND broker=$5",[req.userId,String(proof.login),proof.server,proof.account_mode,proof.broker]);
  const {resolveAppSessionAccess}=await import('../lib/app-session-access');
  const clients=(await pool.query("SELECT a.status,a.email,a.mentor_id AS \"mentorId\",a.license_key AS \"licenseKey\" FROM app_access a JOIN client_settings c ON c.client_id=a.id WHERE c.mt5_connected=true")).rows;
  let connectedLicensedClients=0;for(const client of clients){const access=await resolveAppSessionAccess(client);if(!('code' in access)&&access.mentorId===req.userId)connectedLicensedClients++;}
  res.json({connected:true,verified:true,id:row.id,maskedLogin:'•••'+String(proof.login).slice(-3),balance:proof.balance,equity:proof.equity,connectedLicensedClients,login:proof.login,server:proof.server,broker:proof.broker,accountMode:proof.account_mode,executionEnabled:false,workerExecutionEnabled:proof.execution_enabled,readOnly:proof.read_only,observedAt:new Date().toISOString()});
 }catch{res.status(503).json({connected:false,verified:false,code:"MENTOR_VERIFICATION_UNAVAILABLE"});}
});
router.post("/admin/mt5/disconnect",requireAuth,async(req:any,res)=>{
 res.setHeader("Cache-Control","no-store");if(!["mentor","superadmin"].includes(req.userRole)){res.status(403).json({error:"Forbidden"});return;}
 const id=req.body?.id;
 if(typeof id==='string'&&/^[0-9a-f-]{36}$/i.test(id)){
  try{const result=await disconnectOwnedAccount({kind:'mentor',id:req.userId},id);res.json({...result,existingPositionsUnchanged:true});}catch{res.status(404).json({error:'Owned connection not found'});}return;
 }
 if(!Number.isSafeInteger(id)||id<=0){res.status(422).json({error:"Choose an owned connection"});return;}
 try{
  const disconnected=await db.transaction(async tx=>{
   const [row]=await tx.select().from(mt5ConnectionsTable).where(and(eq(mt5ConnectionsTable.id,id),eq(mt5ConnectionsTable.mentorId,req.userId))).limit(1).for("update");if(!row)return false;
   await tx.update(mt5ConnectionsTable).set({status:"disconnected"}).where(and(eq(mt5ConnectionsTable.mentorId,req.userId),eq(mt5ConnectionsTable.mt5Login,row.mt5Login),eq(mt5ConnectionsTable.mt5Server,row.mt5Server)));return true;
  });
  if(!disconnected){res.status(404).json({error:"Connection not found"});return;}
  res.json({connected:false,credentialsRetainedForReconciliation:true,existingPositionsUnchanged:true});
 }catch{res.status(503).json({error:"Disconnect not confirmed"});}
});
export default router;
