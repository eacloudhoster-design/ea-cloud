import { scannerExecutionReceiptSchema } from "../../../../lib/api-zod/src/scanner-execution";
import { scannerRequest } from "./scanner";
import type { ScannerTradeSettings } from "./scanner-trade-settings";

// UI idempotency guard only. A future sender still needs durable server-side
// request-ID/account/quantity binding and reconciliation before it may send.
export function createScannerSubmission(send = scannerRequest, makeId = () => crypto.randomUUID()) {
  let pending = false;
  let unresolved = false;
  let terminalMessage: string | null = null;
  let id: string | null = null, binding = "";
  return {
    async submit(scanId: string, token: string | null | undefined, settings: ScannerTradeSettings, signal: AbortSignal): Promise<string | null> {
      if (pending) return null;
      if (!token) return "Sign in to execute this trade.";
      if (unresolved) return terminalMessage ?? "Execution status could not be confirmed. Check your account before retrying.";
      if (!Number.isInteger(settings.lotUnits) || settings.lotUnits < 1 || !Number.isSafeInteger(settings.lotUnits) || !Number.isInteger(settings.positions) || settings.positions < 1 || !Number.isSafeInteger(settings.positions))
        return "Choose a valid lot size and number of trades.";
      const key = `${scanId}:${settings.lotUnits}:${settings.positions}`;
      if (key !== binding) { id = makeId(); binding = key; }
      pending = true;
      try {
        let raw: unknown = await send("execute", token, signal, { method: "POST", headers: { "Content-Type": "application/json", "x-ea-scanner-market":"1" }, body: JSON.stringify({ scanId, requestId: id, confirmed: true, lotSize: settings.lotUnits / 100, positions: settings.positions }) });
        const deadline=Date.now()+180_000;
        while(raw&&typeof raw==='object'&&['queued','preparing','executing'].includes((raw as any).status)){
          const queued=raw as {scanId:string;requestId:string;requestedPositions:number};
          if(queued.scanId!==scanId||queued.requestedPositions!==settings.positions||!/^[-a-f0-9]{36}$/i.test(queued.requestId))throw Error('Invalid execution preparation response');
          id=queued.requestId;
          if(signal.aborted||Date.now()>=deadline){unresolved=true;return 'Execution is still being reconciled. Check MT5 before retrying.';}
          await new Promise<void>((resolve,reject)=>{const abort=()=>{clearTimeout(timer);reject(new DOMException('Aborted','AbortError'));};const timer=setTimeout(()=>{signal.removeEventListener('abort',abort);resolve();},1500);signal.addEventListener('abort',abort,{once:true});});
          raw=await send('execution-status',token,signal,{method:'POST',headers:{'Content-Type':'application/json','x-ea-scanner-market':'1'},body:JSON.stringify({requestId:id})});
        }
        const receipt = scannerExecutionReceiptSchema.safeParse(raw);
        if (!receipt.success || receipt.data.scanId !== scanId || receipt.data.requestId !== id || receipt.data.requestedPositions !== settings.positions) {
          unresolved = true;
          return "Execution status could not be confirmed. Check your account before retrying.";
        }
        const accepted = receipt.data.outcomes.filter(outcome => outcome.status === "accepted").length;
        const rejected = receipt.data.outcomes.length - accepted;
        // A verified receipt is terminal for this explicit confirmation. Opening
        // the panel again must not resubmit an already accepted batch.
        unresolved = true;
        terminalMessage = `${accepted} ${accepted === 1 ? "trade" : "trades"} accepted; ${rejected} rejected.`;
        const prices=receipt.data.outcomes.filter(o=>o.status==='accepted').map(o=>o.status==='accepted'&&o.executionPrice?`Ticket ${o.ticket}: market fill ${o.executionPrice}; suggested entry ${o.suggestedEntry??'unavailable'}; actual reward/risk ${o.riskRewardRatio?.toFixed(2)??'unavailable'}.`:'').filter(Boolean).join(' ');
        terminalMessage += prices?' '+prices:'';
        return terminalMessage;
      } catch (error) {
        const code = (error as { code?: string }).code;
        if (!code || code === "SCANNER_UNAVAILABLE" || code === "SCANNER_EXECUTION_UNCERTAIN") unresolved = true;
        return unresolved ? "Execution status could not be confirmed. Check your account before retrying." : (error as Error).message;
      } finally { pending = false; }
    },
  };
}
