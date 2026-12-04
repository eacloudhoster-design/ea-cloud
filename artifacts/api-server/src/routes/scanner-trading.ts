import {queueScannerExecution,scannerExecutionStatus} from '../lib/scanner-execution-queue';
import {executeScannerPlan} from '../lib/scanner-execution';
import {scannerExecutionReceiptSchema} from "../../../../lib/api-zod/src/scanner-execution";
import {recordTradingActivity} from "../lib/trading-activity";
import { Router, type Request } from "express";
import rateLimit from "express-rate-limit";
import { z } from "zod";
import { and,eq } from "drizzle-orm";
import { db,scannerReportsTable,clientSettingsTable } from "@workspace/db";
import { chartReportSchema } from "../../../../lib/api-zod/src/scanner";
import { scannerQuoteSchema, type ScannerTradePlan } from "../../../../lib/api-zod/src/scanner-trading";
import { scannerMt5Read } from "../lib/scanner-mt5";
import { planScannerOrder } from "../lib/scanner-order-policy";
interface ClientRequest extends Request {scannerClientId?:number}
const router=Router();
const input=z.object({scanId:z.string().uuid(),lotSize:z.number().positive(),positions:z.number().int().min(1)}).strict();
router.post('/preflight',rateLimit({windowMs:60_000,limit:12,keyGenerator:req=>String((req as ClientRequest).scannerClientId)}),async(req:ClientRequest,res)=>{
 const parsed=input.safeParse(req.body);if(!parsed.success){res.status(400).json({error:'Valid scan ID, lot size and positions required.'});return;}
 const {scanId,lotSize,positions}=parsed.data;
 try{
  const [row]=await db.select().from(scannerReportsTable).where(and(eq(scannerReportsTable.id,scanId),eq(scannerReportsTable.clientId,req.scannerClientId!))).limit(1);
  if(!row||row.kind!=='chart'){res.status(404).json({error:'Chart report not found.'});return;}
  const report=chartReportSchema.safeParse(row.report);
  if(!report.success||report.data.signal==='NO TRADE'){res.status(409).json({error:'This archived report cannot be used for a directional order.'});return;}
  const p=report.data,setup={...p,generatedAtMs:new Date(row.createdAt).getTime(),signal:p.signal as "BUY"|"SELL",chartClarity:'chartClarity' in p?p.chartClarity:undefined,confidence:'confidence' in p?p.confidence:null,limitOrderAppropriate:'limitOrderAppropriate' in p?p.limitOrderAppropriate:false,limitOrderReason:'limitOrderReason' in p?p.limitOrderReason:null};
  let plan:ScannerTradePlan=planScannerOrder(setup,null,lotSize,positions),brokerChecked=false;
  try{
   if(!p.symbol||p.entry===null||p.stopLoss===null||p.takeProfit===null)throw new Error('No price basis');
   const first=await scannerMt5Read(req.scannerClientId!,'quote',{symbol:p.symbol}) as {quote?:unknown};
   plan=planScannerOrder(setup,first?.quote,lotSize,positions);
   if(plan.type&&plan.entry&&plan.stopLoss&&plan.takeProfit){
    const checked=await scannerMt5Read(req.scannerClientId!,'check-order',{symbol:p.symbol,direction:p.signal,orderType:plan.type,entry:plan.entry,stopLoss:plan.stopLoss,takeProfit:plan.takeProfit,volume:lotSize}) as {quote?:unknown;brokerChecked?:boolean};
    const refreshed=planScannerOrder(setup,checked?.quote,lotSize,positions);
    // A changed order/entry needs another broker check, never reuse the old result.
    brokerChecked=checked?.brokerChecked===true&&scannerQuoteSchema.safeParse(checked?.quote).success&&refreshed.type===plan.type&&refreshed.entry===plan.entry;
    plan=refreshed;
   }
  }catch{/* Safe unavailable state; never expose bridge credentials or upstream bodies. */}
  if(!brokerChecked){plan.eligible=false;plan.reasons.push('Broker-side order validation has not passed.');}
  res.json({plan,brokerChecked,submissionEnabled:brokerChecked && plan.eligible && process.env.EA_MT5_MANAGEMENT_ONLY !== '1' && process.env.EA_RELEASE_MODE !== 'nontrading'});
 }catch{res.status(503).json({error:'Scanner order preflight is unavailable. No order was submitted.'});}
});
// Confirmation is interactive but never implies that a scanner sender exists.
const submission = input.extend({requestId:z.string().uuid(),confirmed:z.literal(true)}).strict();
router.post('/execute',rateLimit({windowMs:60_000,limit:12,keyGenerator:req=>String((req as ClientRequest).scannerClientId),message:{error:'Please wait before confirming another trade.',code:'SCANNER_ORDER_RATE_LIMITED'}}),async(req:ClientRequest,res)=>{
 const parsed=submission.safeParse(req.body);
 if(!parsed.success){res.status(400).json({error:'Confirm a valid trade size and number of trades. No order was submitted.',code:'SCANNER_ORDER_INVALID'});return;}
 try{
  const {scanId,lotSize,positions}=parsed.data;
  const [row]=await db.select().from(scannerReportsTable).where(and(eq(scannerReportsTable.id,scanId),eq(scannerReportsTable.clientId,req.scannerClientId!))).limit(1);
  if(!row||row.kind!=='chart'){res.status(404).json({error:'Trading signal not found.',code:'SCANNER_ORDER_NOT_FOUND'});return;}
  const report=chartReportSchema.safeParse(row.report);
  if(!report.success||report.data.signal==='NO TRADE'||!report.data.symbol||report.data.entry===null||report.data.stopLoss===null||report.data.takeProfit===null){res.status(409).json({error:'Analyse a readable chart before executing a trade.',code:'SCANNER_SETUP_INVALID'});return;}
  await recordTradingActivity(req.scannerClientId!,'scanner','info','Trade execution requested',{scanId,positions,lotSize,symbol:report.data.symbol,direction:report.data.signal,entry:report.data.entry,stopLoss:report.data.stopLoss,takeProfit:report.data.takeProfit});
  let activityError:string|undefined,receipt:unknown;const originalJson=res.json.bind(res);res.json=(body:any)=>{if(typeof body?.error==='string')activityError=body.error.slice(0,200);receipt=body;return originalJson(body);};
  res.once('finish',()=>{
   void recordTradingActivity(req.scannerClientId!,'scanner',res.statusCode>=400?'error':'info',res.statusCode>=400?`Scanner execution request rejected${activityError?`: ${activityError}`:''}`:'Scanner request completed; broker receipt required',{scanId,positions,httpStatus:res.statusCode});
   const checked=scannerExecutionReceiptSchema.safeParse(receipt);
   if(res.statusCode<400&&checked.success&&checked.data.scanId===scanId&&checked.data.requestId===parsed.data.requestId&&checked.data.requestedPositions===positions){
    for(const outcome of checked.data.outcomes)void recordTradingActivity(req.scannerClientId!,'scanner',outcome.status==='accepted'?'success':'error',outcome.status==='accepted'?`Broker accepted scanner position ${outcome.position} · ticket #${outcome.ticket}`:`Scanner position ${outcome.position} rejected${outcome.reason?`: ${outcome.reason}`:''}`,{scanId,position:outcome.position,ticket:outcome.status==='accepted'?outcome.ticket:null});
   }
  });
  const p=report.data,createdAt=new Date(row.createdAt).getTime(),ordered=p.signal==='BUY'?p.stopLoss!<p.entry!&&p.entry!<p.takeProfit!:p.takeProfit!<p.entry!&&p.entry!<p.stopLoss!,ratio=Math.abs(p.takeProfit!-p.entry!)/Math.abs(p.entry!-p.stopLoss!);
  if(!ordered||!Number.isFinite(ratio)||ratio<2||!Number.isFinite(createdAt)||createdAt>Date.now()+1000||Date.now()-createdAt>15*60_000){res.status(409).json({error:'Scan a current chart with a valid trading setup.',code:'SCANNER_SETUP_INVALID'});return;}
  const [account]=await db.select().from(clientSettingsTable).where(eq(clientSettingsTable.clientId,req.scannerClientId!)).limit(1);
  if(!account?.mt5Connected||!account.mt5Login||!account.mt5Server||!account.encryptedMt5Password){res.status(503).json({error:'Connect your MT5 account to execute this trade.',code:'MT5_ACCOUNT_REQUIRED'});return;}
  if(process.env.EA_SCANNER_EXECUTION_QUEUE==='1'){const queued=await queueScannerExecution(req,parsed.data,{mt5Login:account.mt5Login,mt5Server:account.mt5Server});res.status(queued.httpStatus).json(queued.body);return;}
  const setup={...p,generatedAtMs:new Date(row.createdAt).getTime(),signal:p.signal as 'BUY'|'SELL',chartClarity:'chartClarity' in p?p.chartClarity:undefined,confidence:'confidence' in p?p.confidence:null};
  try{
   const quote=await scannerMt5Read(req.scannerClientId!,'quote',{symbol:p.symbol}) as {quote?:unknown};
   const parsedQuote=scannerQuoteSchema.safeParse(quote?.quote);
   if(parsedQuote.success&&!parsedQuote.data.connected){res.status(503).json({error:'Connect your MT5 account to execute this trade.',code:'MT5_ACCOUNT_REQUIRED'});return;}
   const plan=planScannerOrder(setup,quote?.quote,lotSize,positions);
   if(!plan.eligible){res.status(409).json({error:'This setup cannot be submitted at the current price.',code:'SCANNER_ORDER_BLOCKED'});return;}
   const receipt = await executeScannerPlan(req.scannerClientId!, {...parsed.data, symbol:p.symbol!, direction:p.signal as 'BUY'|'SELL'}, plan);
   res.json(receipt); return;
  }catch(error){const code=error instanceof Error && /^[A-Z_]+$/.test(error.message) ? error.message : 'MT5_EXECUTION_UNAVAILABLE';res.status(503).json({error:({MENTOR_BOT_NAME_REQUIRED:'Your licensed mentor must configure a bot name before execution.',MENTOR_BOT_NAME_INVALID:'Your licensed mentor bot name is invalid.',MT5_INSUFFICIENT_MARGIN:'The broker rejected the trade: insufficient margin.',MT5_INVALID_VOLUME:'The broker rejected the requested lot size.',MT5_INVALID_STOPS:'The broker rejected the Stop Loss or Take Profit.',MT5_MARKET_CLOSED:'The broker trading session is closed.',MT5_QUOTES_UNAVAILABLE:'Fresh broker quotes are unavailable.',MT5_TRADING_DISABLED:'Trading is disabled for this account or symbol.'} as Record<string,string>)[code] ?? 'Trade could not be broker-confirmed. Check account permissions and execution status before retrying.',code});return;}
  res.status(503).json({error:'Trade execution is not available yet.',code:'MT5_EXECUTION_UNAVAILABLE'});
 }catch(error){const code=error instanceof Error&&['MENTOR_BOT_NAME_REQUIRED','MENTOR_BOT_NAME_INVALID','SCANNER_CONFIRMATION_CONFLICT','OWNER_SESSION_UNAVAILABLE','MT5_EXECUTION_DISABLED'].includes(error.message)?error.message:'MT5_EXECUTION_UNAVAILABLE';res.status(code==='MT5_EXECUTION_UNAVAILABLE'?503:409).json({error:code==='MENTOR_BOT_NAME_REQUIRED'?'Your licensed mentor must configure a bot name before execution.':code==='MENTOR_BOT_NAME_INVALID'?'Your licensed mentor bot name is invalid.':'Trade execution is unavailable. No new order was confirmed.',code});}
});
router.post('/execution-status',async(req:ClientRequest,res)=>{
 const parsed=z.object({requestId:z.string().uuid()}).strict().safeParse(req.body);
 if(!parsed.success){res.status(400).json({error:'Valid execution request ID required.',code:'SCANNER_ORDER_INVALID'});return;}
 try{const result=await scannerExecutionStatus(req.scannerClientId!,parsed.data.requestId);res.status(result.httpStatus).json(result.body);}
 catch{res.status(503).json({error:'Execution status unavailable. Check MT5 before retrying.',code:'SCANNER_EXECUTION_UNCERTAIN'});}
});
export default router;
