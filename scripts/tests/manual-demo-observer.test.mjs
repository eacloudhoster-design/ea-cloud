import {test} from 'node:test';
import assert from 'node:assert/strict';
import {build} from '../../artifacts/api-server/node_modules/esbuild/lib/main.js';
import {createRequire} from 'node:module';
import {resolve} from 'node:path';
const bundle=await build({entryPoints:['artifacts/api-server/src/lib/ea-builder/routing.ts'],bundle:true,platform:'node',format:'cjs',write:false,plugins:[{name:'schema-only',setup(b){b.onResolve({filter:/^@workspace\/db$/},()=>({path:resolve('lib/db/src/schema/index.ts')}));}}]});
const mod={exports:{}};new Function('require','module','exports',bundle.outputFiles[0].text)(createRequire(import.meta.url),mod,mod.exports);
const {enableObserver}=mod.exports;
const robot=()=>({id:'fixture',mentorId:1,eaId:1,mode:'existing-observer',sourceMagic:'0',sourceAccount:'123',sourceServer:'Demo',lastHeartbeatAt:new Date(),historyHealthy:true,inventoryCount:0,queueDepth:0});
function fixture(demoProof=true){let n=0,updated=false;return {get updated(){return updated},select(){const q={from(){return q},where(){return q},limit(){return Promise.resolve([[{isActive:true}],[{id:1}],[],[]][n++]||[])}};return q},execute:async()=>({rows:demoProof?[{id:1}]:[]}),update(){return {set(){return {where:async()=>{updated=true}}}}}};}
test('manual source remains denied without explicit consent',async()=>{const t=fixture();assert.match(await enableObserver(t,robot(),true),/explicit demo consent/);assert.equal(t.updated,false)});
test('consent cannot replace verified demo ownership proof',async()=>{const t=fixture(false);assert.match(await enableObserver(t,robot(),true,true),/verified demo master/);assert.equal(t.updated,false)});
test('manual opt-in retains empty inventory gate',async()=>{const t=fixture();assert.match(await enableObserver(t,{...robot(),inventoryCount:1},true,true),/Start flat/);assert.equal(t.updated,false)});
test('verified empty manual demo observer can activate after all gates',async()=>{const t=fixture();assert.equal(await enableObserver(t,robot(),true,true),null);assert.equal(t.updated,true)});
