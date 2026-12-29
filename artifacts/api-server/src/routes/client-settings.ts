import { queueReview } from "./manual-mt5";
import { isSupportedMt5Broker, supportedMt5BrokerIds } from "../../../../lib/mt5-ui/supported-brokers.mjs";
import {botSessionQueueEnabled,botSessionStatus,botSessionControls,queueBotSession,botSessionActivation,freshBotSession,confirmedBotSession} from "../lib/bot-session-queue";
import {botActivationBlock} from "../lib/bot-activation";
import {ensureConnectionRequest,markProvisioningBound,queueProvisioning,matchingProvisioning} from "../lib/mt5-provisioning";
import { randomUUID } from "node:crypto";
import {queueBotPush, queueSymbolPush} from "../lib/web-push";
import { Router } from "express";
import { db, clientSettingsTable, appAccessTable, symbolPairsTable, clientSymbolConfigsTable } from "@workspace/db";
import { eq, and, sql } from "drizzle-orm";
import { requireAppSession } from "../middlewares/app-session";
import { clientEngineStatus } from "../lib/engine-status";
import { bindClientAccount } from "../lib/bind-client-account";
import { readBoundAccount, accountBindingFailure } from "../lib/mt5-account-status";
import { encryptMT5Password } from "../lib/mt5-crypto";

const router = Router();


const requireClientAuth = requireAppSession;

// Get client's trading settings (create defaults if not exists)
router.get("/app/trading-controls", requireClientAuth, async (req: any, res) => {
  try {
    const queued=botSessionQueueEnabled();
    let controls=queued?await botSessionControls(req.clientId):null;
    let settings=controls?.settings;
    if(!queued)[settings]=await db.select().from(clientSettingsTable).where(eq(clientSettingsTable.clientId,req.clientId)).limit(1);
    if (!settings) {
      [settings] = await db.insert(clientSettingsTable)
        .values({ clientId: req.clientId, copyingEnabled:false }).onConflictDoNothing().returning();
      if(!settings)[settings]=await db.select().from(clientSettingsTable).where(eq(clientSettingsTable.clientId,req.clientId)).limit(1);
      if(queued){controls=await botSessionControls(req.clientId);settings=controls.settings;}
    }
    if(!settings)throw Error('Trading settings unavailable');
    // Never expose the encrypted password in API responses.
    const { encryptedMt5Password: _omit, ...safe } = settings;
    const session=controls?.session??null;
    // Root runtime is an account-scoped, continuously verified readiness proof.
    // Status polling must not launch a second SDK/ownership activation sequence.
    const activation=queued?botSessionActivation(session):await botActivationBlock(req.clientId,settings,settings.copyingEnabled===true);
    res.setHeader("Cache-Control","no-store");
    res.json({...safe,botStatusConfirmed:queued?confirmedBotSession(session,settings.copyingEnabled===true):activation===null,copyingRequested:session?.desired??settings.copyingEnabled,botRunning:settings.copyingEnabled===true&&activation===null&&(!botSessionQueueEnabled()||freshBotSession(session)),activation,...(session?{executionSession:session}:{})});
  } catch (err) {
    req.log.error({ err }, "GetTradingControls error");
    res.status(500).json({ error: "Internal server error" });
  }
});

// Update client's trading settings
router.patch("/app/trading-controls", requireClientAuth, async (req: any, res) => {
  try {
    const {
      lotMode, fixedLotSize, riskPercent, lotMultiplier,
      maxDailyDrawdown, maxOpenTrades, maxLotSize,
      symbolFilters, copyingEnabled,
    } = req.body as Record<string, unknown>;

    const ranges:any={fixedLotSize:[0.01,100],riskPercent:[0.01,25],lotMultiplier:[0.01,100],maxDailyDrawdown:[0.01,25],maxOpenTrades:[1,100],maxLotSize:[0.01,100]};
    for(const [key,[min,max]] of Object.entries(ranges) as any){const value=req.body[key];if(value!==undefined&&(typeof value!=="number"||!Number.isFinite(value)||value<min||value>max||(key==="maxOpenTrades"&&!Number.isInteger(value))||(key!=="maxOpenTrades"&&Math.abs(value*100-Math.round(value*100))>1e-8))){res.status(422).json({error:"Invalid trading risk limit"});return;}}
    const updates: Record<string, unknown> = {};
    if (lotMode !== undefined) {
      if(!["fixed","multiplier"].includes(String(lotMode))){res.status(422).json({error:"Choose fixed or multiplier sizing; verified risk-percent sizing is not available",code:"LOT_MODE_UNSUPPORTED"});return;}
      updates.lotMode=lotMode;
    }
    if (fixedLotSize !== undefined) updates.fixedLotSize = String(fixedLotSize);
    if (riskPercent !== undefined) updates.riskPercent = String(riskPercent);
    if (lotMultiplier !== undefined) updates.lotMultiplier = String(lotMultiplier);
    if (maxDailyDrawdown !== undefined) updates.maxDailyDrawdown = String(maxDailyDrawdown);
    if (maxOpenTrades !== undefined) updates.maxOpenTrades = Number(maxOpenTrades);
    if (maxLotSize !== undefined) updates.maxLotSize = String(maxLotSize);
    if (symbolFilters !== undefined) updates.symbolFilters = String(symbolFilters);
    if(botSessionQueueEnabled()&&typeof copyingEnabled==='boolean'){
      if(copyingEnabled&&process.env.EA_MT5_MANAGEMENT_ONLY==='1'){
        req.log.warn({event:'bot_activation_rejected',reason:'DEPLOYMENT_EXECUTION_DISABLED'},'Bot activation blocked by existing safety controls');
        res.status(409).json({code:'EXECUTION_NOT_APPROVED',reason:'DEPLOYMENT_EXECUTION_DISABLED',error:'Trading is disabled in this deployment.',action:'An approved execution deployment is required.'});return;
      }
      const began=Date.now();
      const session=await queueBotSession(req,copyingEnabled,updates,req.get('X-EA-Expected-Bot-Command'));
      const running=freshBotSession(session);
      req.log.info({event:'bot_control_intent',command:copyingEnabled?'start':'stop',commandId:session.commandId,state:session.state,ackMs:Date.now()-began},'Authenticated bot intent persisted');
      res.setHeader('Cache-Control','no-store');
      res.status(running?200:202).json({botStatusConfirmed:running,copyingEnabled:running,copyingRequested:session.desired,botRunning:running,activation:null,executionSession:session});return;
    }
    let approvedRevision:string|undefined;
    if (copyingEnabled !== undefined) {
      if(typeof copyingEnabled!=="boolean"){res.status(400).json({error:"copyingEnabled must be boolean"});return;}
      if(copyingEnabled){
        // Read proof inputs and their PostgreSQL row version together. Never hold
        // the settings lock during gateway I/O: Stop must remain available.
        const [snapshot]=await db.select({settings:clientSettingsTable,revision:sql<string>`xmin::text`}).from(clientSettingsTable).where(eq(clientSettingsTable.clientId,req.clientId)).limit(1);
        approvedRevision=snapshot?.revision;
        const activation=await botActivationBlock(req.clientId,snapshot?.settings,true);
        if(activation){
          req.log.warn({event:"bot_activation_rejected",reason:activation.reason},"Bot activation blocked by existing safety controls");
          res.status(409).json({code:"EXECUTION_NOT_APPROVED",...activation});return;
        }
      }
      updates.copyingEnabled = copyingEnabled;
    }

    const {settings,changed}=await db.transaction(async tx=>{
      const [locked]=await tx.select({settings:clientSettingsTable,revision:sql<string>`xmin::text`}).from(clientSettingsTable).where(eq(clientSettingsTable.clientId,req.clientId)).limit(1).for("update");
      // Any completed Stop/account/risk update invalidates an in-flight Start,
      // including a repeated Stop when copying was already false.
      if(copyingEnabled===true&&(!approvedRevision||locked?.revision!==approvedRevision))throw Error("BOT_CONTROL_CHANGED");
      const existing=locked?.settings;
      const [settings]=existing?await tx.update(clientSettingsTable).set(updates).where(eq(clientSettingsTable.clientId,req.clientId)).returning():await tx.insert(clientSettingsTable).values({clientId:req.clientId,copyingEnabled:false,...updates}).onConflictDoUpdate({target:clientSettingsTable.clientId,set:updates}).returning();
      return {settings,changed:typeof copyingEnabled==="boolean"&&existing?.copyingEnabled!==settings.copyingEnabled};
    });
    // Notifications are ancillary: a delivery failure cannot undo an already
    // committed Stop or turn its acknowledgement into an ambiguous500.
    if(changed&&process.env.EA_MT5_MANAGEMENT_ONLY!=="1"){
      void Promise.resolve().then(()=>queueBotPush(req.clientId,settings.copyingEnabled?'started':'stopped',req.log,settings.updatedAt?.toISOString()))
        .catch(()=>req.log.warn({event:"bot_notification_unavailable"},"Bot control saved; notification unavailable"));
    }
    if(typeof copyingEnabled==="boolean")req.log.info({event:"bot_control_acknowledged",command:copyingEnabled?"start":"stop",changed},"Bot control persisted");

    // Never expose the encrypted password in API responses.
    const { encryptedMt5Password: _omit, ...safe } = settings;
    const activation=typeof copyingEnabled==="boolean"?null:await botActivationBlock(req.clientId,settings,settings.copyingEnabled===true);
    res.setHeader("Cache-Control","no-store");
    res.json({...safe,copyingRequested:settings.copyingEnabled,botRunning:settings.copyingEnabled===true&&activation===null,activation});
  } catch (err) {
    if(err instanceof Error&&err.message==="BOT_CONTROL_CHANGED"){
      res.status(409).json({code:"BOT_CONTROL_CHANGED",reason:"BOT_STATE_CHANGED",error:"Bot settings changed while Start was being verified.",action:"Refresh bot status before starting again."});return;
    }
    req.log.error({event:"bot_control_unavailable"}, "UpdateTradingControls error");
    res.status(500).json({ error: "Internal server error" });
  }
});

// Get the available trading pairs for this client's mentor, merged with the
// client's own broker-symbol selections + custom lot sizes. Drives the
// "Broker Symbols" config screen in the client app.
router.get("/app/symbol-configs", requireClientAuth, async (req: any, res) => {
  try {
    const [client] = await db.select({ mentorId: appAccessTable.mentorId })
      .from(appAccessTable).where(eq(appAccessTable.id, req.clientId)).limit(1);

    if (!client?.mentorId) { res.json([]); return; }

    const [pairs, configs] = await Promise.all([
      db.select().from(symbolPairsTable)
        .where(and(eq(symbolPairsTable.mentorId, client.mentorId), eq(symbolPairsTable.isActive, true))),
      db.select().from(clientSymbolConfigsTable)
        .where(eq(clientSymbolConfigsTable.clientId, req.clientId)),
    ]);

    const byPair = new Map(configs.map((c) => [c.pairName, c]));
    const merged = pairs.map((p) => {
      const cfg = byPair.get(p.pairName);
      return {
        pairName: p.pairName,
        variations: p.variations.split(",").map((s) => s.trim()).filter(Boolean),
        selectedSymbol: cfg?.selectedSymbol ?? null,
        customLotSize: cfg?.customLotSize ?? null,
      };
    });
    res.json(merged);
  } catch (err) {
    req.log.error({ err }, "GetSymbolConfigs error");
    res.status(500).json({ error: "Internal server error" });
  }
});

// Upsert the client's broker-symbol selections + per-pair custom lot sizes.
router.patch("/app/symbol-configs", requireClientAuth, async (req: any, res) => {
  try {
    const body = req.body as { configs?: unknown };
    const configs = Array.isArray(body.configs) ? body.configs : [];
    const requestedSaveId = req.get("X-Symbol-Save-Id");
    const saveId = typeof requestedSaveId === "string" && /^[a-f0-9-]{36}$/i.test(requestedSaveId)
      ? requestedSaveId.toLowerCase() : randomUUID();
    const savedPairs = new Set<string>();

    // Resolve the client's mentor and that mentor's active pairs up front so we
    // can reject any config that targets a pair the client isn't allowed to set,
    // or a selectedSymbol outside the mentor-defined variations for that pair.
    const [client] = await db.select({ mentorId: appAccessTable.mentorId })
      .from(appAccessTable).where(eq(appAccessTable.id, req.clientId)).limit(1);
    if (!client?.mentorId) { res.json([]); return; }

    const activePairs = await db.select().from(symbolPairsTable)
      .where(and(eq(symbolPairsTable.mentorId, client.mentorId), eq(symbolPairsTable.isActive, true)));
    const allowedByPair = new Map(
      activePairs.map((p) => [
        p.pairName,
        new Set([p.pairName, ...p.variations.split(",").map((s) => s.trim()).filter(Boolean)]),
      ]),
    );

    for (const raw of configs) {
      const c = raw as { pairName?: unknown; selectedSymbol?: unknown; customLotSize?: unknown };
      const pairName = typeof c.pairName === "string" ? c.pairName.trim() : "";
      if (!pairName) continue;

      // Pair must be an active pair belonging to this client's mentor.
      const allowedSymbols = allowedByPair.get(pairName);
      if (!allowedSymbols) {
        res.status(400).json({ error: `Unknown or inactive pair: ${pairName}` });
        return;
      }

      const selectedSymbol =
        c.selectedSymbol === null || c.selectedSymbol === undefined || c.selectedSymbol === ""
          ? null
          : String(c.selectedSymbol).trim();
      // selectedSymbol, when set, must be the canonical name or a defined variation.
      if (selectedSymbol !== null && !allowedSymbols.has(selectedSymbol)) {
        res.status(400).json({ error: `Symbol "${selectedSymbol}" is not a valid variation of ${pairName}` });
        return;
      }

      let customLotSize: string | null = null;
      if (!(c.customLotSize === null || c.customLotSize === undefined || c.customLotSize === "")) {
        const lot = Number(c.customLotSize);
        if (!Number.isFinite(lot) || lot <= 0) {
          res.status(400).json({ error: `Invalid custom lot size for ${pairName}` });
          return;
        }
        customLotSize = lot.toFixed(2);
      }

      const [existing] = await db.select({ id: clientSymbolConfigsTable.id })
        .from(clientSymbolConfigsTable)
        .where(and(
          eq(clientSymbolConfigsTable.clientId, req.clientId),
          eq(clientSymbolConfigsTable.pairName, pairName),
        )).limit(1);

      if (existing) {
        await db.update(clientSymbolConfigsTable)
          .set({ selectedSymbol, customLotSize })
          .where(eq(clientSymbolConfigsTable.id, existing.id));
      } else {
        await db.insert(clientSymbolConfigsTable)
          .values({ clientId: req.clientId, pairName, selectedSymbol, customLotSize });
      }
      savedPairs.add(pairName);
    }

    // Return the freshly merged view so the client can re-render immediately.

    const [pairs, saved] = await Promise.all([
      db.select().from(symbolPairsTable)
        .where(and(eq(symbolPairsTable.mentorId, client.mentorId), eq(symbolPairsTable.isActive, true))),
      db.select().from(clientSymbolConfigsTable)
        .where(eq(clientSymbolConfigsTable.clientId, req.clientId)),
    ]);
    const byPair = new Map(saved.map((c) => [c.pairName, c]));
    const merged = pairs.map((p) => {
      const cfg = byPair.get(p.pairName);
      return {
        pairName: p.pairName,
        variations: p.variations.split(",").map((s) => s.trim()).filter(Boolean),
        selectedSymbol: cfg?.selectedSymbol ?? null,
        customLotSize: cfg?.customLotSize ?? null,
      };
    });
    // Reuse the persisted values, never request labels or unsaved edits. Clears
    // are deliberately silent. Queue storage failures cannot roll back the save.
    await queueSymbolPush(req.clientId, merged.filter(c => savedPairs.has(c.pairName) && c.selectedSymbol !== null)
      .map(c => ({ pairName: c.pairName, selectedSymbol: c.selectedSymbol! })), saveId, req.log);
    res.set("X-Symbol-Save-Id", saveId).json(merged);
  } catch (err) {
    req.log.error({ err }, "UpdateSymbolConfigs error");
    res.status(500).json({ error: "Internal server error" });
  }
});

// Connect MT5 account — proxies credentials to the external MT5 backend
// (same logic as the Admin Portal route), then saves the result to the
// client's profile. Accepts both the new {login,password,server,broker}
// payload and the legacy {mt5Login,mt5Server,mt5Broker} field names.
router.post(["/app/mt5-connect","/client/mt5/connect"], requireAppSession, async (req: any, res) => {
  try {
    const body = req.body as Record<string, unknown>;
    const login = (body.login ?? body.mt5Login) as unknown;
    const password = (body.password ?? body.mt5Password) as string | undefined;
    const server = (body.server ?? body.mt5Server) as string | undefined;
    const broker = (body.broker ?? body.mt5Broker) as string | undefined;

    req.log.info(
      { clientId: req.clientId },
      "[ClientMT5] connect request received",
    );

    if (!login || !password || !server) {
      res.status(400).json({ error: "login, password, and server are required" }); return;
    }

    const submittedLogin=typeof login==="string"?login:typeof login==="number"?String(login):"";
    const loginNum = Number(submittedLogin);
    if (!/^\d+$/.test(submittedLogin) || submittedLogin.length>32 || !Number.isInteger(loginNum) || loginNum <= 0) {
      res.status(400).json({ error: "login must be a valid positive integer" }); return;
    }

    if (typeof password !== "string" || password.length > 1024 || typeof server !== "string" || server.length > 256 || !Number.isSafeInteger(loginNum)) {
      res.status(400).json({error:"Invalid account credentials"});return;
    }
    if(body.accountMode!==undefined && !["demo","live"].includes(String(body.accountMode))){
      res.status(422).json({connected:false,code:"UNSUPPORTED_ACCOUNT_CONFIGURATION",error:"This account type is currently unavailable"});return;
    }
    if (broker !== undefined && !isSupportedMt5Broker(broker)) {
      res.status(422).json({code:"UNSUPPORTED_ACCOUNT_CONFIGURATION",connected:false,error:"This broker needs an approved private terminal profile before assignment"});return;
    }
    let account;
    try { account=await readBoundAccount(loginNum,server,password,{kind:"client",id:req.clientId}); }
    catch(error) {
      const failure=accountBindingFailure(error);
      req.log.warn({code:failure.code,configurationIssues:failure.configurationIssues,phase:"account_connection"},"Private MT5 verification failed");
      if (body.reviewIfUnassigned === true && body.requestAssignment === true && broker &&
          ["ACCOUNT_NOT_ASSIGNED", "MT5_SESSION_UNAVAILABLE", "MT5_GATEWAY_NOT_CONFIGURED",
           "MT5_GATEWAY_UNAVAILABLE", "MT5_GATEWAY_TIMEOUT"].includes(failure.code)) {
        try {
          const review = await queueReview(req.clientId, broker, String(loginNum), server.trim());
          if (review) {
            res.status(202).json({status:"review", connected:false, executionEnabled:false, review});
            return;
          }
          res.status(422).json({code:"INVALID_PROVISIONING_REQUEST",connected:false});
        } catch (error) {
          req.log.error({event:"manual_review_unavailable", missingTable:(error as any)?.code==="42P01"}, "MT5 review unavailable");
          res.status(503).json({code:"MT5_REVIEW_UNAVAILABLE",connected:false});
        }
        return;
      }
      if(failure.code==="ACCOUNT_NOT_ASSIGNED" && body.requestAssignment===true){
        if(broker===undefined){
          res.status(422).json({code:"UNSUPPORTED_ACCOUNT_CONFIGURATION",connected:false,error:"This broker needs an approved private terminal profile before assignment"});return;
        }
        if(process.env.MT5_SELF_SERVICE_PROVISIONING!=="1"){
          res.status(503).json({code:"PROVISIONING_NOT_CONFIGURED",error:"Account provisioning is not available",connected:false});return;
        }
        // Submit an authenticated intent; the existing VPS consumer owns private provisioning.
        // A hosted API must not require the VPS loopback transport or a local consumer.
        try{
          const provisioning=await ensureConnectionRequest({kind:"client",id:req.clientId},{broker,login:submittedLogin,server,password,accountMode:body.accountMode as string|undefined});
          res.status(202).json({connected:false,status:"provisioning",executionEnabled:false,provisioning});
        }catch(queueError){
          const code=queueError instanceof Error?queueError.message:"";
          const allowed=["INVALID_PROVISIONING_REQUEST","OWNERSHIP_CONFIRMATION_REQUIRED","ACCOUNT_ROLE_NOT_AUTHORIZED","PROVISIONING_REQUEST_CONFLICT","PROVISIONING_ALREADY_PENDING"];
          res.status(allowed.includes(code)?409:503).json({connected:false,code:allowed.includes(code)?code:"PROVISIONING_STORAGE_UNAVAILABLE"});
        }
        return;
      }
      res.status(failure.status).json({error:"Account connection was not verified",code:failure.code});return;
    }
    if(body.accountMode!==undefined && body.accountMode!==account.account_mode){res.status(422).json({connected:false,code:"ACCOUNT_MODE_MISMATCH",error:"Selected account type does not match verified account"});return;}
    if(account.role!=="client"){res.status(403).json({error:"A receiving client account is required"});return;}
    const balance=account.balance===null?null:String(account.balance),equity=account.equity===null?null:String(account.equity);
    if(broker!==undefined && broker!==account.broker){res.status(422).json({error:"Selected broker does not match the verified account",code:"BROKER_BINDING_MISMATCH"});return;}
    const resolvedBroker=account.broker,accountName=null,mt5LoginStr=submittedLogin,connectedAt=new Date().toISOString();

    // Encrypt the password for copy-trade execution — NEVER stored in plain text.
    const encryptedMt5Password = encryptMT5Password(password);

    try {await bindClientAccount(req.clientId,{login:mt5LoginStr,server,broker:resolvedBroker},encryptedMt5Password,{pauseCopying:true});}
    catch(error){
      const code=error instanceof Error?error.message:"";
      if(["ACCOUNT_ALREADY_BOUND","ACCOUNT_REBIND_REQUIRES_RECONCILIATION"].includes(code)){res.status(409).json({error:"Account binding requires operator review",code});return;}
      throw error;
    }

    try{await markProvisioningBound({kind:"client",id:req.clientId},mt5LoginStr,server);}catch{req.log.warn({code:"PROVISIONING_STATUS_UPDATE_UNAVAILABLE"},"Connection verified; provisioning status update pending");}
    req.log.info(
      { clientId: req.clientId },
      "[ClientMT5] connection saved to client profile",
    );

    res.json({
      connected: true,
      status: "connected",
      login: mt5LoginStr,
      server,
      broker: resolvedBroker,
      accountMode:account.account_mode,
      copyingEnabled:false,
      accountName,
      balance,
      equity,
      connectedAt,
    });
  } catch (err) {
    req.log.error({ clientId:req.clientId }, "[ClientMT5] account verification or storage failed");
    res.status(500).json({ error: "Internal server error" });
  }
});

// Account-owned health uses the same credential-bound status contract.
router.get("/app/mt5-health", requireAppSession, async (req: any, res) => {
  res.setHeader("Cache-Control","no-store");
  try {
    const status=await clientEngineStatus(req.clientId,true);
    res.json({mt5_initialized:status.connection.verified,connection:status.connection,copier:status.copier,observedAt:status.observedAt});
  } catch {res.status(503).json({mt5_initialized:false,code:"ENGINE_STATUS_UNAVAILABLE"});}
});

// Provisioning capabilities are configuration facts, never a broker authentication claim.
router.get("/app/mt5-provisioning",requireAppSession,async(req:any,res)=>{
 res.setHeader("Cache-Control","no-store");
 res.json({brokers:supportedMt5BrokerIds,accountMode:"demo",accountModes:process.env.MT5_LIVE_READONLY_ACCOUNTS==="1"?["demo","live"]:["demo"],multiAccountManagement:process.env.MT5_ACCOUNT_INVENTORY==="1",
  connectionMode:"provisioned-account-only",selfServiceProvisioning:false,requestSubmissionAvailable:process.env.MT5_SELF_SERVICE_PROVISIONING==="1",accountAssignmentAvailable:process.env.MT5_SELF_SERVICE_PROVISIONING==="1",executionEnabled:false,
  requirements:["Account-owned terminal provisioned automatically after Connect","Verified account ownership and role","Private authenticated API-to-engine transport"],
  credentialsStored:"encrypted-after-broker-verification",passwordReturned:false});
});

// Disconnect MT5
router.post("/app/mt5-disconnect", requireClientAuth, async (req: any, res) => {
  try {
    await db.update(clientSettingsTable)
      .set({ mt5Connected: false, copyingEnabled: false })
      .where(eq(clientSettingsTable.clientId, req.clientId));
    res.json({ connected: false, copyingEnabled:false, credentialsRetainedForReconciliation:true });
  } catch (err) {
    req.log.error({ err }, "MT5Disconnect error");
    res.status(500).json({ error: "Internal server error" });
  }
});

export default router;
