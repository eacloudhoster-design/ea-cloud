import {test} from 'node:test';import assert from 'node:assert/strict';import {mkdtemp,writeFile,chmod,symlink,rm} from 'node:fs/promises';import {tmpdir} from 'node:os';import {join} from 'node:path';import {build} from '../../artifacts/api-server/node_modules/esbuild/lib/main.js';
test('live permit is root-only, bounded, account-specific and idle never grants execution',async()=>{
 const dir=await mkdtemp(join(tmpdir(),'ea-live-permit-'));try{
  await build({entryPoints:['artifacts/api-server/src/lib/live-copy-permit.ts'],bundle:true,platform:'node',format:'esm',outfile:join(dir,'permit.mjs'),logLevel:'silent'});const {validateReceivingPermit,readLiveReceivingPermit}=await import(join(dir,'permit.mjs'));
  const now=Date.now()/1000,p={protocol:'ea-copy-session-v1',confirmed:true,issued_at:now-1,expires_at:now+100,accounts:[{login:1,server:'Demo',owner_id:2}]};assert.equal(validateReceivingPermit(p,now).idle,false);
  for(const v of [{...p,expires_at:now-1},{...p,expires_at:now+3601},{...p,accounts:[...p.accounts,...p.accounts]},{...p,accounts:[{...p.accounts[0],owner_id:0}]},{...p,accounts:[]}])assert.throws(()=>validateReceivingPermit(v,now));
  assert.equal(validateReceivingPermit({protocol:'ea-copy-session-idle-v1',confirmed:true,issued_at:now-1,accounts:[]},now).idle,true);
  const file=join(dir,'live.json');await writeFile(file,JSON.stringify(p),{mode:0o640});assert.deepEqual(readLiveReceivingPermit(file).accounts,p.accounts);await chmod(file,0o666);assert.throws(()=>readLiveReceivingPermit(file));await chmod(file,0o640);await symlink(file,join(dir,'link'));assert.throws(()=>readLiveReceivingPermit(join(dir,'link')));
 }finally{await rm(dir,{recursive:true,force:true});}
});
