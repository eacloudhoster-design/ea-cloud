import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {copierFixture} from './helpers/copier-fixture.mjs';
test('one fresh authorization snapshot isolates many mentors, credentials, Stop and revoked licences',async()=>{
 const prior=process.env.EA_BOT_AUTHORIZATION_MODE;process.env.EA_BOT_AUTHORIZATION_MODE='authenticated';
 const f=await copierFixture({queryConcurrency:3});try{
  await f.engine.exec(`CREATE TABLE ea_bot_commands(id text PRIMARY KEY,owner_id int,action text,owner_credential_hash text);
  CREATE TABLE ea_bot_runtime(owner_id int PRIMARY KEY,command_id text,desired bool,state text);
  CREATE TABLE mt5_account_inventory_audit(id serial,account_id text,event text,observed_at timestamptz);`);
  for(let i=1;i<=12;i++){
   await f.db.insert(f.schema.usersTable).values({id:i,email:`mentor${i}@example.invalid`,password:'synthetic',firstName:'M',lastName:String(i),role:'mentor',status:'approved',robotName:`Mentor ${i} Bot`});
   await f.db.insert(f.schema.appAccessTable).values({id:100+i,email:`client${i}@example.invalid`,password:`synthetic-${i}`,firstName:'C',lastName:String(i),status:'approved',mentorId:i,licenseKey:`licence-${i}`});
   await f.db.insert(f.schema.licensesTable).values({key:`licence-${i}`,mentorId:i,clientName:`Client ${i}`,duration:"1year",clientEmail:`client${i}@example.invalid`,status:'active'});
   await f.db.insert(f.schema.clientSettingsTable).values({clientId:100+i,mt5Login:String(1000+i),mt5Server:'FixtureBroker',mt5Connected:true});
   await f.db.insert(f.schema.mentorCopyPoliciesTable).values({mentorId:i,clientId:100+i,enabled:true,lotMode:'fixed',fixedLotSize:'0.01',allocationPercent:'100',maxLotSize:'0.01',maxExposureLots:'0.02',maxOpenTrades:2,maxDailyDrawdown:'1'});
   await f.engine.query("INSERT INTO mt5_account_inventory(id,login,server,owner_kind,owner_id,account_role,state,verified_at,account_mode) VALUES($1,$2,'FixtureBroker','mentor',$3,'mentor','linked',now(),$4),($5,$6,'FixtureBroker','client',$7,'client','linked',now(),$4)",[`m${i}`,String(2000+i),i,i%2?'demo':'live',`c${i}`,String(1000+i),100+i]);
   await f.engine.query("INSERT INTO mt5_account_inventory_audit(account_id,event,observed_at) VALUES($1,'selected',now())",[`m${i}`]);
   await f.engine.query("INSERT INTO ea_bot_commands VALUES($1,$2,'start',$3)",[`command-${i}`,100+i,createHash('sha256').update(`synthetic-${i}`).digest('hex')]);
   await f.engine.query("INSERT INTO ea_bot_runtime VALUES($1,$2,true,'active')",[100+i,`command-${i}`]);
  }
  f.setDatabaseLatency(100);
  const started=performance.now();const results=await Promise.all(Array.from({length:12},(_,i)=>f.api.runBotHostCommand({action:'authorize',id:`command-${i+1}`,ownerId:101+i})));
  assert.equal(f.databaseRequests(),12,'Exactly one database query per fresh owner proof');
  for(let i=1;i<=12;i++){const v=results[i-1];assert.equal(v.mentor_id,i);assert.equal(v.sourceBotName,`Mentor ${i} Bot`);assert.deepEqual(v.owned,[{login:String(1000+i),server:'FixtureBroker'}]);assert.deepEqual(v.sources,[{login:String(2000+i),server:'FixtureBroker'}]);}
  console.log(JSON.stringify({kind:'simulation_not_broker',mentors:12,clients:12,query_round_trips:12,injected_query_latency_ms:100,query_concurrency:3,elapsed_ms:Math.round(performance.now()-started)}));
  f.setDatabaseLatency(0);
  await assert.rejects(f.api.runBotHostCommand({action:'authorize',id:'command-1',ownerId:102}),/OWNER_SESSION_UNAVAILABLE/);
  await f.engine.exec("UPDATE ea_bot_runtime SET desired=false WHERE owner_id=101");await assert.rejects(f.api.runBotHostCommand({action:'authorize',id:'command-1',ownerId:101}),/OWNER_SESSION_UNAVAILABLE/);
  await f.engine.exec("UPDATE licenses SET status='revoked' WHERE key='licence-2'");await assert.rejects(f.api.runBotHostCommand({action:'authorize',id:'command-2',ownerId:102}),/OWNER_ENTITLEMENT_UNAVAILABLE/);
  await f.engine.exec("UPDATE app_access SET password='changed' WHERE id=103");await assert.rejects(f.api.runBotHostCommand({action:'validate-active',id:'command-3',ownerId:103}),/OWNER_SESSION_UNAVAILABLE/);
  assert.equal((await f.api.runBotHostCommand({action:'authorize',id:'command-4',ownerId:104})).mentor_id,4,'One tenant failure does not interrupt another');
  await f.engine.exec("CREATE FUNCTION pg_advisory_xact_lock(integer) RETURNS void LANGUAGE SQL AS 'SELECT NULL::void';ALTER TABLE ea_bot_runtime ADD COLUMN expires_at timestamptz,ADD COLUMN updated_at timestamptz;CREATE TABLE browser_sessions(token_hash text,account_id int,kind text,credential_hash text,expires_at timestamptz,absolute_expires_at timestamptz)");
  const cookie='b'.repeat(64),hash=createHash('sha256').update(cookie).digest('hex');
  await f.engine.query("INSERT INTO browser_sessions VALUES($1,104,'client',$2,now()+interval '1 hour',now()+interval '1 day')",[hash,createHash('sha256').update('synthetic-4').digest('hex')]);
  await f.engine.exec("UPDATE client_settings SET copying_enabled=true WHERE client_id=104;UPDATE ea_bot_runtime SET expires_at=now()+interval '1 hour',updated_at=now() WHERE owner_id=104");
  const reused=await f.api.queueBotSession({clientId:104,headers:{cookie:'ea_client_session='+cookie}},true);
  assert.equal(reused.commandId,'command-4');assert.equal(reused.state,'active');
  assert.equal((await f.engine.query('SELECT count(*)::int n FROM ea_bot_commands')).rows[0].n,12,'Repeated authenticated Start does not create another grant or reset copying');

 }finally{await f.close();if(prior===undefined)delete process.env.EA_BOT_AUTHORIZATION_MODE;else process.env.EA_BOT_AUTHORIZATION_MODE=prior;}
});
