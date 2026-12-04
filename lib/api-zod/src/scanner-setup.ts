/** Static chart validation shared by confirmation and API. Never adjusts levels. */
export function scannerSetupFailure(setup:{signal:string;entry:number|null;stopLoss:number|null;takeProfit:number|null},createdAt:number,now=Date.now()):{code:string;error:string}|null {
 if(!Number.isFinite(createdAt)||createdAt>now+1000||now-createdAt>15*60_000)return {code:'SCANNER_SETUP_EXPIRED',error:'This chart signal has expired. Scan a current chart.'};
 const {entry,stopLoss:sl,takeProfit:tp}=setup;
 if(!['BUY','SELL'].includes(setup.signal)||![entry,sl,tp].every(v=>typeof v==='number'&&Number.isFinite(v)&&v>0)||!(setup.signal==='BUY'?sl!<tp!:tp!<sl!))return {code:'SCANNER_SETUP_INVALID',error:'The signal requires correctly ordered entry, Stop Loss and Take Profit levels.'};
 return null;
}
