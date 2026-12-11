import {test} from 'node:test';import assert from 'node:assert/strict';import {copierFixture} from './helpers/copier-fixture.mjs';
test('capacity notice uses the existing audit contract without claiming, deleting credentials or replaying requests',async()=>{
 const f=await copierFixture();try{
  await f.engine.exec(`CREATE TABLE mt5_provisioning_requests(id text PRIMARY KEY,state text,error_code text,expires_at timestamptz,updated_at timestamptz,encrypted_password text);
  CREATE TABLE mt5_provisioning_audit(request_id text,event text CHECK(event IN ('queued','provisioning','connected','capacity_deferred_no_allocation')));
  INSERT INTO mt5_provisioning_requests VALUES('queued','queued',NULL,now()+interval '1 hour',now(),'synthetic-encrypted'),('claimed','provisioning',NULL,now()+interval '1 hour',now(),'synthetic-encrypted'),('expired','queued',NULL,now()-interval '1 hour',now(),'synthetic-encrypted'),('connected','connected','PROVISIONING_CAPACITY_UNAVAILABLE',now()+interval '1 hour',now(),'synthetic-encrypted');`);
  assert.equal((await f.api.runBotHostCommand({action:'defer-provisioning-capacity'})).deferred,1);
  assert.equal((await f.api.runBotHostCommand({action:'defer-provisioning-capacity'})).deferred,0);
  const rows=(await f.engine.query('SELECT * FROM mt5_provisioning_requests ORDER BY id')).rows;assert.ok(rows.every(r=>r.encrypted_password==='synthetic-encrypted'));assert.equal(rows.find(r=>r.id==='claimed').state,'provisioning');assert.equal(rows.find(r=>r.id==='connected').error_code,null);assert.equal(rows.find(r=>r.id==='expired').error_code,null);assert.equal(rows.find(r=>r.id==='queued').error_code,'PROVISIONING_CAPACITY_UNAVAILABLE');
  assert.deepEqual((await f.engine.query('SELECT * FROM mt5_provisioning_audit')).rows,[{request_id:'queued',event:'capacity_deferred_no_allocation'}]);
 }finally{await f.close();}
});
