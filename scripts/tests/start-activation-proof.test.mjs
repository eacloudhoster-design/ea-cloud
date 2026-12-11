import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {copierFixture} from './helpers/copier-fixture.mjs';
test('one fresh authorization snapshot isolates many mentors, credentials, Stop and revoked licences',async()=>{
 const prior=process.env.EA_BOT_AUTHORIZATION_MODE;process.env.EA_BOT_AUTHORIZATION_MODE='authenticated';
 const f=await copierFixture({queryConcurrency:3});try{
  await f.engine.exec(`CREATE TABLE ea_bot_commands(id text PRIMARY KEY,owner_id int,action text,owner_credential_hash text);
  CREATE TABLE ea_bot_runtime(owner_id int PRIMARY KEY,command_id text,desired bool,state text,aliases jsonb DEFAULT '[]',expires_at timestamptz DEFAULT now()+interval '1 hour',updated_at timestamptz DEFAULT now());
  CREATE TABLE IF NOT EXISTS mt5_account_inventory_audit(id serial,account_id text,event text,observed_at timestamptz);`);
  for(let i=1;i<=12;i++){
   await f.db.insert(f.schema.usersTable).values({id:i,email:`mentor${i}@example.invalid`,password:'synthetic',firstName:'M',lastName:String(i),role:'mentor',status:'approved',robotName:`Mentor ${i} Bot`});
   await f.db.insert(f.schema.appAccessTable).values({id:100+i,email:`client${i}@example.invalid`,password:`synthetic-${i}`,firstName:'C',lastName:String(i),status:'approved',mentorId:i,licenseKey:`licence-${i}`});
   await f.db.insert(f.schema.licensesTable).values({key:`licence-${i}`,mentorId:i,clientName:`Client ${i}`,duration:"1year",clientEmail:`client${i}@example.invalid`,status:'active'});
   await f.db.insert(f.schema.clientSettingsTable).values({clientId:100+i,mt5Login:String(1000+i),mt5Server:'FixtureBroker',mt5Connected:true});
   await f.db.insert(f.schema.mentorCopyPoliciesTable).values({mentorId:i,clientId:100+i,enabled:true,lotMode:'fixed',fixedLotSize:'0.01',allocationPercent:'100',maxLotSize:'0.01',maxExposureLots:'0.02',maxOpenTrades:2,maxDailyDrawdown:'1'});
   await f.engine.query("INSERT INTO mt5_account_inventory(id,login,server,owner_kind,owner_id,account_role,state,verified_at,account_mode) VALUES($1,$2,'FixtureBroker','mentor',$3,'mentor','linked',now(),$4),($5,$6,'FixtureBroker','client',$7,'client','linked',now(),$4)",[`m${i}`,String(2000+i),i,i%2?'demo':'live',`c${i}`,String(1000+i),100+i]);
   await f.engine.query("INSERT INTO mt5_account_inventory_audit(account_id,event,observed_at) VALUES($1,'selected',now())",[`m${i}`]);
   await f.engine.query("INSERT INTO ea_bot_commands VALUES($1,$2,'start',$3)",[`command-${i}`,100+i,createHash('sha256').update(`synthetic-${i}`).digest('hex')]);
   await f.engine.query("INSERT INTO ea_bot_runtime(owner_id,command_id,desired,state) VALUES($1,$2,true,'active')",[100+i,`command-${i}`]);
  }
  f.setDatabaseLatency(100);
  const started=performance.now();const results=await Promise.all(Array.from({length:12},(_,i)=>f.api.runBotHostCommand({action:'authorize',id:`command-${i+1}`,ownerId:101+i})));
  assert.equal(f.databaseRequests(),12,'Exactly one database query per fresh owner proof');
  for(let i=1;i<=12;i++){const v=results[i-1];assert.equal(v.mentor_id,i);assert.equal(v.sourceBotName,`Mentor ${i} Bot`);assert.deepEqual(v.owned,[{login:String(1000+i),server:'FixtureBroker'}]);assert.deepEqual(v.sources,[{login:String(2000+i),server:'FixtureBroker'}]);}
  console.log(JSON.stringify({kind:'simulation_not_broker',mentors:12,clients:12,query_round_trips:12,injected_query_latency_ms:100,query_concurrency:3,elapsed_ms:Math.round(performance.now()-started)}));
  f.setDatabaseLatency(0);
  const active=await f.api.runBotHostCommand({action:'active-owner-snapshots'});assert.equal(active.length,12);assert.ok(active.every(r=>r.proof.mentor_id===r.owner_id-100));
  await assert.rejects(f.api.runBotHostCommand({action:'authorize',id:'command-1',ownerId:102}),/OWNER_SESSION_UNAVAILABLE/);
  await f.engine.exec("UPDATE ea_bot_runtime SET desired=false WHERE owner_id=101");await assert.rejects(f.api.runBotHostCommand({action:'authorize',id:'command-1',ownerId:101}),/OWNER_SESSION_UNAVAILABLE/);
  await f.engine.exec("UPDATE licenses SET status='revoked' WHERE key='licence-2'");await assert.rejects(f.api.runBotHostCommand({action:'authorize',id:'command-2',ownerId:102}),/OWNER_ENTITLEMENT_UNAVAILABLE/);
  await f.engine.exec("UPDATE app_access SET password='changed' WHERE id=103");await assert.rejects(f.api.runBotHostCommand({action:'validate-active',id:'command-3',ownerId:103}),/OWNER_SESSION_UNAVAILABLE/);
  assert.equal((await f.api.runBotHostCommand({action:'authorize',id:'command-4',ownerId:104})).mentor_id,4,'One tenant failure does not interrupt another');
  await f.engine.exec("CREATE FUNCTION pg_advisory_xact_lock(integer) RETURNS void LANGUAGE SQL AS 'SELECT NULL::void';CREATE TABLE browser_sessions(token_hash text,account_id int,kind text,credential_hash text,expires_at timestamptz,absolute_expires_at timestamptz)");
  await f.engine.exec("INSERT INTO mt5_account_inventory(id,login,server,owner_kind,owner_id,account_role,state,account_mode) VALUES('second-owned','4004','FixtureBroker','client',104,'client','linked','live')");
  f.setDatabaseLatency(0);const owners=await f.api.runBotHostCommand({action:'copy-owners'});
  assert.equal(owners.protocol,'ea-fresh-copy-owners-v1');assert.equal(owners.accounts.length,10);assert.equal(owners.accounts.filter(a=>a.owner_id===104).length,2,'All originally owned active account sessions remain eligible');
  assert.ok(owners.accounts.every(a=>a.owner_id>=104&&a.owner_id<=112&&a.owner_kind==='client'));
  assert.ok(!JSON.stringify(owners).includes('synthetic-'),'Private ownership forwarding exposes no passwords');
  const cookie='b'.repeat(64),hash=createHash('sha256').update(cookie).digest('hex');
  await f.engine.query("INSERT INTO browser_sessions VALUES($1,104,'client',$2,now()+interval '1 hour',now()+interval '1 day')",[hash,createHash('sha256').update('synthetic-4').digest('hex')]);
  await f.engine.exec("UPDATE client_settings SET copying_enabled=true WHERE client_id=104;UPDATE ea_bot_runtime SET expires_at=now()+interval '1 hour',updated_at=now() WHERE owner_id=104");
  const reused=await f.api.queueBotSession({clientId:104,headers:{cookie:'ea_client_session='+cookie}},true);
  assert.equal(reused.commandId,'command-4');assert.equal(reused.state,'active');
  assert.equal((await f.engine.query('SELECT count(*)::int n FROM ea_bot_commands')).rows[0].n,12,'Repeated authenticated Start does not create another grant or reset copying');
  await f.engine.exec("ALTER TABLE ea_bot_commands ADD COLUMN session_hash text,ADD COLUMN state text,ADD COLUMN error_code text,ADD COLUMN consent_started_at timestamptz,ADD COLUMN updated_at timestamptz;ALTER TABLE ea_bot_runtime ADD COLUMN error_code text;CREATE TABLE scanner_execution_requests(id text,owner_id int,state text,error_code text,updated_at timestamptz)");
  await f.engine.exec("INSERT INTO scanner_execution_requests VALUES('own',104,'queued',NULL,now()),('peer',105,'queued',NULL,now())");
  const batch=await f.api.runBotHostCommand({action:'active-owner-snapshots'});assert.ok(batch.find(r=>r.owner_id===102).error);assert.ok(batch.find(r=>r.owner_id===103).error);assert.equal(batch.find(r=>r.owner_id===104).proof.mentor_id,4);
  const beat=await f.api.runBotHostCommand({action:'heartbeat-batch',sessions:[{owner_id:104,command_id:'command-4'},{owner_id:101,command_id:'command-1'},{owner_id:105,command_id:'wrong-command'}]});assert.equal(beat.updated,1,'Stopped or superseded rows cannot receive a readiness heartbeat');
  const scannerMode=process.env.EA_SCANNER_EXECUTION_QUEUE;process.env.EA_SCANNER_EXECUTION_QUEUE='1';
  const req={clientId:104,headers:{cookie:'ea_client_session='+cookie}};
  try{
   const stop=await f.api.queueBotSession(req,false);assert.equal(stop.state,'stop_requested');
   assert.equal((await f.engine.query('SELECT copying_enabled FROM client_settings WHERE client_id=104')).rows[0].copying_enabled,false);
   const scans=(await f.engine.query('SELECT id,state FROM scanner_execution_requests ORDER BY id')).rows;assert.deepEqual(scans,[{id:'own',state:'blocked'},{id:'peer',state:'queued'}]);
   const stop2=await f.api.queueBotSession(req,false,{},stop.commandId);assert.notEqual(stop2.commandId,stop.commandId,'Repeated Stop renews the fence');
   const late=await f.api.runBotHostCommand({action:'finish',id:stop.commandId,ownerId:104,state:'active',aliases:[],expiresAt:Date.now()/1000+60});assert.equal(late.applied,false);
   await f.engine.query("UPDATE ea_bot_runtime SET desired=false,state='held' WHERE owner_id=104");
   const held=await f.api.runBotHostCommand({action:'finish',id:stop2.commandId,ownerId:104,state:'active',aliases:[],expiresAt:Date.now()/1000+60});assert.equal(held.applied,false,'The same nonce cannot override a genuine recovery hold');
   const current=(await f.engine.query('SELECT command_id,desired FROM ea_bot_runtime WHERE owner_id=104')).rows[0];assert.equal(current.command_id,stop2.commandId);assert.equal(current.desired,false,'A late old completion cannot undo Stop');
   const start=await f.api.queueBotSession(req,true,{},stop2.commandId);assert.equal(start.state,'start_requested');
   const repeated=await f.api.queueBotSession(req,true,{},start.commandId);assert.equal(repeated.commandId,start.commandId,'Pending Start is reused without fabricating Running');assert.equal(repeated.state,'start_requested');
   assert.equal((await f.engine.query('SELECT copying_enabled FROM client_settings WHERE client_id=104')).rows[0].copying_enabled,false);
  }finally{if(scannerMode===undefined)delete process.env.EA_SCANNER_EXECUTION_QUEUE;else process.env.EA_SCANNER_EXECUTION_QUEUE=scannerMode;}


 }finally{await f.close();if(prior===undefined)delete process.env.EA_BOT_AUTHORIZATION_MODE;else process.env.EA_BOT_AUTHORIZATION_MODE=prior;}
});
