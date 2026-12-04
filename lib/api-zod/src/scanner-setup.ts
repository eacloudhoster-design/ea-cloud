/** Static chart validation shared by confirmation and API. Never adjusts levels. */
export function scannerSetupFailure(setup:{signal:string;entry:number|null;stopLoss:number|null;takeProfit:number|null},createdAt:number,now=Date.now()):{code:string;error:string}|null {
 if(!Number.isFinite(createdAt)||createdAt>now+1000||now-createdAt>15*60_000)return {code:'SCANNER_SETUP_EXPIRED',error:'This chart signal has expired. Scan a current chart.'};
 const {entry,stopLoss:sl,takeProfit:tp}=setup;
 if(!['BUY','SELL'].includes(setup.signal)||![entry,sl,tp].every(v=>typeof v==='number'&&Number.isFinite(v)&&v>0)||!(setup.signal==='BUY'?sl!<entry!&&entry!<tp!:tp!<entry!&&entry!<sl!))return {code:'SCANNER_SETUP_INVALID',error:'The signal requires correctly ordered entry, Stop Loss and Take Profit levels.'};
 const ratio=Math.abs(tp!-entry!)/Math.abs(entry!-sl!);
 if(!Number.isFinite(ratio)||ratio<2-1e-10)return {code:'SCANNER_RISK_REWARD_INSUFFICIENT',error:`This signal offers 1:${ratio.toFixed(2)} reward-to-risk; execution requires at least 1:2. Scan a new valid setup. Levels were not changed.`};
 return null;
}
