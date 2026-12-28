import {BotStartProgress} from "@/lib/bot-start-progress";
import type {AssistantEvent} from "@/lib/assistant-events";
import { assistantEvent } from "@/lib/assistant-events";
import ModeImage from "@/components/ModeImage";
import { useDraggablePanel } from "@/hooks/use-draggable-panel";
import {useCallback,useEffect,useRef,useState,type CSSProperties} from 'react';
import {X,Activity,RefreshCw} from 'lucide-react';
import {useApp} from '@/context/AppContext';
import {robotBg} from '@/lib/branding';
import type {ActivitySnapshot,TradingActivity} from '../../../../lib/api-zod/src/trading-activity';
import './TradingActivityMonitor.css';
import {useFloatingRobot} from '@/hooks/useFloatingRobot';

export default function TradingActivityMonitor(){
 const {clientToken,eaName,bgImageUrl,accentColor,botRunning,botPending,botRequested,botStatusConfirmed,botError,refreshBotStatus}=useApp();const [open,setOpen]=useState(false),[events,setEvents]=useState<TradingActivity[]>([]),[snapshot,setSnapshot]=useState<ActivitySnapshot|null>(null),[error,setError]=useState(''),[refresh,setRefresh]=useState(0),[clock,setClock]=useState(Date.now());
 const container=useRef<HTMLDivElement>(null);
 const panel=useRef<HTMLDivElement>(null),terminal=useRef<HTMLDivElement>(null),trigger=useRef<HTMLButtonElement>(null),autoscroll=useRef(true);
 const progress=useRef(new BotStartProgress());const [connectionText,setConnectionText]=useState('');
 useEffect(()=>{const listener=(event:Event)=>{const detail=(event as CustomEvent<AssistantEvent>).detail;
 if(detail?.type==='bot-request'){progress.current.stop();if(detail.enabled){progress.current.request();setOpen(true);setConnectionText('Connecting to EA Host service...');}else setConnectionText('');}
 if(detail?.type==='bot-saved'){if(detail.enabled){progress.current.saved=true;setRefresh(x=>x+1);}else{progress.current.stop();setConnectionText('');}}
 if(detail?.type==='bot-failed'){progress.current.stop();setConnectionText('');}
 };window.addEventListener('ea:assistant',listener);return()=>window.removeEventListener('ea:assistant',listener);},[]);
 useEffect(()=>{if(!snapshot)return;for(const phase of progress.current.observe(snapshot)){setConnectionText(phase==='activated'?'Connecting to EA Host service...':phase==='connected'?'Connected to trade server.':'Ready to trade.');assistantEvent({type:'bot-progress',phase});}},[snapshot]);
 const panelDrag=useDraggablePanel(container,panel,open);
 const showPanel=useCallback(()=>setOpen(true),[]);
 const floating=useFloatingRobot(container,trigger,Boolean(clientToken),showPanel);
 const [failedImage,setFailedImage]=useState<string|null>(null);const image=bgImageUrl&&failedImage!==bgImageUrl?bgImageUrl:robotBg;
 useEffect(()=>{const show=()=>setOpen(true);window.addEventListener('ea:open-trading-activity',show);return()=>window.removeEventListener('ea:open-trading-activity',show);},[]);
 useEffect(()=>{if(!open)return;const frame=requestAnimationFrame(()=>panel.current?.querySelector<HTMLButtonElement>('.activity-close')?.focus());return()=>cancelAnimationFrame(frame);},[open]);
 const close=useCallback(()=>{setOpen(false);requestAnimationFrame(()=>trigger.current?.focus({preventScroll:true}));},[]);
 useEffect(()=>{setOpen(false);setEvents([]);setSnapshot(null);setError('');setConnectionText('');progress.current.stop();},[clientToken]);
 useEffect(()=>{if(!clientToken)return;
 let disposed=false,busy=false,dirty=false,ws:WebSocket|null=null,reconnect:ReturnType<typeof setTimeout>|undefined,lastSnapshot=0;const abort=new AbortController();let seenActivity:Set<string>|null=null;
 const read=async(path:string)=>{const res=await fetch('/api/app/activity'+path,{headers:{Authorization:`Bearer ${clientToken}`},cache:'no-store',signal:AbortSignal.any([abort.signal,AbortSignal.timeout(15000)])});if(res.status===403&&!disposed&&(await res.json()).code==="APP_ACCESS_DEACTIVATED"){
   window.dispatchEvent(new Event("ea:access-deactivated"));
 }
 if(!res.ok)throw Error('Trading activity is unavailable. Retry in a moment.');return res.json();};
 const poll=async()=>{if(disposed||document.hidden)return;if(busy){dirty=true;return;}busy=true;dirty=false;try{
  const data=await read('');if(!disposed){setEvents(data.events);setError('');const rows:TradingActivity[]=Array.isArray(data.events)?data.events:[];if(seenActivity){for(const row of rows){const age=Date.now()-new Date(row.createdAt).getTime();if(!seenActivity.has(row.id)&&row.level==='error'&&row.details?.executionId==null&&age>=-5000&&age<60000)assistantEvent({type:'trading-error',id:row.id});}}seenActivity=new Set(rows.map(row=>row.id));}
  if(Date.now()-lastSnapshot>20000){const live=await read('/snapshot');if(!disposed){setSnapshot(live);lastSnapshot=Date.now();}}
 }catch(e){if(!disposed)setError((e as Error).message);}finally{busy=false;if(dirty&&!disposed)void poll();}};
 const connect=()=>{if(disposed)return;try{ws=new WebSocket(`${location.protocol==='https:'?'wss:':'ws:'}//${location.host}/api/ws?token=${encodeURIComponent(clientToken)}`);ws.onmessage=event=>{try{const data=JSON.parse(event.data);if(data.type==='TRADING_ACTIVITY'||data.type==='TRADE_EXECUTION')void poll();}catch{}};ws.onclose=event=>{
 if(disposed)return;
 if(event.code===4003){window.dispatchEvent(new Event("ea:access-deactivated"));return;}
 reconnect=setTimeout(connect,10000);};ws.onerror=()=>ws?.close();}catch{reconnect=setTimeout(connect,10000);}};
 // WebSocket is an invalidation hint only: all displayed data is reauthorized REST.
 connect();void poll();const timer=setInterval(()=>{setClock(Date.now());void poll();},5000);const visible=()=>{if(!document.hidden)void poll();};document.addEventListener('visibilitychange',visible);
 return()=>{disposed=true;abort.abort();clearInterval(timer);clearTimeout(reconnect);ws?.close();document.removeEventListener('visibilitychange',visible);};
 },[clientToken,refresh]);
 useEffect(()=>{if(open&&autoscroll.current)terminal.current?.scrollTo({top:terminal.current.scrollHeight,behavior:'smooth'});},[events,open]);
 const fresh=Boolean(snapshot&&clock>=snapshot.observedAt-5000&&clock-snapshot.observedAt<35000),connected=fresh&&snapshot?.connected===true;
 const active=connected&&botStatusConfirmed&&botRunning&&snapshot?.tradeAllowed===true;
 const status=botStatusConfirmed?(botRunning?'active':'paused'):'unknown';
 const amount=(value:number|null|undefined)=>value==null||!snapshot?.account?'—':`${snapshot.account.currency} ${value.toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2})}`;
 if(!clientToken)return null;
 return <div ref={container} className="trading-activity-root">
 <button ref={trigger} type="button" className="trading-activity-trigger" aria-label="Open live trading activity" aria-expanded={open} data-panel-open={open || undefined} style={{...floating.style,"--floating-robot-accent":accentColor} as CSSProperties} onPointerDown={floating.onPointerDown} onPointerMove={floating.onPointerMove} onPointerUp={floating.onPointerUp} onPointerCancel={floating.onPointerCancel} onLostPointerCapture={floating.onLostPointerCapture} onClick={event=>{if(floating.allowClick(event))setOpen(true);}}><ModeImage draggable={false} src={image} alt="" onError={()=>setFailedImage(bgImageUrl)}/><span className={`activity-dot ${status}`} role="img" aria-label={status==='active'?'Bot active':status==='paused'?'Bot paused':'Bot status unconfirmed'}/></button>
 {open&&<div ref={panel} style={{...panelDrag.style,"--robot-panel-accent":accentColor} as CSSProperties & {"--robot-panel-accent":string}} data-window-sized={panelDrag.ready || undefined} className="trading-activity-panel" role="dialog" aria-label="Live trading activity monitor" onClickCapture={panelDrag.onClickCapture} onKeyDown={event=>{if(event.key==='Escape'){event.stopPropagation();close();}}}>
 <div className="activity-panel-content" style={panelDrag.contentStyle}>
 <header {...panelDrag.header} className="trading-activity-header" style={{backgroundImage:`linear-gradient(0deg,var(--robot-panel-shade) 3%,color-mix(in srgb,var(--robot-panel-shade) 33%,transparent) 75%),url("${image.replace(/["\\\n\r]/g,'')}")`}}><button type="button" className="activity-panel-drag-handle" aria-label="Move robot panel" title="Drag to move; use arrow keys when focused" {...panelDrag.handle} /><button className="activity-close" type="button" aria-label="Close trading activity" onClick={close}><X size={23}/></button><div><h2>{eaName}</h2><div className="activity-badges"><span className={active?'on':'off'}><Activity size={12}/>{botPending?(botRequested?'STARTING':'STOPPING'):active?'TRADING ACTIVE':(!fresh||snapshot?.unavailable)?'AWAITING STATUS':connected?(snapshot?.robotEnabled?'ENGINE UNCONFIRMED':'TRADING STOPPED'):'DISCONNECTED'}</span><span>{botPending?'AWAITING CONFIRMATION':!botStatusConfirmed?'ROBOT WAITING':active?'ROBOT ACTIVATED':botRunning?'ROBOT WAITING':'ROBOT STOPPED'}</span></div></div></header>
 <div className="trading-account-grid">{[['BALANCE',snapshot?.account?.balance],['EQUITY',snapshot?.account?.equity],['P&L',snapshot?.account?.profit]].map(([label,value])=><section key={String(label)}><h3>{label}</h3><strong className={label==='P&L'&&typeof value==='number'?(value<0?'loss':'gain'):''}>{fresh?`${label==='P&L'&&typeof value==='number'&&value>0?'+':''}${amount(value as number|undefined)}`:'—'}</strong></section>)}</div>
 {(botError||error)&&<p role="alert" className="trading-bot-notice">{botError||error}</p>}
 <div className="trading-activity-terminal" ref={terminal} role="log" aria-live="polite" aria-relevant="additions" onScroll={event=>{const el=event.currentTarget;autoscroll.current=el.scrollHeight-el.scrollTop-el.clientHeight<40;}}>
 {connectionText&&<p className="event-info">{connectionText==="Ready to trade."&&!active||connectionText==="Connected to trade server."&&!connected?"Connecting to EA Host service...":connectionText}</p>}
 {snapshot?.unavailable&&<p className="event-warning">{snapshot.unavailable}</p>}
 {snapshot?.symbols.map(item=><p className={item.available?'event-success':'event-warning'} key={item.symbol}>{item.available?'Symbol verified':'Symbol not found'}: {item.symbol}{!item.available&&'. Check the broker’s exact symbol name.'}</p>)}
 {!events.length&&!error&&<p>No recorded trading events yet.</p>}
 {events.map(event=><article key={event.id} className={`event-${event.level}`}><small>{new Date(event.createdAt).toLocaleTimeString()} · {event.source.toUpperCase()}</small><p>&gt;&gt; {event.message}</p>{['mentor','symbol','direction','signalKind','entry','stopLoss','takeProfit','positions','lotSize','volume','ticket'].filter(key=>event.details[key]!=null).map(key=><span key={key}>{key}: {String(event.details[key])}</span>)}</article>)}
 </div><footer><button type="button" aria-label="Refresh activity" onClick={()=>{setRefresh(v=>v+1);refreshBotStatus?.();}}><RefreshCw size={15}/></button><span>Powered by EA Host</span></footer>
 </div>
 {panelDrag.edges.map(({edge,handle})=><button key={edge} type="button" className={`activity-panel-resize activity-panel-resize--${edge}`} aria-label={`Resize robot panel ${ {n:'top',s:'bottom',e:'right',w:'left',ne:'top right',nw:'top left',se:'bottom right',sw:'bottom left'}[edge]}`} title="Drag to resize; use arrow keys when focused" {...handle} />)}
 </div>}
 </div>;
}
