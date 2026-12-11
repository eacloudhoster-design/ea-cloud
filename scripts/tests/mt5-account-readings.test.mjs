import {test} from 'node:test';import assert from 'node:assert/strict';import {mkdtemp,rm} from 'node:fs/promises';import {tmpdir} from 'node:os';import {join} from 'node:path';import {build} from '../../artifacts/api-server/node_modules/esbuild/lib/main.js';
test('last verified financials never carry forward connection, execution or another account identity',async()=>{
 const dir=await mkdtemp(join(tmpdir(),'ea-account-readings-'));try{
  await build({entryPoints:['artifacts/ea-app/src/lib/mt5-account-readings.ts'],bundle:true,platform:'node',format:'esm',outfile:join(dir,'view.mjs'),logLevel:'silent'});const {retainAccountReadings}=await import(join(dir,'view.mjs'));
  const before={account:{login:1,server:'Broker'},connection:{verified:true,balance:100,equity:99,profit:-1,currency:'USD',leverage:100,executionPermitted:true},copier:{executionPermitted:true}};
  const next={account:{login:1,server:'Broker'},connection:{verified:false,code:'UNAVAILABLE'},copier:{executionPermitted:false}};
  const v=retainAccountReadings(before,next,true);assert.equal(v.connection.balance,100);assert.equal(v.connection.profit,-1);assert.equal(v.connection.verified,false);assert.equal(v.copier.executionPermitted,false);assert.equal(v.connection.executionPermitted,undefined);
  for(const [value,same] of [[next,false],[{...next,account:{login:2,server:'Broker'}},true],[{...next,account:{login:1,server:'OtherBroker'}},true],[{...next,account:null},true]])assert.equal(retainAccountReadings(before,value,same),value);
  const fresh=retainAccountReadings(before,{...next,connection:{verified:true,balance:0,equity:null,profit:0}},true);assert.equal(fresh.connection.balance,0);assert.equal(fresh.connection.equity,null);assert.equal(fresh.connection.profit,0);
 }finally{await rm(dir,{recursive:true,force:true});}
});
