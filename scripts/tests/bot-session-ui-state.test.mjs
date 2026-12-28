import {test} from 'node:test';import assert from 'node:assert/strict';import {mkdtemp,rm} from 'node:fs/promises';import {join,resolve} from 'node:path';import {tmpdir} from 'node:os';import {pathToFileURL} from 'node:url';import {build} from '../../artifacts/api-server/node_modules/esbuild/lib/main.js';
test('real client hook keeps pending Start non-running, accepts Stop during startup, and restores actual status after remount',async()=>{
 const deps=process.env.EA_REACT_TEST_DEPS;if(!deps)throw Error('Provide isolated React19.1 test dependency directory');
 const React=(await import(pathToFileURL(join(deps,'react/index.js')))).default;
 const {create,act}=await import(pathToFileURL(join(deps,'react-test-renderer/index.js')));
 const dir=await mkdtemp(join(tmpdir(),'ea-bot-hook-')),old={window:globalThis.window,document:globalThis.document,fetch:globalThis.fetch,act:globalThis.IS_REACT_ACT_ENVIRONMENT};globalThis.IS_REACT_ACT_ENVIRONMENT=true;
 globalThis.window=new EventTarget();globalThis.document=Object.assign(new EventTarget(),{hidden:false});const events=[];globalThis.window.addEventListener('ea:assistant',e=>events.push(e.detail));
 let state={copyingEnabled:false,copyingRequested:false,botRunning:false,activation:null,executionSession:{state:'stopped'}},patches=[],loseReply=false,current,tree;
 globalThis.fetch=async(_url,options={})=>{if(options.method==='PATCH'){const v=JSON.parse(options.body).copyingEnabled;patches.push(v);state={...state,copyingEnabled:false,copyingRequested:v,botRunning:false,executionSession:{state:v?'start_requested':'stop_requested'}};if(loseReply){loseReply=false;throw TypeError('synthetic response loss');}return Response.json(state,{status:202});}return Response.json(state);};
 try{
  await build({entryPoints:['artifacts/ea-app/src/hooks/use-bot-status.ts'],bundle:true,platform:'node',format:'esm',outfile:join(dir,'hook.mjs'),alias:{'@':resolve('artifacts/ea-app/src')},logLevel:'silent',plugins:[{name:'same-react-instance',setup(b){b.onResolve({filter:/^react$/},()=>({path:join(deps,'react/index.js'),external:true}));}}]});
  const {useBotStatus}=await import(pathToFileURL(join(dir,'hook.mjs')));function Harness(){current=useBotStatus('synthetic-identity-hint',true);return React.createElement('div',null,String(current.botRunning));}
  const mount=async()=>{await act(async()=>{tree=create(React.createElement(Harness));await new Promise(r=>setTimeout(r,5));});};const command=async(v)=>{await act(async()=>{current.setBotRunning(v);await new Promise(r=>setTimeout(r,10));});};
  await mount();assert.equal(current.botRunning,false);
  await command(true);assert.equal(current.botRequested,true);assert.equal(current.botRunning,false);assert.equal(current.botPending,true);assert.ok(!events.some(e=>e.type==='bot-saved'&&e.enabled),'Queued intent cannot announce activation');
  const pendingCount=patches.length;await command(true);assert.equal(patches.length,pendingCount,'A repeated Start during the same transition cannot restart activation');
  await command(false);assert.deepEqual(patches,[true,false]);assert.equal(current.botRequested,false);assert.equal(current.botRunning,false);
  state={...state,executionSession:{state:'stopped'}};await act(async()=>tree.unmount());await mount();assert.equal(current.botRunning,false);
  await command(true);state={...state,copyingEnabled:true,copyingRequested:true,botRunning:true,executionSession:{state:'active'}};
  await act(async()=>{current.refreshBotStatus();await new Promise(r=>setTimeout(r,10));});assert.equal(current.botRunning,true);assert.ok(events.some(e=>e.type==='bot-saved'&&e.enabled));
  await act(async()=>tree.unmount());await mount();assert.equal(current.botRunning,true,'Backend active state survives the client remount');
  state={...state,botRunning:false,botStatusConfirmed:false};await act(async()=>{current.refreshBotStatus();await new Promise(r=>setTimeout(r,10));});assert.equal(current.botStatusConfirmed,false,'Stale readiness cannot be displayed as a confirmed Stop');
  state={...state,botRunning:true,botStatusConfirmed:true};await act(async()=>{current.refreshBotStatus();await new Promise(r=>setTimeout(r,10));});
  await command(false);state={...state,executionSession:{state:'stopped'}};await act(async()=>tree.unmount());await mount();assert.equal(current.botRunning,false);assert.equal(current.botRequested,false);
  const before=patches.length;loseReply=true;await command(true);assert.equal(patches.length,before+1,'Lost response triggers read-back, not another Start');assert.equal(current.botRequested,true);assert.equal(current.botRunning,false);
  const refresh=()=>act(async()=>{current.refreshBotStatus();await new Promise(r=>setTimeout(r,10));});
  const workingFetch=globalThis.fetch;
  globalThis.fetch=async()=>{throw TypeError('synthetic status outage');};
  await refresh();assert.equal(current.botPending,false);assert.equal(current.botStatusConfirmed,false);
  assert.match(current.botError,/unavailable/);
  globalThis.fetch=workingFetch;
  state={...state,executionSession:{state:'starting',ageMs:91000}};
  await refresh();assert.equal(current.botPending,false);assert.equal(current.botStatusConfirmed,false);
  assert.match(current.botError,/90 seconds/);
  await command(true);assert.equal(patches.length,before+1,'Timeout never requeues Start');
  state={...state,copyingEnabled:true,botRunning:true,botStatusConfirmed:true,executionSession:{state:'active',ageMs:18000}};
  await refresh();assert.equal(current.botRunning,false,'Expired heartbeat never confirms Running');
  state.executionSession.ageMs=100;await refresh();assert.equal(current.botRunning,true);
 }finally{if(tree)await act(async()=>tree.unmount());globalThis.window=old.window;globalThis.document=old.document;globalThis.fetch=old.fetch;globalThis.IS_REACT_ACT_ENVIRONMENT=old.act;await rm(dir,{recursive:true,force:true});}
});
