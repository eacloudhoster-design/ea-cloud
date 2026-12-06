const {test}=require('node:test'),assert=require('node:assert/strict');
const {collectSnapshot,identity}=require('./export-engine-bindings.cjs');
const row=i=>({login:String(i),server:'Fixture',broker:'deriv',account_role:'client',account_mode:'demo',owner_kind:'client',owner_id:i});
const proof=r=>({success:true,connected:true,simulation:false,execution_enabled:false,login:Number(r.login),server:r.server,broker:r.broker,role:r.account_role,account_mode:r.account_mode});
test('unreachable broker does not remove original ownership or suppress healthy peers',async()=>{
 const rows=Array.from({length:20},(_,i)=>row(i+1));const out=await collectSnapshot(rows,async r=>{if(r.login==='1')throw Error('secret broker diagnostic');return proof(r)});
 assert.equal(out.approved.length,20);assert.equal(out.verified.length,19);assert.deepEqual(out.unavailable,[identity(rows[0])]);assert.ok(!JSON.stringify(out).includes('secret broker'));
});
test('bounded proof batches rotate fairly without imposing an enrollment count cap',async()=>{
 const rows=Array.from({length:100},(_,i)=>row(i+1));let now=0;
 const first=await collectSnapshot(rows,async r=>{now+=2;return proof(r)},{parallel:1,budgetMs:5,clock:()=>now});
 assert.equal(first.approved.length,100);assert.equal(first.attempted,3);assert.equal(first.next_cursor,3);
 const second=await collectSnapshot(rows,async r=>{now+=2;return proof(r)},{cursor:first.next_cursor,parallel:1,budgetMs:5,clock:()=>now});
 assert.equal(second.verified[0].login,4);assert.equal(second.next_cursor,6);
});
test('cross-owner and wrong-mode broker receipts cannot establish enrollment',async()=>{
 const rows=[row(1),row(2)];const out=await collectSnapshot(rows,async r=>({...proof(r),...(r.login==='1'?{owner_kind:'client',owner_id:99}:{account_mode:'live'})}));
 assert.equal(out.verified.length,0);assert.equal(out.approved.length,2);assert.equal(out.unavailable.length,2);
});
test('legacy authenticated connections require fresh SDK identity and never override an inventory owner',async()=>{
 const {mergeOwnershipRows}=require('./export-engine-bindings.cjs');
 const legacy={...row(8),broker:null,account_mode:null};const snapshot=await collectSnapshot([legacy],async r=>({...proof({...r,broker:'xm',account_mode:'live'})}));
 assert.equal(snapshot.verified.length,1);assert.equal(snapshot.verified[0].mode,'live');assert.equal(snapshot.verified[0].broker,'xm');assert.equal(snapshot.approved[0].mode,null);
 const conflict=mergeOwnershipRows([row(8)],[{...legacy,owner_id:99}]);assert.equal(conflict.rows.length,0);assert.equal(conflict.conflicts,1);
 assert.equal(mergeOwnershipRows([row(8)],[legacy]).rows[0].broker,'deriv');
});

test('ownership export honors protected active binding override and rejects public or linked files',()=>{
 const fs=require('fs'),os=require('os'),path=require('path'),{loadBackendBinding}=require('./export-engine-bindings.cjs');
 const root=fs.mkdtempSync(path.join(os.tmpdir(),'ea-owner-binding-')),file=path.join(root,'active.json'),link=path.join(root,'link.json'),old=process.env.EA_ENGINE_DATABASE_CONFIG;
 try{fs.writeFileSync(file,JSON.stringify({DATABASE_URL:'postgresql://synthetic:fixture@localhost/demo',SESSION_SECRET:'synthetic-secret-for-fixture'}),{mode:0o600});process.env.EA_ENGINE_DATABASE_CONFIG=file;assert.equal(loadBackendBinding().SESSION_SECRET,'synthetic-secret-for-fixture');fs.symlinkSync(file,link);assert.throws(()=>loadBackendBinding(link));fs.chmodSync(file,0o644);assert.throws(()=>loadBackendBinding(file));}finally{if(old===undefined)delete process.env.EA_ENGINE_DATABASE_CONFIG;else process.env.EA_ENGINE_DATABASE_CONFIG=old;fs.rmSync(root,{recursive:true,force:true});}
});

test('scoped ownership proof needs no broker reachability and never exports credentials',()=>{
 const {approvedIdentity,mergeOwnershipRows}=require('./export-engine-bindings.cjs');const rows=[{...row(1),encrypted_password:'must-never-leave-root-export'},row(2)];
 const out=approvedIdentity(rows,identity(rows[0]));assert.equal(out.length,1);assert.equal(out[0].owner_id,1);assert.equal(out[0].login,1);assert.ok(!JSON.stringify(out).includes('must-never-leave'));
 assert.deepEqual(approvedIdentity(rows,'f'.repeat(64)),[]);assert.throws(()=>approvedIdentity(rows,'unscoped'));
 const conflict=mergeOwnershipRows(rows,[{...row(1),owner_id:99}]);assert.deepEqual(approvedIdentity(conflict.rows,identity(rows[0])),[]);
});
