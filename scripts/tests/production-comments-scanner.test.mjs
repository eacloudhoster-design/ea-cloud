import {test} from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import {randomUUID,randomBytes,createHash} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {copierFixture} from './helpers/copier-fixture.mjs';

test('licensed mentor comments and scanner dispatch stay client scoped with stable replay identities',async()=>{
 const keys=['SESSION_SECRET','EA_MT5_MANAGEMENT_ONLY','EA_RELEASE_MODE','OBSERVER_MT5_VPS_URL','OBSERVER_MT5_VPS_TOKEN','OBSERVER_MT5_ACCOUNT_ASSIGNMENTS','OBSERVER_MT5_ACCOUNT_ASSIGNMENTS_SOURCE','OBSERVER_MT5_ATOMIC_SYNC'];
 const old=Object.fromEntries(keys.map(k=>[k,process.env[k]]));
 const requests=[];let snapshotAvailable=true,rejectionCode=0,legacyComment=true;
 const server=http.createServer(async(req,res)=>{
  let raw='';for await(const chunk of req)raw+=chunk;
  const body=JSON.parse(raw);
  if(req.url==='/observer/account-snapshot'){if(!snapshotAvailable){res.statusCode=503;res.end('{}');return;}res.setHeader('Content-Type','application/json');res.end(JSON.stringify({success:true,positions:[{ticket:String(1000+body.login),symbol:'EURUSD',price_open:1.101,comment:(body.login===1?'Alpha Bot':'Beta Bot')+ (legacyComment?'| EA Cloud':' | EA Cloud')}]}));return;}
  requests.push(body);
  assert.equal(req.url,'/observer/sync-position-verified');
  if(rejectionCode){res.setHeader('Content-Type','application/json');res.end(JSON.stringify({success:false,submission_started:false,data:{retcode:rejectionCode}}));return;}
  res.setHeader('Content-Type','application/json');
  res.end(JSON.stringify({success:true,simulation:false,account_mode:'demo',atomic_capabilities:{version:1,login:body.login,server:body.server,persistentJournal:true,absoluteTargets:true,pendingOrders:true},data:{ticket:String(1000+body.login),retcode:10009}}));
 });
 await new Promise(r=>server.listen(0,'127.0.0.1',r));let f;
 try{
  process.env.SESSION_SECRET=randomBytes(32).toString('hex');delete process.env.EA_RELEASE_MODE;delete process.env.OBSERVER_MT5_ACCOUNT_ASSIGNMENTS_SOURCE;process.env.EA_MT5_MANAGEMENT_ONLY='0';process.env.OBSERVER_MT5_ATOMIC_SYNC='1';
  process.env.OBSERVER_MT5_VPS_URL=`http://127.0.0.1:${server.address().port}`;process.env.OBSERVER_MT5_VPS_TOKEN='f'.repeat(64);
  process.env.OBSERVER_MT5_ACCOUNT_ASSIGNMENTS=JSON.stringify([1,2].map(login=>({login,server:'Synthetic',broker:'justmarkets',gatewayOrigin:process.env.OBSERVER_MT5_VPS_URL})));
  f=await copierFixture();const {db,schema:s,api}=f;
  assert.equal(api.formatTradeComment('Alpha Bot'),'Alpha Bot | EA Cloud');
  assert.throws(()=>api.formatTradeComment(''),/MENTOR_BOT_NAME_REQUIRED/);
  assert.ok(Buffer.byteLength(api.formatTradeComment('金'.repeat(30)))<=31);
  for(const id of [1,2]){
   await db.insert(s.usersTable).values({id,email:`mentor${id}@example.invalid`,password:'fixture',role:'mentor',status:'approved',robotName:id===1?'Alpha Bot':'Beta Bot'});
   await db.insert(s.appAccessTable).values({id,firstName:'Fixture',lastName:'Client',email:`client${id}@example.invalid`,mentorId:id,status:'approved',licenseKey:`FIXTURE${id}`});
   await db.insert(s.licensesTable).values({key:`FIXTURE${id}`,mentorId:id,clientName:'Fixture',clientEmail:`client${id}@example.invalid`,duration:'1month'});
   await db.insert(s.mentorCopyPoliciesTable).values({clientId:id,mentorId:id,enabled:true,lotMode:'fixed',fixedLotSize:'.01',allocationPercent:'100',maxLotSize:'.01',maxExposureLots:'.02',maxOpenTrades:2,maxDailyDrawdown:'1'});
   await db.insert(s.clientSettingsTable).values({clientId:id,mt5Login:String(id),mt5Server:'Synthetic',mt5Broker:'justmarkets',encryptedMt5Password:api.encryptMT5Password('synthetic'),mt5Connected:true,maxLotSize:'.01',maxOpenTrades:2,maxDailyDrawdown:'1'});
  }
  const input={scanId:randomUUID(),requestId:randomUUID(),lotSize:.01,positions:1,symbol:'EURUSD',direction:'BUY'};
  const plan={eligible:true,type:'MARKET',entry:1.1,stopLoss:1.09,takeProfit:1.13,reasons:[],quoteTimeMs:Date.now(),riskRewardRatio:3};
  const receipt=await api.executeScannerPlan(1,input,plan);assert.equal(receipt.outcomes[0].ticket,'1001');assert.equal(receipt.outcomes[0].executionPrice,1.101);assert.equal(receipt.outcomes[0].comment,'Alpha Bot| EA Cloud');
  await api.executeScannerPlan(1,{...input,requestId:randomUUID()},plan);
  legacyComment=false;const newReceipt=await api.executeScannerPlan(2,{...input,requestId:randomUUID()},plan);assert.equal(newReceipt.outcomes[0].comment,'Beta Bot | EA Cloud');
  assert.equal(requests.length,3);assert.equal(requests[0].sourceKey,requests[1].sourceKey);assert.notEqual(requests[0].sourceKey,requests[2].sourceKey);
  assert.equal(requests[0].mentorBotName,'Alpha Bot');assert.equal(requests[2].mentorBotName,'Beta Bot');assert.equal(requests[0].login,1);assert.equal(requests[2].login,2);
  assert.equal((await f.engine.query('SELECT count(*)::int AS n FROM trade_signals')).rows[0].n,0);
  await assert.rejects(api.executeScannerPlan(1,{...input,lotSize:.02},plan),/SCANNER_RISK_LIMIT_EXCEEDED/);
  snapshotAvailable=false;const beforeUncertain=requests.length;await assert.rejects(api.executeScannerPlan(1,{...input,scanId:randomUUID()},plan),error=>error.message==='SCANNER_EXECUTION_UNCERTAIN'&&error.confirmedOutcomes.length===1);assert.equal(requests.length,beforeUncertain+1);snapshotAvailable=true;
  rejectionCode=10016;await assert.rejects(api.executeScannerPlan(1,{...input,scanId:randomUUID()},plan),error=>error.message==='SCANNER_BROKER_REJECTED'&&error.publicReason.includes('10016'));rejectionCode=0;
  // Apply only the new technical queue schema to a disposable database.
  await f.engine.exec("CREATE TABLE scanner_reports(id uuid PRIMARY KEY,client_id integer,kind text,report jsonb,created_at timestamptz DEFAULT now()); CREATE TABLE browser_sessions(token_hash text PRIMARY KEY,account_id integer,kind text,credential_hash text,expires_at timestamptz,absolute_expires_at timestamptz)");
  await f.engine.exec(await readFile('migrations/20261128_bot_execution_commands.sql','utf8'));
  await f.engine.exec(await readFile('migrations/20261204_scanner_execution_queue.sql','utf8'));
  const cookie='f'.repeat(64),hash=createHash('sha256').update(cookie).digest('hex');
  const [{password}]= (await f.engine.query('SELECT password FROM app_access WHERE id=1')).rows;
  const credential=createHash('sha256').update(password).digest('hex');
  await f.engine.query("INSERT INTO browser_sessions VALUES($1,1,'client',$2,now()+interval '1 day',now()+interval '2 days')",[hash,credential]);
  await f.engine.query("INSERT INTO scanner_reports(id,client_id,kind,report) VALUES($1,1,'chart','{}')",[input.scanId]);
  const req={headers:{cookie:'ea_client_session='+cookie},scannerClientId:1,clientId:1};
  const queued=await api.queueScannerExecution(req,input,{mt5Login:'1',mt5Server:'Synthetic'});assert.equal(queued.httpStatus,202);
  const duplicate=await api.queueScannerExecution(req,{...input,requestId:randomUUID()},{mt5Login:'1',mt5Server:'Synthetic'});assert.equal(duplicate.body.requestId,input.requestId);
  await assert.rejects(api.queueScannerExecution(req,{...input,positions:2},{mt5Login:'1',mt5Server:'Synthetic'}),/CONFLICT/);
  assert.equal((await api.scannerExecutionStatus(2,input.requestId)).httpStatus,404);
  assert.equal((await f.engine.query('SELECT owner_credential_hash FROM scanner_execution_requests')).rows[0].owner_credential_hash,credential);
  const priorMode=process.env.EA_BOT_AUTHORIZATION_MODE,priorQueue=process.env.EA_SCANNER_EXECUTION_QUEUE;
  process.env.EA_BOT_AUTHORIZATION_MODE='authenticated';process.env.EA_SCANNER_EXECUTION_QUEUE='1';
  try{
   const start=await api.queueBotSession(req,true);
   const claim=await api.runBotHostCommand({action:'claim',id:start.commandId,ownerId:1});assert.equal(claim.claimed,true);
   const consent=(await f.engine.query('SELECT owner_credential_hash,consent_started_at FROM ea_bot_commands WHERE id=$1',[start.commandId])).rows[0];assert.equal(consent.owner_credential_hash,credential);assert.ok(consent.consent_started_at);
   await f.engine.query("UPDATE ea_bot_runtime SET state='active' WHERE owner_id=1");
   await f.engine.query('DELETE FROM browser_sessions WHERE token_hash=$1',[hash]);
   const proof=await api.runBotHostCommand({action:'validate-active',id:start.commandId,ownerId:1});assert.equal(proof.owner_id,1);assert.equal(proof.credentialHash,credential);
   await f.engine.query("UPDATE app_access SET password='changed' WHERE id=1");
   await assert.rejects(api.runBotHostCommand({action:'validate-active',id:start.commandId,ownerId:1}),/OWNER_SESSION_UNAVAILABLE/);
   await f.engine.query('UPDATE app_access SET password=$1 WHERE id=1',[password]);
   await f.engine.query("INSERT INTO browser_sessions VALUES($1,1,'client',$2,now()+interval '1 day',now()+interval '2 days')",[hash,credential]);
   await api.queueBotSession(req,false);
   const stopped=(await f.engine.query('SELECT state,error_code FROM scanner_execution_requests')).rows[0];assert.equal(stopped.state,'blocked');assert.equal(stopped.error_code,'STOP_REQUESTED');
  }finally{if(priorMode===undefined)delete process.env.EA_BOT_AUTHORIZATION_MODE;else process.env.EA_BOT_AUTHORIZATION_MODE=priorMode;if(priorQueue===undefined)delete process.env.EA_SCANNER_EXECUTION_QUEUE;else process.env.EA_SCANNER_EXECUTION_QUEUE=priorQueue;}
  process.env.EA_MT5_MANAGEMENT_ONLY='1';await assert.rejects(api.executeScannerPlan(1,input,plan),/MT5_EXECUTION_DISABLED/);
 }finally{await f?.close();await new Promise(r=>server.close(r));for(const k of keys)if(old[k]===undefined)delete process.env[k];else process.env[k]=old[k];}
});
