import {test} from 'node:test';import assert from 'node:assert/strict';import {mkdtemp,rm} from 'node:fs/promises';import {join} from 'node:path';import {tmpdir} from 'node:os';import {pathToFileURL} from 'node:url';import {build} from '../../artifacts/api-server/node_modules/esbuild/lib/main.js';
test('settings Save cannot resend a stale Start/Stop; only an explicit toggle sends intent once',async()=>{
 const deps=process.env.EA_REACT_TEST_DEPS??'/tmp/ea-react-test-deps/node_modules',React=(await import(pathToFileURL(join(deps,'react/index.js')))).default,{create,act}=await import(pathToFileURL(join(deps,'react-test-renderer/index.js')));const dir=await mkdtemp(join(tmpdir(),'ea-control-intent-'));const oldFetch=globalThis.fetch,oldAct=globalThis.IS_REACT_ACT_ENVIRONMENT;globalThis.IS_REACT_ACT_ENVIRONMENT=true;globalThis.__eaSettingsContext={accentColor:'#f00',clientToken:'fixture',botRunning:false,botRequested:false,botStatusConfirmed:true,refreshBotStatus(){}};let tree;const writes=[];
 const sequence=[];
 let failSymbols=false;
 globalThis.fetch=async(url,opt={})=>{
  if(String(url).endsWith('symbol-configs')){
   if(opt.method==='PATCH'){
    sequence.push('symbols');
    assert.equal(JSON.parse(opt.body).configs[0].selectedSymbol,'EURUSD.a');
    return Response.json([], {status:failSymbols?503:200});
   }
   return Response.json([{pairName:'EURUSD',selectedSymbol:'EURUSD.a',variations:['EURUSD.a'],customLotSize:null}]);
  }
  if(opt.method==='PATCH')sequence.push('controls');
 if(opt.method==='PATCH'){writes.push(JSON.parse(opt.body));return Response.json({});}return Response.json(String(url).endsWith('symbol-configs')?[]:{copyingEnabled:false,lotMode:'fixed',fixedLotSize:'0.01',maxLotSize:'1.00',maxOpenTrades:10,maxDailyDrawdown:'5.00',riskPercent:'1.00',lotMultiplier:'1.00'});};
 try{
  await build({entryPoints:['artifacts/ea-app/src/pages/TradingControlsTab.tsx'],bundle:true,platform:'node',format:'esm',jsx:'transform',jsxFactory:'React.createElement',jsxFragment:'React.Fragment',banner:{js:'import React from '+JSON.stringify(join(deps,'react/index.js'))+';'},outfile:join(dir,'component.mjs'),logLevel:'silent',plugins:[{name:'ui-fixture',setup(b){b.onResolve({filter:/^react$/},()=>({path:join(deps,'react/index.js'),external:true}));b.onResolve({filter:/^@\/context\/AppContext$|^@\/lib\/request$|^@\/lib\/symbol-save$|^lucide-react$/},a=>({path:a.path,namespace:'fixture'}));b.onLoad({filter:/.*/,namespace:'fixture'},a=>({contents:a.path.includes('AppContext')?'export const useApp=()=>globalThis.__eaSettingsContext;':a.path.includes('request')?'export const botActivationMessage=x=>x;':a.path.includes('symbol-save')?'export const confirmSymbolSave=()=>true;':'export const Save=()=>null,ToggleLeft=()=>null,ToggleRight=()=>null,ChevronDown=()=>null,Loader2=()=>null,CheckCircle=()=>null,Info=()=>null,Layers=()=>null;'}));}}]});
  const C=(await import(pathToFileURL(join(dir,'component.mjs')))).default;await act(async()=>{tree=create(React.createElement(C));await new Promise(r=>setTimeout(r,5));});assert.equal(writes.length,0);
  globalThis.__eaSettingsContext={...globalThis.__eaSettingsContext,botRunning:true,botRequested:true};await act(async()=>tree.update(React.createElement(C)));
  const save=()=>tree.root.findAllByType('button').find(b=>b.props.className?.includes('rounded-full')&&b.props.className?.includes('font-bold'));
  await act(async()=>{await save().props.onClick();});assert.equal(writes.length,1);assert.ok(!Object.hasOwn(writes[0],'copyingEnabled'),'Saving stale settings must not stop a bot started elsewhere');assert.equal(writes[0].fixedLotSize,.01);
  await act(async()=>{tree.root.findAllByType('button')[0].props.onClick();});await act(async()=>{await save().props.onClick();});assert.deepEqual(sequence.slice(-2),['controls','symbols']);assert.equal(writes[1].copyingEnabled,false,'Explicit existing toggle still stops');
  await act(async()=>{await save().props.onClick();});assert.ok(!Object.hasOwn(writes[2],'copyingEnabled'),'A completed toggle is not replayed on another Save');
  await act(async()=>{tree.root.findAllByType('button')[0].props.onClick();});await act(async()=>{await save().props.onClick();});assert.deepEqual(sequence.slice(-2),['symbols','controls']);assert.equal(writes[3].copyingEnabled,true,'Explicit Start remains available through the existing toggle');
  await act(async()=>{tree.root.findAllByType('button')[0].props.onClick();});
  await act(async()=>{tree.root.findAllByType('button')[0].props.onClick();});
  failSymbols=true;
  await act(async()=>{await save().props.onClick();});
  assert.equal(writes.length,4,'A failed symbol save must never issue Start');
 }finally{if(tree)await act(async()=>tree.unmount());globalThis.fetch=oldFetch;globalThis.IS_REACT_ACT_ENVIRONMENT=oldAct;delete globalThis.__eaSettingsContext;await rm(dir,{recursive:true,force:true});}
});
