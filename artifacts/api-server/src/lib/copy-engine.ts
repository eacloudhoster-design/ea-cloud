import {traceExecution,executionStage,executionTrace} from './execution-trace';
import {copyTiming,followerConcurrency} from './copy-timing';
import {receivingAccount} from './receiving-account';
import {effectiveCopySettings,policyVolume,automaticClientPolicy} from "./copy-policy";
import {executeObserver} from "./observer-execution";
import {syncObserverPosition,sizeObserverPosition,receivingSessions} from "./observer-vps";
import { recordExecutionActivity } from "./trading-activity";
import {
  db,pool,
  appAccessTable,
  licensesTable,
  clientSettingsTable,
  mentorCopyPoliciesTable,
  symbolPairsTable,
  clientSymbolConfigsTable,
  tradeExecutionsTable,
  usersTable,
  type TradeSignal,
  type AppAccess,
  type ClientSettings,
  type SymbolPair,
} from "@workspace/db";
import { eq, and, or, isNull, inArray, desc, sql } from "drizzle-orm";
import type { Logger } from "pino";
import { decryptMT5Password } from "./mt5-crypto";
import { type VpsResult } from "./mt5-vps";
import { broadcastToClient } from "../ws";

const num = (v: unknown): number | null => {
  if (v === null || v === undefined || v === "") return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
};

// Map a mentor's orderType to a market BUY/SELL the VPS understands.
function resolveAction(orderType: string): "BUY" | "SELL" {
  return orderType.toUpperCase().startsWith("SELL") ? "SELL" : "BUY";
}

// Resolve copy volume from the signal, honouring the client's lot-sizing config.
// A per-pair `customLot` (from the client's symbol config) takes precedence over
// the global lot-sizing mode when present. The maxLotSize cap always applies.
export function resolveVolume(signalLots: number | null, s: ClientSettings, customLot: number | null = null, brokerQuantizes = false): number {
  const base = signalLots ?? 0;
  let vol: number;
  if (customLot !== null && customLot > 0) {
    vol = customLot;
  } else {
    switch (s.lotMode) {
      case "fixed":
        vol = num(s.fixedLotSize) ?? base;
        break;
      case "multiplier":
        vol = base * (num(s.lotMultiplier) ?? 1);
        break;
      default: // Missing verified stop-distance/account economics: never silently size risk_percent 1:1.
        return 0;
    }
  }
  const cap = num(s.maxLotSize);
  if (cap !== null && cap > 0) vol = Math.min(vol, cap);
  if (!brokerQuantizes) vol = Math.round(vol * 100) / 100; // Preserve legacy OPEN behavior; observer targets are floored by broker constraints.
  return vol > 0 ? vol : 0;
}

// Map a signal's symbol to the mentor's canonical pair name. Matches either the
// pair's canonical name or any of its broker variations (case-insensitive).
// Returns null when the mentor has not configured a pair for this symbol — in
// which case the copy engine falls back to the raw signal symbol + global lots.
function resolvePairName(symbol: string, pairs: SymbolPair[]): string | null {
  const sym = symbol.trim().toLowerCase();
  if (!sym) return null;
  for (const p of pairs) {
    if (p.pairName.trim().toLowerCase() === sym) return p.pairName;
    const vars = p.variations.split(",").map((v) => v.trim().toLowerCase()).filter(Boolean);
    if (vars.includes(sym)) return p.pairName;
  }
  return null;
}

// Build a redacted, whitelisted view of the VPS response for storage/logging.
// NEVER persist or log the raw response blob — that is the only place a leaked
// credential could surface if the VPS contract ever changed.
function vpsSummary(r: VpsResult): Record<string, unknown> {
  const raw = (r.data && typeof r.data === "object") ? (r.data as Record<string, any>) : null;
  const inner = (raw && raw.data && typeof raw.data === "object") ? raw.data as Record<string, any> : raw;
  return {
    ok: r.ok,
    httpStatus: r.httpStatus,
    // Preserve explicit safety facts from the worker receipt. Missing evidence is
    // unknown, never inferred safe from HTTP status or a successful mock fill.
    simulation: typeof raw?.simulation === "boolean" ? raw.simulation : null,
    financialExecution: typeof raw?.financial_execution === "boolean" ? raw.financial_execution : null,
    uncertain: typeof raw?.uncertain === "boolean" ? raw.uncertain : null,
    code: typeof raw?.code === "string" && /^[A-Z_]{1,40}$/.test(raw.code) ? raw.code : null,
    message: r.message,
    ticket: r.ticket,
    retcode: r.retcode,
    deal: inner?.deal ?? null,
    order: inner?.order ?? null,
    volume: inner?.volume ?? null,
    price: inner?.price ?? null,
    partial: inner?.partial ?? null,
    allocation: typeof inner?.allocation==='string'&&/^[a-f0-9]{64}$/.test(inner.allocation)?inner.allocation:null,
    magic: Number.isSafeInteger(inner?.magic)?inner?.magic:null,
    symbol: typeof inner?.symbol==='string'?inner.symbol:null,
    tickets: Array.isArray(inner?.tickets)?inner.tickets.filter((v:unknown)=>typeof v==='string'&&/^\d+$/.test(v)).slice(0,100):[],
    workerRequestMs: typeof raw?.worker_request_elapsed_ms==='number'&&Number.isFinite(raw.worker_request_elapsed_ms)&&raw.worker_request_elapsed_ms>=0?raw.worker_request_elapsed_ms:null,
    gatewayWorkerRoundTripMs:typeof raw?.gateway_worker_round_trip_ms==='number'&&Number.isFinite(raw.gateway_worker_round_trip_ms)&&raw.gateway_worker_round_trip_ms>=0?raw.gateway_worker_round_trip_ms:null,
    executionMetrics:raw?.execution_metrics&&typeof raw.execution_metrics==='object'?Object.fromEntries(Object.entries(raw.execution_metrics).filter(([k,v])=>/^(authority_ms|read_(positions_get|orders_get|history_orders_get|history_deals_get|symbol_info|symbol_info_tick|symbol_select)_ms)(_calls)?$|^lock_wait_ms$/.test(k)&&typeof v==='number'&&Number.isFinite(v)&&v>=0)):null,
    detail: raw?.detail ?? null, // FastAPI error detail (e.g. "Not Found")
  };
}

// Broadcast a real-time execution update to the owning client.
function pushUpdate(clientId: number, execution: unknown) {
  try {
    broadcastToClient(clientId, { type: "TRADE_EXECUTION", execution });
    void recordExecutionActivity(clientId,execution as Parameters<typeof recordExecutionActivity>[1]);
  } catch {
    // WS delivery is best-effort; never let it break execution.
  }
}

// Outcome of attempting one client for one signal — drives signal-level retry.
export type ClientOutcome = "success" | "failed_retryable" | "failed_terminal" | "skipped" | "already_done";

async function recordSkip(
  signal: TradeSignal,
  client: AppAccess,
  reason: string,
  log: Logger,
  accountKey?:string,
  timing?:ReturnType<typeof copyTiming>,
): Promise<ClientOutcome> {
  const [row] = await db.insert(tradeExecutionsTable).values({
    signalId: signal.id,
    mentorId: signal.mentorId,
    clientId: client.id,
    signalKind: signal.signal,
    symbol: signal.symbol,
    action: signal.signal === "OPEN" ? resolveAction(signal.orderType) : signal.signal,
    status: "skipped",
    ...(accountKey?{vpsResponse:JSON.stringify({accountKey})}:{}),
    errorMessage: reason,
    mentorTicket: signal.ticket ?? null,
  }).returning();
  log.info({ mentorId: signal.mentorId, clientId: client.id, signalId: signal.id, reason }, "[CopyEngine] client skipped");
  pushUpdate(client.id, row);
  return "skipped";
}

// Idempotency guard. A signal may be processed more than once (retry after a
// VPS failure, or resume after a restart). Decide whether this client still
// needs work, based on its latest execution row for THIS signal:
//   success / skipped              -> done, never redo
//   failed & retryable=0 (terminal/interrupted) -> never redo (avoid duplicate fills)
//   failed & retryable=1           -> re-attempt (the order never executed)
//   pending                        -> in-flight elsewhere -> do not touch
//   no row                         -> first attempt
// Returns "already_done" when the client should be skipped this pass.
function outcomeFromExecution(prev:{status:string;retryable:number}|null,idempotent=false):ClientOutcome|null {
  if(!prev)return null;
  if(prev.status==='success')return 'success';
  if(prev.status==='skipped')return 'skipped';
  if(prev.status==='pending')return idempotent?null:'already_done';
  if(prev.status==='failed')return prev.retryable===1?null:'failed_terminal';
  return null;
}

function finalize(result: VpsResult, log: Logger, ctx: Record<string, unknown>) {
  log.info(
    { ...ctx, ok: result.ok, ticket: result.ticket, retcode: result.retcode, attempts: result.attempts, vpsResponse: vpsSummary(result) },
    result.ok ? "[CopyEngine] execution success" : "[CopyEngine] execution failed",
  );
}

// Find the client's own ticket for a mentor position (for CLOSE / MODIFY).
async function findClientTicket(clientId: number, mentorTicket: string | null): Promise<string | null> {
  if (!mentorTicket) return null;
  const [prior] = await db.select({ ticket: tradeExecutionsTable.ticket })
    .from(tradeExecutionsTable)
    .where(and(
      eq(tradeExecutionsTable.clientId, clientId),
      eq(tradeExecutionsTable.mentorTicket, mentorTicket),
      eq(tradeExecutionsTable.status, "success"),
      eq(tradeExecutionsTable.signalKind, "OPEN"),
    ))
    .orderBy(desc(tradeExecutionsTable.createdAt),desc(tradeExecutionsTable.id))
    .limit(1);
  return prior?.ticket ?? null;
}

// Persist a finished VPS attempt and broadcast it. Returns the client outcome.
async function settleExecution(
  executionId: number,
  clientId: number,
  result: VpsResult,
  log: Logger,
  accountKey?:string,
  timing?:ReturnType<typeof copyTiming>,
): Promise<ClientOutcome> {
  const retryable = !result.ok && result.retriable;
  const brokerSymbol=(result.data as any)?.data?.symbol;
  const mappedSymbol=typeof brokerSymbol==='string'&&brokerSymbol.length<=64?{symbol:brokerSymbol}:{};
  const [updated] = await db.update(tradeExecutionsTable).set({
    ...mappedSymbol,
    status: result.ok ? "success" : "failed",
    ticket: result.ticket,
    retcode: result.retcode,
    attempts: result.attempts,
    retryable: retryable ? 1 : 0,
    vpsResponse: JSON.stringify(accountKey?{accountKey,summary:{...vpsSummary(result),timing}}:{...vpsSummary(result),timing}),
    errorMessage: result.ok ? null : (result.message ?? "VPS execution failed"),
  }).where(eq(tradeExecutionsTable.id, executionId)).returning();
  pushUpdate(clientId, updated);
  if (result.ok) return "success";
  return retryable ? "failed_retryable" : "failed_terminal";
}

async function executeForClient(signal: TradeSignal, client: AppAccess, eaName: string, canonicalPair: string | null, log: Logger, observerDispatch: typeof syncObserverPosition, receiving?:any): Promise<ClientOutcome> {
  const accountKey=receiving?JSON.stringify([receiving.login,receiving.server]):undefined;
  const skip=(reason:string)=>recordSkip(signal,client,reason,log,accountKey);
  const [configuration]=await executionStage('client_settings_risk_and_symbol',()=>db.select({settings:clientSettingsTable,activeSince:process.env.EA_AUTOMATIC_LICENSE_ROUTING==='1'?sql<string|null>`(SELECT coalesce(c.consent_started_at,c.created_at) FROM ea_bot_runtime r JOIN ea_bot_commands c ON c.id=r.command_id WHERE r.owner_id=${client.id} AND r.state='active' AND r.desired=true)`:sql<null>`NULL`,policy:mentorCopyPoliciesTable,symbol:clientSymbolConfigsTable,prior:sql<{status:string;retryable:number}|null>`(SELECT json_build_object('status',status,'retryable',retryable) FROM ${tradeExecutionsTable} WHERE signal_id=${signal.id} AND client_id=${client.id} AND ${accountKey?sql`(vps_response::jsonb->>'accountKey')=${accountKey}`:sql`(vps_response IS NULL OR vps_response::jsonb->>'accountKey' IS NULL)`} ORDER BY created_at DESC,id DESC LIMIT 1)`})
    .from(appAccessTable)
    .leftJoin(clientSettingsTable,eq(clientSettingsTable.clientId,appAccessTable.id))
    .leftJoin(mentorCopyPoliciesTable,and(eq(mentorCopyPoliciesTable.clientId,client.id),eq(mentorCopyPoliciesTable.mentorId,signal.mentorId)))
    .leftJoin(clientSymbolConfigsTable,canonicalPair?and(eq(clientSymbolConfigsTable.clientId,client.id),eq(clientSymbolConfigsTable.pairName,canonicalPair)):sql`false`)
    .where(eq(appAccessTable.id,client.id)).limit(1));
  // Same latest-row guard and account scope, in the configuration snapshot.
  const prior=outcomeFromExecution(configuration?.prior??null,!!signal.observerEventId);
  if(prior!==null){
    log.info({signalId:signal.id,clientId:client.id,prior},'[CopyEngine] client already settled — skipping');
    if(signal.observerEventId&&prior==='failed_terminal')return prior;
    return prior==='skipped'||prior==='success'?prior:'already_done';
  }
  const storedSettings=configuration?.settings,policy=configuration?.policy ?? (process.env.EA_AUTOMATIC_LICENSE_ROUTING==='1'?automaticClientPolicy(configuration?.settings):null);
  const settings=storedSettings?effectiveCopySettings(storedSettings,policy):null;
  if(settings)settings.executionStartedAt=configuration?.activeSince;
  if(settings&&receiving){const selected=settings.mt5Login===receiving.login&&settings.mt5Server===receiving.server;Object.assign(settings,{mt5Login:receiving.login,mt5Server:receiving.server,mt5Broker:receiving.broker,encryptedMt5Password:receiving.encrypted_password,mt5Connected:true,accountScopedAllocation:!selected});}
  if(!settings)return skip("Explicit mentor allocation policy and valid client limits required");

  // 1. Bot must be enabled.
  if (!settings || settings.copyingEnabled !== true) {
    return skip("Bot disabled (copying paused)");
  }
  // 2. MT5 must be reachable with a login + server.
  if (!settings.mt5Connected || !settings.mt5Login || !settings.mt5Server) {
    return skip("MT5 not connected");
  }
  // 2b. Connected flag set but NO stored credentials. The connect flow always
  // persists the encrypted password alongside mt5Connected=true, so a missing
  // password means a stale/legacy row (e.g. connected before the password
  // column existed). We cannot dispatch to the VPS without it — surface an
  // actionable reason instead of the generic "MT5 not connected".
  if (!settings.encryptedMt5Password) {
    return skip("MT5 credentials missing — please reconnect your account");
  }

  // Decrypt the password in memory only — never logged or persisted in plaintext.
  let password: string;
  try {
    password = decryptMT5Password(settings.encryptedMt5Password);
  } catch (err) {
    log.error({ clientId: client.id, err }, "[CopyEngine] password decrypt failed");
    return skip("Stored credentials could not be decrypted");
  }

  const baseCtx = {
    mentorId: signal.mentorId,
    clientId: client.id,
    clientMt5Login: settings.mt5Login,
    clientMt5Server: settings.mt5Server,
    signalId: signal.id,
  };

  if(signal.signal==="SYNC") {
    if(!signal.observerEventId)return skip("Unregistered observer signal");
    let symbol=signal.symbol,customLot:number|null=null;
    if(canonicalPair){const cfg=configuration?.symbol;if(cfg?.selectedSymbol)symbol=cfg.selectedSymbol;customLot=num(cfg?.customLotSize);}
    if(receiving&&settings.accountScopedAllocation)symbol=canonicalPair||signal.symbol;
    const [pending]=await db.insert(tradeExecutionsTable).values({signalId:signal.id,mentorId:signal.mentorId,clientId:client.id,signalKind:"SYNC",symbol,action:"SYNC",status:"pending",mentorTicket:signal.ticket,...(accountKey?{vpsResponse:JSON.stringify({accountKey})}:{})}).returning();
    pushUpdate(client.id,pending);
    const startedAt=Date.now(),started=performance.now();
    const result=await executionStage('observer_validation_and_dispatch',()=>executeObserver(signal,client,settings,password,symbol,async source=>{
      let lots=resolveVolume(source,settings,customLot,true);
      if(settings.lotMode==='risk_percent'&&customLot===null){
        const raw=JSON.parse(signal.rawPayload??'null');if(!raw)throw Error("Registered observer payload required");
        lots=await sizeObserverPosition({login:settings.mt5Login!,server:settings.mt5Server!,password,symbol,side:raw.side==='SELL'?1:0,method:'risk_percent',risk_percent:Number(settings.riskPercent),stop_loss:Number(signal.stopLoss),max_lots:Number(settings.maxLotSize),...(raw.protocol==='EA_OBSERVER_PENDING_V1'?{entry_price:Number(raw.price)}:{})});
      }
      return policyVolume(lots,source,policy);
    },observerDispatch));
    const timing={...copyTiming(signal.createdAt,startedAt,performance.now()-started),stages:executionTrace()};
    log.info({signalId:signal.id,clientId:client.id,executionId:pending.id,ok:result.ok,retcode:result.retcode,timing,stages:executionTrace()},'[CopyEngine] observer receipt timing; broker fill requires broker evidence');
    return settleExecution(pending.id,client.id,result,log,accountKey,timing);
  }

  // ── OPEN ────────────────────────────────────────────────────────────────
  if (signal.signal === "OPEN")return skip("Legacy opening disabled; authenticated observer lifecycle required");

  // Legacy ticket mutations cannot establish an assigned absolute-target scope.
  // Never fall back to a separate MT5 URL/controller for these old records.
  return skip("Legacy ticket mutation requires manual reconciliation through the assigned gateway");
}

export interface SignalRunResult {
  clientCount: number;
  attempted: number;          // clients that ran this pass
  succeeded: number;
  failedRetryable: number;    // VPS unreachable/transient — worth retrying the signal
  failedTerminal: number;     // deterministic failure — will not change on retry
  skipped: number;
}

// Fan a single mentor signal out to every subscribed client.
// One client failing must NOT stop the others, so each is wrapped in try/catch.
// Returns a per-outcome tally so the worker can decide whether to retry the signal.
export async function runSignal(signal: TradeSignal, log: Logger, observerDispatch: typeof syncObserverPosition = syncObserverPosition, sessionRegistry: typeof receivingSessions = receivingSessions): Promise<SignalRunResult> {
  return traceExecution(()=>runSignalMeasured(signal,log,observerDispatch,sessionRegistry));
}
async function runSignalMeasured(signal:TradeSignal,log:Logger,observerDispatch:typeof syncObserverPosition,sessionRegistry:typeof receivingSessions):Promise<SignalRunResult>{
  const runStartedAt=Date.now();
  const [clients,mentors,pairs]=await executionStage('mentor_subscribers_and_symbols',()=>Promise.all([
    db.select().from(appAccessTable)
    .where(or(eq(appAccessTable.mentorId, signal.mentorId),and(
      isNull(appAccessTable.mentorId),
      inArray(appAccessTable.licenseKey,db.select({key:licensesTable.key}).from(licensesTable).where(eq(licensesTable.mentorId,signal.mentorId))),
    ))),
    db.select({ robotName: usersTable.robotName })
    .from(usersTable).where(eq(usersTable.id, signal.mentorId)).limit(1),
    db.select().from(symbolPairsTable)
    .where(and(eq(symbolPairsTable.mentorId, signal.mentorId), eq(symbolPairsTable.isActive, true)))
  ]));
  const eaName=(mentors[0]?.robotName??'').trim();
  const canonicalPair = resolvePairName(signal.symbol, pairs);

  const approved = clients.filter((c) => c.status === "approved");

  // Full subscriber-selection trace: every app_access row mapped to this mentor,
  // its approval status, and which ones were actually selected for execution.
  log.info(
    {
      signalId: signal.id,
      mentorId: signal.mentorId,
      kind: signal.signal,
      eaName: eaName || "(none — using fallback)",
      subscribersFound: clients.length,
      subscribersApproved: approved.length,
      candidates: clients.map((c) => ({ clientId: c.id, status: c.status })),
      selectedClientIds: approved.map((c) => c.id),
    },
    "[CopyEngine] processing signal — subscriber selection",
  );

  if (approved.length === 0) {
    log.warn(
      { signalId: signal.id, mentorId: signal.mentorId, subscribersFound: clients.length },
      "[CopyEngine] NO approved subscribers mapped to this mentor — nothing to execute (check app_access.mentor_id linkage)",
    );
  }

  const tally: SignalRunResult = {
    clientCount: clients.length, attempted: 0, succeeded: 0,
    failedRetryable: 0, failedTerminal: 0, skipped: 0,
  };

  // Additional accounts require BOTH original ownership and an explicit active
  // private SDK session. Merely linking an account never enables copying.
  const sessions=process.env.COPY_ENGINE_MULTI_ACCOUNT==='1'?await executionStage('receiving_session_registry',()=>sessionRegistry()):null;
  const queue:Array<{client:AppAccess;receiving?:any}>=[];
  const eligible=clients.filter(c=>c.status==='approved'&&sessions?.some(v=>v.owner_id===c.id));
  // Same fresh owned/disconnected/foreign legacy records, in one round trip.
  const receivingRows=eligible.length?await executionStage('receiving_settings_inventory_batch',()=>db.select({owner:appAccessTable.id,legacy:clientSettingsTable,inventory:sql<any[]>`(SELECT coalesce(json_agg(json_build_object('login',i.login,'server',i.server,'broker',i.broker,'account_mode',i.account_mode,'encrypted_password',i.encrypted_password,'owner_kind',i.owner_kind,'owner_id',i.owner_id,'state',i.state,'account_role',i.account_role)),'[]'::json) FROM mt5_account_inventory i WHERE (i.owner_kind='client' AND i.owner_id=${appAccessTable.id}) OR (i.login=${clientSettingsTable.mt5Login} AND i.server=${clientSettingsTable.mt5Server}))`})
    .from(appAccessTable).leftJoin(clientSettingsTable,eq(clientSettingsTable.clientId,appAccessTable.id))
    .where(inArray(appAccessTable.id,eligible.map(c=>c.id)))):[];
  for(const client of clients){
    if(!sessions){queue.push({client});continue;}
    if(client.status!=='approved')continue;
    const clientSessions=sessions.filter(v=>v.owner_id===client.id);
    if(!clientSessions.length)continue; // No authorized worker: avoid unused credential/DB requests.
    const accountRows=receivingRows.find(r=>r.owner===client.id);
    const legacy=accountRows?.legacy;
    for(const session of clientSessions){
      const receiving=receivingAccount(session,client.id,accountRows?.inventory??[],legacy);
      if(!receiving){log.warn({clientId:client.id,signalId:signal.id},'Receiving account disconnected or original ownership changed; account excluded');continue;}
      queue.push({client,receiving});
    }
  }
  const jobCount=queue.length;

  const consume=async()=>{
  for (;;) {
    const job=queue.shift();if(!job)return;const {client,receiving}=job;
    if (client.status !== "approved") {
      log.info({ clientId: client.id, status: client.status }, "[CopyEngine] client not approved — skipping");
      continue;
    }
    try {
      const outcome = await traceExecution(()=>executeForClient(signal, client, eaName, canonicalPair, log,observerDispatch,receiving));
      switch (outcome) {
        case "success": tally.succeeded++; tally.attempted++; break;
        case "failed_retryable": tally.failedRetryable++; tally.attempted++; break;
        case "failed_terminal": tally.failedTerminal++; tally.attempted++; break;
        case "skipped": tally.skipped++; break;
        case "already_done": break; // settled by a prior pass — no work this time
      }
    } catch (err) {
      // An unexpected error (e.g. DB blip) is treated as retryable so the signal
      // is re-queued rather than silently dropping this client.
      tally.failedRetryable++;
      log.error({ mentorId: signal.mentorId, clientId: client.id, signalId: signal.id, err }, "[CopyEngine] client execution errored — will retry");
    }
  }

  };
  await Promise.all(Array.from({length:followerConcurrency(jobCount)},()=>consume()));

  log.info({ mentorId: signal.mentorId, signalId: signal.id, ...tally, queueBeforeRunMs:Math.max(0,runStartedAt-new Date(signal.createdAt).getTime()),stages:executionTrace() }, "[CopyEngine] signal processing complete");
  return tally;
}
