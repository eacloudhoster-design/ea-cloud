import {licensedMentorBot} from './trade-comment';
import {createHash} from 'node:crypto';
import {pool} from '@workspace/db';
import {readSessionCookie} from './browser-session';

const publicErrors:Record<string,string>={ACCOUNT_OWNERSHIP_REQUIRED:'The connected MT5 account ownership could not be verified.',SCANNER_WORKER_POLICY_REQUIRED:'This account worker is not authorized for scanner execution.',SCANNER_WORKER_UNAVAILABLE:'The account execution worker is unavailable; no broker confirmation was received.',SCANNER_ORDER_BLOCKED:'The original Stop Loss or Take Profit is invalid at the current market price, or another broker/risk check failed.',MENTOR_BOT_NAME_REQUIRED:'Your licensed mentor must configure a bot name before execution.',MENTOR_BOT_NAME_INVALID:'Your licensed mentor bot name is invalid.',MT5_INSUFFICIENT_MARGIN:'The broker rejected the trade: insufficient margin.',MT5_INVALID_VOLUME:'The requested volume does not meet broker requirements.',MT5_INVALID_STOPS:'The broker rejected the Stop Loss or Take Profit.',MT5_MARKET_CLOSED:'The broker trading session is closed.',MT5_QUOTES_UNAVAILABLE:'Fresh broker quotes are unavailable.',STOP_REQUESTED:'Execution was cancelled by Stop Bot.',SCANNER_SETUP_EXPIRED:'This chart signal has expired. Scan a current chart.'};
export function scannerQueueResponse(row:any,marketReceipt=false){
 if(row.state==='complete'&&row.receipt)return {httpStatus:200,body:marketReceipt?row.receipt:{...row.receipt,outcomes:row.receipt.outcomes.map((o:any)=>o.status==='accepted'?{position:o.position,status:o.status,ticket:o.ticket}:o)}};
 if(['blocked','uncertain','expired'].includes(row.state))return {httpStatus:409,body:{error:(['SCANNER_ORDER_BLOCKED','SCANNER_BROKER_REJECTED'].includes(row.error_code)&&typeof row.receipt?.reason==='string'?row.receipt.reason:null)??publicErrors[row.error_code]??'This trade could not be broker-confirmed. Check your account before creating a new scan.',code:row.error_code??'SCANNER_EXECUTION_HELD'}};
 return {httpStatus:202,body:{scanId:row.scan_id,requestId:row.id,requestedPositions:row.positions,status:row.state}};
}
export async function queueScannerExecution(req:any,input:{scanId:string;requestId:string;lotSize:number;positions:number},account:{mt5Login:string;mt5Server:string}){
 if(process.env.EA_MT5_MANAGEMENT_ONLY==='1'||process.env.EA_RELEASE_MODE==='nontrading')throw Error('MT5_EXECUTION_DISABLED');
 await licensedMentorBot(req.scannerClientId);
 const cookie=readSessionCookie(req,'client');if(!cookie)throw Error('OWNER_SESSION_UNAVAILABLE');
 const hash=createHash('sha256').update(cookie).digest('hex');
 await pool.query("INSERT INTO scanner_execution_requests(id,owner_id,scan_id,session_hash,owner_credential_hash,login,server,lot_size,positions,state) SELECT $1,$2,$3,$4,s.credential_hash,$5,$6,$7,$8,'queued' FROM browser_sessions s WHERE s.token_hash=$4 AND s.account_id=$2 AND s.kind='client' AND s.expires_at>now() AND s.absolute_expires_at>now() ON CONFLICT(owner_id,scan_id) DO NOTHING",[input.requestId,req.scannerClientId,input.scanId,hash,account.mt5Login,account.mt5Server,input.lotSize,input.positions]);
 const row=(await pool.query('SELECT * FROM scanner_execution_requests WHERE owner_id=$1 AND scan_id=$2',[req.scannerClientId,input.scanId])).rows[0];
 if(!row)throw Error('OWNER_SESSION_UNAVAILABLE');
 if(Number(row.lot_size)!==input.lotSize||row.positions!==input.positions||row.login!==account.mt5Login||row.server!==account.mt5Server)throw Error('SCANNER_CONFIRMATION_CONFLICT');
 return scannerQueueResponse(row,req.headers?.['x-ea-scanner-market']==='1');
}
export async function scannerExecutionStatus(owner:number,requestId:string,marketReceipt=false){
 const row=(await pool.query('SELECT * FROM scanner_execution_requests WHERE owner_id=$1 AND id=$2',[owner,requestId])).rows[0];
 if(!row)return {httpStatus:404,body:{error:'Execution request not found.',code:'SCANNER_EXECUTION_NOT_FOUND'}};
 return scannerQueueResponse(row,marketReceipt);
}
