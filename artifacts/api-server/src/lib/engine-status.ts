import {effectiveCopySettings,automaticClientPolicy} from "./copy-policy";
import { db, appAccessTable,mentorCopyPoliciesTable,clientSettingsTable, tradeExecutionsTable, observerAllocationsTable } from "@workspace/db";
import { and, eq, desc } from "drizzle-orm";
import { decryptMT5Password } from "./mt5-crypto";
import { readBoundAccount, accountBindingFailure } from "./mt5-account-status";
/** Read-only account-owned status. Stored connected=true is never live evidence. */
export async function clientEngineStatus(clientId: number, probe = false, mentorId?:number, includeAccountFinancials = false) {
  const [settings] = await db.select().from(clientSettingsTable).where(eq(clientSettingsTable.clientId, clientId)).limit(1);
  const recent = await db.select({id:tradeExecutionsTable.id,signalId:tradeExecutionsTable.signalId,status:tradeExecutionsTable.status,
    symbol:tradeExecutionsTable.symbol,kind:tradeExecutionsTable.signalKind,ticket:tradeExecutionsTable.ticket,
    attempts:tradeExecutionsTable.attempts,retryable:tradeExecutionsTable.retryable,updatedAt:tradeExecutionsTable.updatedAt})
    .from(tradeExecutionsTable).where(and(eq(tradeExecutionsTable.clientId,clientId),mentorId ? eq(tradeExecutionsTable.mentorId,mentorId) : undefined)).orderBy(desc(tradeExecutionsTable.id)).limit(20);
  const mappings = await db.select({id:observerAllocationsTable.id,symbol:observerAllocationsTable.symbol,scale:observerAllocationsTable.scale})
    .from(observerAllocationsTable).where(and(eq(observerAllocationsTable.clientId,clientId),mentorId ? eq(observerAllocationsTable.mentorId,mentorId) : undefined)).orderBy(desc(observerAllocationsTable.createdAt)).limit(50);
  let live: Awaited<ReturnType<typeof readBoundAccount>> | null = null;
  let code = !settings?.mt5Login || !settings.mt5Server ? "ACCOUNT_NOT_CONFIGURED" : settings?.mt5Connected===false?"ACCOUNT_DISCONNECTED":"NOT_PROBED";
  if (probe && settings?.mt5Connected===true && settings.mt5Login && settings.mt5Server && settings.encryptedMt5Password) {
    try {
      live=await readBoundAccount(settings.mt5Login,settings.mt5Server,decryptMT5Password(settings.encryptedMt5Password),{kind:"client",id:clientId});
      if(live.role!=="client" || (settings.mt5Broker && live.broker!==settings.mt5Broker))throw Error("Binding mismatch");
      code=live.read_only?`VERIFIED_${live.account_mode.toUpperCase()}_READ_ONLY`:"VERIFIED_DEMO";
    } catch(error) { live=null;code=accountBindingFailure(error).code; }
  }
  const [owner]=await db.select({mentorId:appAccessTable.mentorId}).from(appAccessTable).where(eq(appAccessTable.id,clientId)).limit(1);
  let [policy]=await db.select().from(mentorCopyPoliciesTable).where(and(eq(mentorCopyPoliciesTable.clientId,clientId),eq(mentorCopyPoliciesTable.mentorId,owner?.mentorId??0))).limit(1);
  if(!policy && process.env.EA_AUTOMATIC_LICENSE_ROUTING==='1')policy=automaticClientPolicy(settings) as any;
  const allocationApproved=!!(settings && policy?.enabled===true && effectiveCopySettings(settings,policy));
  const copyingRequested=settings?.copyingEnabled === true;
  return { clientId,observedAt:new Date().toISOString(),account:settings?.mt5Login ? {login:settings.mt5Login,server:settings.mt5Server,broker:settings.mt5Broker,storedConnected:settings.mt5Connected}:null,
    connection:{code,verified:live!==null,...(live?{mode:live.account_mode,readOnly:live.read_only,positions:live.open_positions,pendingOrders:live.pending_orders,currency:live.currency,...(includeAccountFinancials?{broker:live.broker,balance:live.balance,equity:live.equity,profit:live.profit,leverage:live.leverage}:{})}: {})},
    copier:{requested:copyingRequested,state:!copyingRequested?"paused":!live?(code==="ACCOUNT_DISCONNECTED"?"disconnected":"unverified"):live.read_only?"read_only":live.journal_holds!==null && live.journal_holds>0?"review_required":!settings?.mt5Connected || live.emergency_stop_active || !live.execution_enabled?"blocked":!allocationApproved?"allocation_blocked":"worker_permitted",
      mentorAllocationApproved:allocationApproved,executionPermitted:!!(allocationApproved && copyingRequested && settings?.mt5Connected && live?.execution_enabled && !live.read_only && live.emergency_stop_active===false && live.journal_holds===0),unresolvedJournalHolds:live?.journal_holds ?? null,emergencyStopActive:live?.emergency_stop_active ?? null,
      workerExecutionPermitted:!!(live?.execution_enabled && !live.read_only && live.emergency_stop_active===false && live.journal_holds===0),endToEndAcceptanceVerified:false},
    mappings,recentExecutions:recent.map(row=>({...row,errorCode:row.status==="failed"?"EXECUTION_FAILED_REVIEW_REQUIRED":null})),
    limitations:["Mappings are retained allocations, not a live position count","No retries, reconciliation holds or execution flags are changed by status reads","Worker permission is not end-to-end trading acceptance"] };
}
