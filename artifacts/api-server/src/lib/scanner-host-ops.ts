import {recordTradingActivity} from './trading-activity';
import {legacyScannerOwnershipProof} from './scanner-ownership';
import {scannerAccountRead} from './observer-vps';
import {decryptMT5Password} from './mt5-crypto';
import {waitForScannerQuote} from './scanner-quote-readiness';
/** Private root controller operations for original-owner direct scanner intents. */
import {createHash} from 'node:crypto';
import {pool,db,appAccessTable,clientSettingsTable,mentorCopyPoliciesTable,scannerEntitlementsTable,scannerReportsTable} from '@workspace/db';
import {and,eq} from 'drizzle-orm';
import {licensedMentorBot} from './trade-comment';
import {automaticClientPolicy} from './copy-policy';
import {evaluateScannerAccess} from './scanner-access';
import {chartReportSchema} from '../../../../lib/api-zod/src/scanner';
import {scannerMt5Read} from './scanner-mt5';
import {planScannerOrder} from './scanner-order-policy';
import {executeScannerPlan} from './scanner-execution';

async function requestOwner(id:string){
 const row=(await pool.query("SELECT r.*,r.owner_credential_hash AS credential_hash FROM scanner_execution_requests r WHERE r.id=$1 AND r.expires_at>now() AND r.state IN ('queued','preparing','executing') AND NOT EXISTS(SELECT 1 FROM ea_bot_commands c WHERE c.owner_id=r.owner_id AND c.action='stop' AND c.created_at>=r.created_at)",[id])).rows[0];
 if(!row)throw Error('OWNER_SESSION_UNAVAILABLE');
 const [client]=await db.select().from(appAccessTable).where(eq(appAccessTable.id,row.owner_id)).limit(1);
 if(!client||createHash('sha256').update(client.password).digest('hex')!==row.credential_hash)throw Error('OWNER_SESSION_UNAVAILABLE');
 const mentor=await licensedMentorBot(client.id);
 const [entitlement]=await db.select().from(scannerEntitlementsTable).where(eq(scannerEntitlementsTable.clientId,client.id)).limit(1);
 if(!evaluateScannerAccess(client,entitlement??null).allowed)throw Error('SCANNER_ACCESS_DENIED');
 const [settings]=await db.select().from(clientSettingsTable).where(eq(clientSettingsTable.clientId,client.id)).limit(1);
 if(!settings?.mt5Connected||settings.mt5Login!==row.login||settings.mt5Server!==row.server)throw Error('ACCOUNT_NOT_CONNECTED');
 const owned=(await pool.query("SELECT login,server FROM mt5_account_inventory WHERE owner_kind='client' AND owner_id=$1 AND login=$2 AND server=$3 AND state='linked'",[client.id,row.login,row.server])).rows;
 if(owned.length!==1){
  const conflict=(await pool.query("SELECT 1 FROM mt5_account_inventory WHERE ltrim(login,'0')=ltrim($1,'0') AND server=$2 LIMIT 1",[row.login,row.server])).rows;
  if(conflict.length)throw Error('ACCOUNT_OWNERSHIP_REQUIRED');
  const proof=await scannerAccountRead({login:settings.mt5Login!,server:settings.mt5Server!,password:decryptMT5Password(settings.encryptedMt5Password!)},'account-status',{}) as any;
  if(!legacyScannerOwnershipProof(proof,client.id,row.login,row.server))throw Error('ACCOUNT_OWNERSHIP_REQUIRED');
  owned.push({login:row.login,server:row.server});
 }
 const [explicit]=await db.select().from(mentorCopyPoliciesTable).where(and(eq(mentorCopyPoliciesTable.clientId,client.id),eq(mentorCopyPoliciesTable.mentorId,mentor.mentorId))).limit(1);
 const policy=explicit??automaticClientPolicy(settings);
 if(!policy)throw Error('MENTOR_ALLOCATION_REQUIRED');
 return {row,settings,owner:{owner_id:client.id,mentor_id:mentor.mentorId,owned,sources:[],settings:{maxLotSize:settings.maxLotSize,maxOpenTrades:settings.maxOpenTrades,maxDailyDrawdown:settings.maxDailyDrawdown,symbolFilters:settings.symbolFilters},policy:{enabled:policy.enabled,max_lot_size:policy.maxLotSize,max_exposure_lots:policy.maxExposureLots,max_open_trades:policy.maxOpenTrades,max_daily_drawdown:policy.maxDailyDrawdown}}};
}

export async function runScannerHostCommand(input:any){
 if(process.env.EA_BOT_AUTHORIZATION_MODE!=='authenticated'||process.env.EA_SCANNER_EXECUTION_QUEUE!=='1')throw Error('PRODUCTION_AUTHORIZATION_REQUIRED');
 if(input.action==='scanner-poll'){
  await pool.query("UPDATE scanner_execution_requests SET state=CASE WHEN state='executing' THEN 'uncertain' ELSE 'expired' END,error_code=CASE WHEN state='executing' THEN 'SCANNER_EXECUTION_UNCERTAIN' ELSE 'SCANNER_SETUP_EXPIRED' END,updated_at=clock_timestamp() WHERE (state IN ('queued','preparing') AND expires_at<=now()) OR (state='executing' AND updated_at<now()-interval '2 minutes')");
  return (await pool.query("SELECT id,owner_id FROM scanner_execution_requests WHERE state IN ('queued','preparing') AND expires_at>now() ORDER BY created_at LIMIT 64")).rows;
 }
 if(input.action==='scanner-cleanup'){
  const row=(await pool.query('SELECT desired FROM ea_bot_runtime WHERE owner_id=$1',[input.ownerId])).rows[0];
  return {stopOwnedWorker:row?.desired!==true};
 }
 if(input.action==='scanner-block'){
  const allowed=['OWNER_SESSION_UNAVAILABLE','SCANNER_EXECUTION_UNCERTAIN','ACCOUNT_NOT_CONNECTED','SCANNER_ACCESS_DENIED','SCANNER_SETUP_EXPIRED','SCANNER_WORKER_UNAVAILABLE','ACCOUNT_OWNERSHIP_REQUIRED','SCANNER_WORKER_POLICY_REQUIRED','SCANNER_ORDER_BLOCKED','MT5_QUOTES_UNAVAILABLE'];
  const code=allowed.includes(input.code)?input.code:'SCANNER_WORKER_UNAVAILABLE';
  await pool.query("UPDATE scanner_execution_requests SET state=CASE WHEN state='executing' THEN 'uncertain' ELSE 'blocked' END,error_code=$2,updated_at=clock_timestamp() WHERE id=$1 AND state IN ('queued','preparing','executing')",[input.id,code]);return {held:true};
 }
 const {row,owner}=await requestOwner(input.id);
 if(input.action==='scanner-authorize'){
  const changed=await pool.query("UPDATE scanner_execution_requests SET state='preparing',updated_at=clock_timestamp() WHERE id=$1 AND state IN ('queued','preparing') RETURNING id",[row.id]);
  if(changed.rows.length!==1)throw Error('SCANNER_REQUEST_SUPERSEDED');
  const [report]=await db.select().from(scannerReportsTable).where(and(eq(scannerReportsTable.id,row.scan_id),eq(scannerReportsTable.clientId,row.owner_id))).limit(1);
  return {owner,login:row.login,server:row.server,symbol:(report?.report as any)?.symbol,expiresAt:new Date(row.expires_at).getTime()/1000};
 }
 if(input.action!=='scanner-execute')throw Error('INVALID_HOST_COMMAND');
 const claimed=await pool.query("UPDATE scanner_execution_requests SET state='executing',updated_at=clock_timestamp() WHERE id=$1 AND state='preparing' RETURNING id",[row.id]);
 if(claimed.rows.length!==1)throw Error('SCANNER_REQUEST_SUPERSEDED');
 try{
  const [saved]=await db.select().from(scannerReportsTable).where(and(eq(scannerReportsTable.id,row.scan_id),eq(scannerReportsTable.clientId,row.owner_id))).limit(1);
  const parsed=chartReportSchema.safeParse(saved?.report);
  if(!saved||saved.kind!=='chart'||!parsed.success||parsed.data.signal==='NO TRADE'||!parsed.data.symbol)throw Error('SCANNER_SETUP_EXPIRED');
  const report=parsed.data;
  const data=await waitForScannerQuote(()=>scannerMt5Read(row.owner_id,'quote',{symbol:report.symbol}),()=>requestOwner(row.id),Math.min(Date.now()+5000,new Date(row.expires_at).getTime())) as any;
  const setup={...report,signal:report.signal as 'BUY'|'SELL',symbol:data?.requestedSymbol===report.symbol?data?.quote?.symbol:report.symbol,generatedAtMs:new Date(saved.createdAt).getTime(),chartClarity:'chartClarity' in report?report.chartClarity:undefined,confidence:'confidence' in report?report.confidence:null};
  const plan=planScannerOrder(setup,data?.quote,Number(row.lot_size),row.positions);
  if(!plan.eligible)throw Object.assign(Error('SCANNER_ORDER_BLOCKED'),{publicReason:plan.reasons.join(' ').slice(0,300)});
  // Recheck the real original owner/session immediately before financial dispatch.
  await requestOwner(row.id);
  const receipt=await executeScannerPlan(row.owner_id,{scanId:row.scan_id,requestId:row.id,lotSize:Number(row.lot_size),positions:row.positions,symbol:setup.symbol!,direction:setup.signal},plan,{beforeEach:async()=>{await requestOwner(row.id);}});
  await pool.query("UPDATE scanner_execution_requests SET state='complete',receipt=$2::jsonb,updated_at=clock_timestamp() WHERE id=$1 AND state='executing'",[row.id,JSON.stringify(receipt)]);
  for(const outcome of receipt.outcomes)if(outcome.status==='accepted')await recordTradingActivity(row.owner_id,'scanner','success',`Broker accepted scanner market position ${outcome.position} · ticket #${outcome.ticket}; market fill ${outcome.executionPrice}; suggested entry ${outcome.suggestedEntry}; actual reward/risk ${outcome.riskRewardRatio?.toFixed(2)}`,{scanId:row.scan_id,ticket:outcome.ticket,symbol:setup.symbol,direction:setup.signal,suggestedEntry:outcome.suggestedEntry,executionPrice:outcome.executionPrice,riskRewardRatio:outcome.riskRewardRatio,comment:outcome.comment});
  return {complete:true};
 }catch(error){
  const code=error instanceof Error&&/^[A-Z_]+$/.test(error.message)?error.message:'SCANNER_EXECUTION_UNCERTAIN';
  const uncertain=code==='SCANNER_EXECUTION_UNCERTAIN'||(error as any)?.uncertain===true;
  await pool.query("UPDATE scanner_execution_requests SET state=$2,error_code=$3,receipt=$4::jsonb,updated_at=clock_timestamp() WHERE id=$1 AND state='executing'",[row.id,uncertain?'uncertain':'blocked',code,JSON.stringify({outcomes:(error as any)?.confirmedOutcomes??[],reason:(error as any)?.publicReason??null})]);
  return {complete:false,held:uncertain};
 }
}
