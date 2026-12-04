import {test} from 'node:test';import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pagesInstallArgs,validatePagesInstallEnvironment,buildPagesCI} from '../build-pages-ci.mjs';
test('frontend install includes dev build tools and direct shared schema, preserves frozen lock and integrity settings',()=>{
 for(const name of ['@workspace/ea-cloud...','@workspace/ea-app...','@workspace/api-zod...','--frozen-lockfile','--prefer-offline','--prod=false'])assert.ok(pagesInstallArgs.includes(name));
 assert.ok(!pagesInstallArgs.some(v=>v.includes('api-server')||v.includes('no-frozen')||v.includes('ignore-scripts')));
 const config=readFileSync('.npmrc','utf8');assert.match(config,/verify-store-integrity=true/);assert.match(config,/network-concurrency=4/);assert.match(config,/fetch-timeout=120000/);
});
test('Pages refuses duplicate default installation and accepts existing cache without requiring offline-only availability',()=>{
 assert.throws(()=>validatePagesInstallEnvironment({CF_PAGES:'1'}),/SKIP_DEPENDENCY_INSTALL/);
 validatePagesInstallEnvironment({CF_PAGES:'1',SKIP_DEPENDENCY_INSTALL:'1'});validatePagesInstallEnvironment({});
 assert.ok(!pagesInstallArgs.includes('--offline'));
});
test('failed install never starts the build; successful frozen install builds both applications',()=>{
 const calls=[];assert.throws(()=>buildPagesCI({env:{},run:(...args)=>{calls.push(args);return{status:1};}}),/build was not started/);assert.equal(calls.length,1);
 calls.length=0;buildPagesCI({env:{},run:(...args)=>{calls.push(args);return{status:0};}});assert.equal(calls.length,2);assert.deepEqual(calls[1][1],['scripts/build-pages.mjs']);
});
