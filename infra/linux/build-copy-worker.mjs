// Build a dormant queue consumer from the same accepted backend schema and overlays.
import {build} from '/opt/ea-cloud/artifacts/api-server/node_modules/esbuild/lib/main.js';
import {readFileSync,mkdirSync,writeFileSync} from 'node:fs';import {resolve} from 'node:path';import {createHash} from 'node:crypto';
const base='/var/lib/ea-cloud/validation/engine-management-build-20261117-final',out='/var/lib/ea-cloud/validation/engine-copy-worker-20261117';mkdirSync(out,{recursive:true});
const manifest=JSON.parse(readFileSync(base+'/manifest.json','utf8'));
for(const [name,sha] of Object.entries(manifest.source_patches)){if(createHash('sha256').update(readFileSync(resolve(name))).digest('hex')!==sha)throw Error('Rebuild verified management candidate after source changes');}
await build({entryPoints:[resolve('artifacts/api-server/src/lib/standalone-copy-engine.ts')],bundle:true,platform:'node',format:'esm',external:['pg-native'],outfile:out+'/standalone-copy-engine.mjs',alias:{'@workspace/db':base+'/lib/db/src/index.ts'},banner:{js:'import {createRequire} from "node:module";const require=createRequire(import.meta.url);'},logLevel:'silent'});
writeFileSync(out+'/manifest.json',JSON.stringify({base_manifest:manifest.sha256,entry_sha256:createHash('sha256').update(readFileSync('artifacts/api-server/src/lib/standalone-copy-engine.ts')).digest('hex'),bundle_sha256:createHash('sha256').update(readFileSync(out+'/standalone-copy-engine.mjs')).digest('hex'),financial_worker_started:false},null,2)+'\n');
console.log('Dormant copy-worker bundle built');
