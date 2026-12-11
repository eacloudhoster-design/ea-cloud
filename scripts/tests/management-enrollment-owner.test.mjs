import {test} from 'node:test';import assert from 'node:assert/strict';import {readFile} from 'node:fs/promises';
test('compatibility launcher cannot override the single supervised enrollment consumer',async()=>{
 let source=await readFile('infra/linux/management-provisioning-launch.mjs','utf8');source=source.replace("import {readFileSync} from 'node:fs';import {join} from 'node:path';","const readFileSync=()=> 't'.repeat(64),join=(...v)=>v.join('/');").replace("await import('./management-api-launch.mjs');",'return process.env.MT5_PROVISIONING_CONSUMER;');
 const boot=new Function('process',source);for(const value of ['0','1',undefined]){const process={env:{CREDENTIALS_DIRECTORY:'/fixture',MT5_PROVISIONING_CONSUMER:value}};assert.equal(boot(process),'0');assert.equal(process.env.MT5_SELF_SERVICE_PROVISIONING,'1');}
});
