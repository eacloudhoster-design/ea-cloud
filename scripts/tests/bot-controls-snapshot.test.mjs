import {test} from 'node:test';import assert from 'node:assert/strict';import {copierFixture} from './helpers/copier-fixture.mjs';
test('trading controls read settings and runtime from one SQL snapshot without changing numeric types',async()=>{
 const f=await copierFixture();try{
  await f.engine.exec("CREATE TABLE ea_bot_runtime(owner_id int primary key,command_id text,desired bool,state text,error_code text,expires_at timestamptz,updated_at timestamptz)");
  await f.db.insert(f.schema.appAccessTable).values({id:1,firstName:'Test',lastName:'Owner',email:'snapshot@example.invalid',status:'approved'});
  await f.db.insert(f.schema.clientSettingsTable).values({clientId:1,copyingEnabled:false,fixedLotSize:'0.01'});
  await f.engine.exec("INSERT INTO ea_bot_runtime VALUES(1,'test-command',true,'start_requested',NULL,now()+interval '1 hour',now())");
  let v=await f.api.botSessionControls(1);assert.equal(v.settings.copyingEnabled,false);assert.equal(v.session.state,'start_requested');assert.equal(v.settings.fixedLotSize,'0.01');
  await f.engine.exec("BEGIN;UPDATE client_settings SET copying_enabled=true WHERE client_id=1;UPDATE ea_bot_runtime SET state='active',updated_at=now() WHERE owner_id=1;COMMIT");
  v=await f.api.botSessionControls(1);assert.equal(v.settings.copyingEnabled,true);assert.equal(v.session.state,'active');assert.equal(v.session.commandId,'test-command');assert.ok(Number.isFinite(Date.parse(v.session.updatedAt)));
  await f.engine.exec("BEGIN;UPDATE client_settings SET copying_enabled=false WHERE client_id=1;UPDATE ea_bot_runtime SET state='stopped',desired=false WHERE owner_id=1;COMMIT");
  v=await f.api.botSessionControls(1);assert.equal(v.settings.copyingEnabled,false);assert.equal(v.session.desired,false);assert.equal(v.session.state,'stopped');
 }finally{await f.close()}
});
