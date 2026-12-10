const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('fs'),os=require('os'),path=require('path'),http=require('http'),crypto=require('crypto');const {createService}=require('./private-service.cjs');
function fixtureService(config){
 if(process.getuid()===0)return createService(config);
 const original=fs.lstatSync;
 try{
  fs.lstatSync=(target,...args)=>{
   const stat=original(target,...args);
   if(target===config.root)stat.uid=0;
   return stat;
  };
  return createService(config);
 }finally{fs.lstatSync=original;}
}
test('capacity failure can retry only the exact zero-allocation intent; unknown outcomes remain held',async()=>{
 const root=fs.mkdtempSync(path.join(os.tmpdir(),'ea-prealloc-'));fs.chmodSync(root,0o700);const token='t'.repeat(64);let capacity=true,calls=0;
 const server=http.createServer(fixtureService({root,token,enabled:true,isolatedReadonlyProvisioning:true,stops:['/unused1','/unused2'],allowLiveReadonly:true,driver:{},dispatch:async(_d,v)=>{calls++;if(v.server==='Unknown')throw Error('unknown');if(capacity)throw Object.assign(Error('PROVISIONING_CAPACITY_UNAVAILABLE'),{allocationStarted:false});}}));await new Promise(r=>server.listen(0,'127.0.0.1',r));const base='http://127.0.0.1:'+server.address().port;
 const input={requestId:crypto.randomUUID(),ownerKind:'mentor',ownerId:120,broker:'exness',login:'123',server:'Exness-Fixture',password:'PRIVATE_FIXTURE_PASSWORD',role:'mentor',accountMode:'auto',executionEnabled:false};const request=async(method,url,v)=>{const r=await fetch(base+url,{method,headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},...(v?{body:JSON.stringify(v)}:{})});return {status:r.status,body:await r.json()};};const tick=()=>new Promise(r=>setTimeout(r,10));
 try{
  assert.equal((await request('POST','/v1/provision',input)).status,202);await tick();const denied=await request('GET','/v1/provision/'+input.requestId);assert.equal(denied.status,503);assert.equal(denied.body.allocationStarted,false);assert.equal(denied.body.code,'PROVISIONING_CAPACITY_UNAVAILABLE');
  capacity=false;assert.equal((await request('POST','/v1/provision',input)).status,202);await tick();assert.equal((await request('GET','/v1/provision/'+input.requestId)).status,200);assert.equal(calls,2);
  const unknown={...input,requestId:crypto.randomUUID(),server:'Unknown'};await request('POST','/v1/provision',unknown);await tick();assert.equal((await request('GET','/v1/provision/'+unknown.requestId)).body.code,'UNCERTAIN_NO_RETRY');const before=calls;assert.equal((await request('POST','/v1/provision',unknown)).status,409);assert.equal(calls,before);
  for(const f of fs.readdirSync(root))assert.ok(!fs.readFileSync(path.join(root,f),'utf8').includes(input.password));
 }finally{server.closeAllConnections();await new Promise(r=>server.close(r));fs.rmSync(root,{recursive:true,force:true});}
});

test('private reconciliation is idempotent, denies conflicts and seals delayed submissions',async()=>{
 const root=fs.mkdtempSync(path.join(os.tmpdir(),'ea-reconcile-')),token='q'.repeat(64);
 const id=crypto.randomUUID(),identity={login:'123',server:'FixtureDemo'};
 let calls=0,evidence=false;
 const server=http.createServer(fixtureService({root,token,enabled:true,isolatedReadonlyProvisioning:true,
  stops:['/unused1','/unused2'],dispatch:async()=>{calls++;},dispatchReconcile:async(_,requestId,input)=>{
   assert.equal(requestId,id);assert.deepEqual(input,identity);if(!evidence)throw Error();
  }}));
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
 const post=(route,body,auth=token)=>fetch('http://127.0.0.1:'+server.address().port+route,{method:'POST',headers:{Authorization:'Bearer '+auth,'Content-Type':'application/json'},body:JSON.stringify(body)});
 const route='/v1/provision/'+id+'/reconcile';
 try{
  assert.equal((await post(route,identity,'incorrect')).status,401);
  assert.equal((await post(route,identity)).status,409);
  evidence=true;
  for(let i=0;i<2;i++)assert.deepEqual(await (await post(route,identity)).json(),{requestId:id,state:'no_allocation',executionEnabled:false});
  assert.equal((await post(route,{...identity,server:'Other'})).status,409);
  assert.equal((await post('/v1/provision',{...identity,requestId:id,ownerKind:'client',ownerId:2,role:'client',broker:'deriv',password:'fixture',accountMode:'demo',executionEnabled:false})).status,409);
  assert.equal(calls,0);
 }finally{server.closeAllConnections();await new Promise(resolve=>server.close(resolve));fs.rmSync(root,{recursive:true,force:true});}
});
