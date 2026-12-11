import {createHmac,randomBytes} from 'node:crypto';
import { MT5_VPS_BASE, mt5Headers, mt5ConfigurationIssues } from "./mt5-endpoint";
export interface BoundAccountStatus {
  success: true; connected: true; simulation: false; account_mode: "demo" | "live";
  login: number; server: string; broker: string; role: "client" | "mentor";
  execution_enabled: boolean; emergency_stop_active: boolean | null; journal_bound: boolean; read_only:boolean;
  owner?:{kind:"client"|"mentor";id:number};
  currency: string | null; balance: number | null; equity: number | null; profit: number | null; leverage: number | null;
  open_positions: number; pending_orders: number; journal_holds:number | null;
}
const bindingErrors:Record<string,string>={
  MT5_GATEWAY_NOT_CONFIGURED:"The private MT5 gateway authentication or routing is not configured.",
  MT5_GATEWAY_AUTH_REJECTED:"The private MT5 gateway rejected the application's service authentication.",
  MT5_GATEWAY_TIMEOUT:"The MT5 gateway did not respond within the connection timeout.",
  UNSUPPORTED_ACCOUNT_CONFIGURATION:"This broker or account mode has no approved terminal configuration.",
  MT5_GATEWAY_UNAVAILABLE:"The MT5 gateway is unavailable; connection was not verified.",
  ACCOUNT_NOT_ASSIGNED:"This account has no authoritative demo worker assignment. Request provisioning.",
  ACCOUNT_PROOF_REJECTED:"Account credentials do not match the assigned terminal binding.",
  MT5_SESSION_UNAVAILABLE:"The assigned demo terminal session is unavailable or lacks valid private authorization.",
};
class AccountBindingError extends Error {constructor(readonly code:string,readonly status=503){super(bindingErrors[code]);}}
export function accountBindingFailure(error:unknown){
  const code=error instanceof AccountBindingError?error.code:"MT5_BINDING_UNVERIFIED";
  return {code,configurationIssues:code==="MT5_GATEWAY_NOT_CONFIGURED"?mt5ConfigurationIssues():undefined,status:error instanceof AccountBindingError?error.status:422,error:bindingErrors[code]||"The provisioned demo account could not be verified. Check the assigned worker and authorization."};
}
/** Credential proof and exact binding, never a generic HTTP-200 connectivity claim. */
const pendingReads=new Map<string,Promise<BoundAccountStatus>>();
const readKey=randomBytes(32);
export async function readBoundAccount(login:string|number,server:string,password:string,expectedOwner?:{kind:"client"|"mentor";id:number}):Promise<BoundAccountStatus>{
 const key=createHmac('sha256',readKey).update(JSON.stringify([String(login),server,password,expectedOwner?.kind,expectedOwner?.id])).digest('hex');
 const pending=pendingReads.get(key);if(pending)return pending;
 const promise=readBoundAccountNow(login,server,password,expectedOwner);pendingReads.set(key,promise);
 try{return await promise;}finally{if(pendingReads.get(key)===promise)pendingReads.delete(key);}
}
async function readBoundAccountNow(login: string | number, server: string, password: string, expectedOwner?:{kind:"client"|"mentor";id:number}): Promise<BoundAccountStatus> {
  if (!/^\d+$/.test(String(login)) || Number(login)<=0 || !Number.isSafeInteger(Number(login)) || !server || typeof password !== "string" || !password)
    throw Error("Invalid account binding");
  let headers:Record<string,string>;
  try{
    // A hosted API cannot use its own loopback as a substitute for the private VPS.
    if(process.env.RENDER && !process.env.MT5_VPS_URL)throw Error();
    headers=mt5Headers();
  }catch{throw new AccountBindingError("MT5_GATEWAY_NOT_CONFIGURED",503);}
  let response:Response;
  try { response = await fetch(`${MT5_VPS_BASE}/observer/account-status`, {
    method: "POST", redirect: "error", headers,
    body: JSON.stringify({ login: Number(login), server, password }), signal: AbortSignal.timeout(20000),
  }); } catch(error) {
    const name=error instanceof Error?error.name:"";
    throw new AccountBindingError(name==="TimeoutError"||name==="AbortError"?"MT5_GATEWAY_TIMEOUT":"MT5_GATEWAY_UNAVAILABLE",503);
  }
  const data: any = await response.json().catch(() => null);
  if (!response.ok) {
    if(response.status===401)throw new AccountBindingError("MT5_GATEWAY_AUTH_REJECTED",503);
    if(data?.code==="UNSUPPORTED_ACCOUNT_CONFIGURATION")throw new AccountBindingError("UNSUPPORTED_ACCOUNT_CONFIGURATION",422);
    if (data?.code === "ACCOUNT_NOT_ASSIGNED") throw new AccountBindingError("ACCOUNT_NOT_ASSIGNED",409);
    if (data?.code === "ACCOUNT_PROOF_REJECTED") throw new AccountBindingError("ACCOUNT_PROOF_REJECTED",422);
    throw new AccountBindingError("MT5_SESSION_UNAVAILABLE",503);
  }
  const readonly=data?.read_only===true;
  let owner:BoundAccountStatus["owner"];
  if(data?.owner_kind!==undefined||data?.owner_id!==undefined){
    if(!["client","mentor"].includes(data.owner_kind)||!Number.isSafeInteger(data.owner_id)||data.owner_id<=0||!expectedOwner||expectedOwner.kind!==data.owner_kind||expectedOwner.id!==data.owner_id)throw Error("Account tenant binding does not match authenticated owner");
    owner={kind:data.owner_kind,id:data.owner_id};
  }
  const validJournal=readonly ? data.protocol==="EA_READ_ONLY_STATUS_V1" && data.financial_routes===false && data.execution_enabled===false && data.journal_bound===false && data.journal_holds===null && (data.emergency_stop_active===null || typeof data.emergency_stop_active==="boolean") : typeof data?.emergency_stop_active==="boolean" && data.journal_bound===true && Number.isSafeInteger(data.journal_holds) && data.journal_holds>=0;
  const liveStatusAllowed=data?.account_mode==="live" && ((readonly && data.execution_enabled===false) || (process.env.EA_BOT_LIVE_EXECUTION_ENABLED==="1" && owner!==undefined));
  const validBroker=typeof data?.broker==="string"&&/^[a-z0-9][a-z0-9-]{0,63}$/.test(data.broker);
  if(data?.success===true && (!validBroker || (data.account_mode==="live" && !liveStatusAllowed)))
    throw new AccountBindingError("UNSUPPORTED_ACCOUNT_CONFIGURATION",422);
  if (!response.ok || data?.success !== true || data.connected !== true || data.simulation !== false || (data.account_mode !== "demo" && !liveStatusAllowed) ||
      data.login !== Number(login) || data.server !== server || !validBroker || !["mentor","client"].includes(data.role) ||
      typeof data.execution_enabled !== "boolean" || !validJournal || !Number.isSafeInteger(data.open_positions) || data.open_positions < 0 || !Number.isSafeInteger(data.pending_orders) || data.pending_orders < 0)
    throw Error("Provisioned account verification unavailable");
  if(data.execution_enabled && (data.emergency_stop_active || (data.journal_holds!==null && data.journal_holds>0) || data.role!=="client"))
    throw Error("Contradictory account safety snapshot");
  // Explicit projection: never return upstream credentials, names or debug text.
  const cash = (v: unknown) => typeof v === "number" && Number.isFinite(v) ? v : null;
  return { success:true, connected:true, simulation:false, account_mode:data.account_mode,login:data.login,server:data.server,broker:data.broker,role:data.role,
    execution_enabled:data.execution_enabled, emergency_stop_active:data.emergency_stop_active,journal_bound:data.journal_bound,read_only:readonly,
    ...(owner?{owner}:{}),currency:typeof data.currency === "string" && /^[A-Z]{3}$/.test(data.currency) ? data.currency : null,
    balance:cash(data.balance),equity:cash(data.equity),profit:cash(data.profit),
    leverage:Number.isSafeInteger(data.leverage)&&data.leverage>0?data.leverage:null,open_positions:data.open_positions,pending_orders:data.pending_orders,journal_holds:data.journal_holds };
}

export interface BrokerSnapshot {
  observedAt:string; historyFrom:string; truncated:Record<string,boolean>;
  positions:Record<string,string|number>[]; orders:Record<string,string|number>[];
  deals:Record<string,string|number>[]; historyOrders:Record<string,string|number>[];
}
/** Read only the enrolled binding. No raw SDK metadata or upstream diagnostics escape. */
export async function readBoundSnapshot(login:string,server:string,password:string,broker:string):Promise<BrokerSnapshot> {
  if(!/^[1-9]\d*$/.test(login) || !Number.isSafeInteger(Number(login)) || !server || !password)throw Error("ACCOUNT_NOT_CONFIGURED");
  const response=await fetch(`${MT5_VPS_BASE}/observer/account-snapshot`,{method:"POST",redirect:"error",headers:mt5Headers(),body:JSON.stringify({login:Number(login),server,password}),signal:AbortSignal.timeout(20000)});
  const data:any=await response.json().catch(()=>null);
  if(!response.ok || data?.success!==true || data.simulation!==false || !["demo","live"].includes(data.account_mode) || data.login!==Number(login) || data.server!==server || data.broker!==broker || data.role!=="client")throw Error("BROKER_SNAPSHOT_UNAVAILABLE");
  const fields=new Set(["ticket","identifier","time","type","magic","volume","price_open","price_current","sl","tp","profit","symbol","time_setup","time_done","state","volume_initial","volume_current","order","entry","position_id","price","commission","swap"]);
  const ids=new Set(["ticket","identifier","order","position_id"]);
  const out:any={};
  for(const name of ["positions","orders","deals","historyOrders"]){
    if(!Array.isArray(data[name]) || data[name].length>200 || typeof data.truncated?.[name]!=="boolean")throw Error("BROKER_SNAPSHOT_INVALID");
    out[name]=data[name].map((row:any)=>{
      if(!row || typeof row!=="object" || Array.isArray(row))throw Error("BROKER_SNAPSHOT_INVALID");
      const result:Record<string,string|number>={};
      for(const [k,v] of Object.entries(row))if(fields.has(k)){
        if(k==="symbol" ? typeof v!=="string" || !/^[^\x00-\x1f\x7f]{1,64}$/.test(v) : ids.has(k) ? typeof v!=="string" || !/^\d{1,20}$/.test(v) : typeof v!=="number" || !Number.isFinite(v))throw Error("BROKER_SNAPSHOT_INVALID");
        result[k]=v as string|number;
      }
      if(!result.ticket || !result.symbol)throw Error("BROKER_SNAPSHOT_INVALID");
      return result;
    });
  }
  if(typeof data.observed_at!=="string" || typeof data.history_from!=="string" || !Number.isFinite(Date.parse(data.observed_at)) || !Number.isFinite(Date.parse(data.history_from)))throw Error("BROKER_SNAPSHOT_INVALID");
  const age=Date.now()-Date.parse(data.observed_at);if(age< -5000 || age>30000)throw Error("BROKER_SNAPSHOT_STALE");
  return {...out,observedAt:data.observed_at,historyFrom:data.history_from,truncated:Object.fromEntries(["positions","orders","deals","historyOrders"].map(k=>[k,data.truncated[k]]))};
}
