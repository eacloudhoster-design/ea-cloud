import {matchesTradeComment} from './trade-comment-format';
import { createHash } from 'node:crypto';
import { db, clientSettingsTable } from '@workspace/db';
import { eq } from 'drizzle-orm';
import { licensedMentorBot } from './trade-comment';
import { decryptMT5Password } from './mt5-crypto';
import { syncObserverPosition, scannerAccountRead } from './observer-vps';
import { effectiveCopySettings, automaticClientPolicy } from './copy-policy';
import { mentorCopyPoliciesTable } from '@workspace/db';
import { and } from 'drizzle-orm';
import { nonTradingRelease } from './release-mode';
import type { ScannerTradePlan } from '../../../../lib/api-zod/src/scanner-trading';

export const scannerRoutingKey = (clientId: number, login: string, server: string) =>
  createHash('sha256').update(JSON.stringify(['scanner-client-v1', clientId, login, server])).digest('hex');

/** Direct owned-account dispatch. Never inserts a mentor signal or broadcasts. */
export async function executeScannerPlan(clientId: number, input: {scanId: string; requestId: string; lotSize: number; positions: number; symbol: string; direction: 'BUY'|'SELL'}, plan: ScannerTradePlan, control?:{beforeEach:()=>Promise<void>}) {
  if (nonTradingRelease() || process.env.EA_MT5_MANAGEMENT_ONLY === '1') throw Error('MT5_EXECUTION_DISABLED');
  const mentor = await licensedMentorBot(clientId);
  const [row] = await db.select({settings: clientSettingsTable, policy: mentorCopyPoliciesTable})
    .from(clientSettingsTable).leftJoin(mentorCopyPoliciesTable, and(eq(mentorCopyPoliciesTable.clientId, clientId), eq(mentorCopyPoliciesTable.mentorId, mentor.mentorId)))
    .where(eq(clientSettingsTable.clientId, clientId)).limit(1);
  if(row && !row.policy && process.env.EA_AUTOMATIC_LICENSE_ROUTING==='1')row.policy=automaticClientPolicy(row.settings) as any;
  const settings = row?.settings && effectiveCopySettings(row.settings, row.policy);
  if (!settings?.mt5Connected || !settings.mt5Login || !settings.mt5Server || !settings.encryptedMt5Password) throw Error('MT5_ACCOUNT_REQUIRED');
  if (!plan.eligible || plan.type!=='MARKET' || !plan.entry || !plan.stopLoss || !plan.takeProfit) throw Error('SCANNER_ORDER_BLOCKED');
  const cap = Number(settings.maxLotSize), exposure = Number(row.policy?.maxExposureLots), count = Number(settings.maxOpenTrades), drawdown = Number(settings.maxDailyDrawdown);
  if (![cap, exposure, count, drawdown].every(v => Number.isFinite(v) && v > 0) || input.lotSize > cap || input.positions > count || input.lotSize * input.positions > exposure) throw Error('SCANNER_RISK_LIMIT_EXCEEDED');
  const password = decryptMT5Password(settings.encryptedMt5Password);
  const routingKey = scannerRoutingKey(clientId, settings.mt5Login, settings.mt5Server);
  const outcomes: Array<{position: number; status: 'accepted'; ticket: string; executionPrice?:number; suggestedEntry?:number|null; riskRewardRatio?:number; comment?:string} | {position: number; status: 'rejected'; reason: string}> = [];
  for (let index = 1; index <= input.positions; index++) {
    // Scope is stable across request IDs: a double click or changed UUID cannot
    // create another position for the same archived scan/position slot.
    try{await control?.beforeEach();}catch(error){if(outcomes.length)throw Object.assign(error instanceof Error?error:Error('SCANNER_AUTHORIZATION_REVOKED'),{confirmedOutcomes:outcomes});throw error;}
    const sourceKey = createHash('sha256').update(JSON.stringify(['scanner-order-v1', clientId, settings.mt5Login, settings.mt5Server, input.scanId, index])).digest('hex');
    const current = await licensedMentorBot(clientId);
    if (current.mentorId !== mentor.mentorId) throw Error('LICENCE_ASSOCIATION_MISMATCH');
    const base = {login: settings.mt5Login, server: settings.mt5Server, password, mentorBotName: current.botName,
      sourceKey, routingKey, revision: 1, symbol: input.symbol, target: input.lotSize * (input.direction === 'BUY' ? 1 : -1),
      sl: plan.stopLoss, tp: plan.takeProfit, maxVolume: cap, maxExposureLots: exposure, maxOpenTrades: count, maxDailyDrawdown: drawdown};
    const result = await syncObserverPosition(base);
    const proof = result.data as any;
    const ticket = proof?.data?.ticket;
    if (result.ok && typeof ticket === 'string' && /^[1-9][0-9]*$/.test(ticket)) {
      const accepted:any={position:index,status:'accepted',ticket};outcomes.push(accepted);
      try{
       const snapshot=await scannerAccountRead({login:settings.mt5Login,server:settings.mt5Server,password},'account-snapshot',{}) as any;
       const position=snapshot.positions?.find((p:any)=>String(p.ticket)===ticket);
       if(snapshot.success!==true||!position||position.symbol!==input.symbol||!matchesTradeComment(position.comment,current.botName)||!Number.isFinite(position.price_open)||position.price_open<=0)throw Error('SCANNER_FILL_PRICE_UNAVAILABLE');
       accepted.executionPrice=position.price_open;accepted.suggestedEntry=plan.suggestedEntry??null;const ratio=Math.abs(plan.takeProfit-position.price_open)/Math.abs(position.price_open-plan.stopLoss);if(Number.isFinite(ratio))accepted.riskRewardRatio=ratio;accepted.comment=position.comment;
      }catch{throw Object.assign(Error('SCANNER_EXECUTION_UNCERTAIN'),{uncertain:true,confirmedOutcomes:outcomes});}
    }
    else {
      if(proof?.uncertain===true||(result.httpStatus===0&&proof?.submission_started!==false))throw Object.assign(Error('SCANNER_EXECUTION_UNCERTAIN'),{uncertain:true,confirmedOutcomes:outcomes});
      const brokerRetcode=Number(proof?.data?.retcode??result.retcode);
      if(Number.isSafeInteger(brokerRetcode)&&brokerRetcode>=10000&&brokerRetcode<20000)throw Object.assign(Error('SCANNER_BROKER_REJECTED'),{publicReason:`Broker rejected the market order (MT5 retcode ${brokerRetcode}). `+(({10014:'Invalid volume.',10016:'Original Stop Loss or Take Profit is invalid at the market price.',10017:'Trading disabled.',10018:'Market closed.',10019:'Insufficient margin.',10021:'No current broker quote.',10030:'Unsupported broker filling mode.'} as Record<number,string>)[brokerRetcode]??'Check broker permissions and order constraints.'),confirmedOutcomes:outcomes});
      const rejection=({10014:'Invalid broker volume',10016:'Invalid broker SL/TP',10017:'Broker trading disabled',10018:'Market closed',10019:'Insufficient margin',10021:'No current broker quote',10030:'Unsupported broker filling mode'} as Record<number,string>)[Number(proof?.data?.retcode)];
      outcomes.push({position: index, status: 'rejected', reason: (rejection || result.message || 'Broker execution not confirmed; reconcile before retry').slice(0, 300)});
      // Never continue a batch after an uncertain broker response.
      if (proof?.uncertain === true || result.httpStatus === 0) {
        for (let rest = index + 1; rest <= input.positions; rest++) outcomes.push({position: rest, status: 'rejected', reason: 'Not submitted after uncertain execution'});
        break;
      }
    }
  }
  if (!outcomes.some(o => o.status === 'accepted')) { const reason=outcomes[0]?.status==='rejected'?outcomes[0].reason:''; const codes:Record<string,string>={'Insufficient margin':'MT5_INSUFFICIENT_MARGIN','Invalid broker volume':'MT5_INVALID_VOLUME','Invalid broker SL/TP':'MT5_INVALID_STOPS','Market closed':'MT5_MARKET_CLOSED','No current broker quote':'MT5_QUOTES_UNAVAILABLE','Broker trading disabled':'MT5_TRADING_DISABLED'};throw Error(codes[reason]??'SCANNER_BROKER_EXECUTION_NOT_CONFIRMED'); }
  return {scanId: input.scanId, requestId: input.requestId, brokerConfirmed: true as const, requestedPositions: input.positions, outcomes};
}
