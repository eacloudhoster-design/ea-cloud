// Production defaults to account management until a separately accepted execution rollout.
process.env.EA_MT5_MANAGEMENT_ONLY??="1";
import {reportMt5TransportReadiness} from "./lib/mt5-transport-readiness";
import {startProvisioningConsumer} from "./lib/mt5-provisioning-runtime";
import {startPushWorker, stopPushWorker} from "./lib/web-push";
import http from "http";
import app from "./app";
import { createWsServer } from "./ws";
import { logger } from "./lib/logger";
import { db, pool, brokerServersTable } from "@workspace/db";
import { startBackendDiagnostics } from "./lib/backend-lifecycle";
import { createShutdown } from "./lib/shutdown";
import { backfillApiKeys, backfillEncryptedKeys } from "./lib/api-key";
import { expireStaleAccounts } from "./routes/mt5-validation";
import { reconcileOnStartup, startWorker, stopWorker, signalWorkerHealthy } from "./lib/signal-worker";

async function seedBrokerServers() {
  try {
    const existing = await db.select({ id: brokerServersTable.id }).from(brokerServersTable).limit(1);
    if (existing.length > 0) return; // already seeded

    const servers: Array<{ brokerName: string; serverName: string; serverType: "demo" | "live" }> = [
      // Exness Demo
      ...Array.from({ length: 15 }, (_, i) => ({
        brokerName: "Exness",
        serverName: i === 0 ? "Exness-MT5Trial" : `Exness-MT5Trial${i + 1}`,
        serverType: "demo" as const,
      })),
      // Exness Live
      ...Array.from({ length: 30 }, (_, i) => ({
        brokerName: "Exness",
        serverName: i === 0 ? "Exness-MT5Real" : `Exness-MT5Real${i + 1}`,
        serverType: "live" as const,
      })),
      // JustMarkets
      { brokerName: "JustMarkets", serverName: "JustMarkets-Live", serverType: "live" },
      { brokerName: "JustMarkets", serverName: "JustMarkets-Live2", serverType: "live" },
      { brokerName: "JustMarkets", serverName: "JustMarkets-Live3", serverType: "live" },
      { brokerName: "JustMarkets", serverName: "JustMarkets-Demo", serverType: "demo" },
      { brokerName: "JustMarkets", serverName: "JustMarkets-Demo2", serverType: "demo" },
      { brokerName: "JustMarkets", serverName: "JustMarketsCY-Live", serverType: "live" },
      { brokerName: "JustMarkets", serverName: "JustMarketsCY-Demo", serverType: "demo" },
      // Profin Wealth
      { brokerName: "Profin Wealth", serverName: "Profin Wealth-Live", serverType: "live" },
      { brokerName: "Profin Wealth", serverName: "Profin Wealth-Demo", serverType: "demo" },
      // RCG Markets
      { brokerName: "RCGMarkets", serverName: "RCGMarkets-Real", serverType: "live" },
      { brokerName: "RCGMarkets", serverName: "RCGMarkets-Demo", serverType: "demo" },
    ];

    await db.insert(brokerServersTable).values(servers);
    logger.info({ count: servers.length }, "Broker servers seeded");
  } catch (err) {
    logger.warn({ err }, "Broker server seed skipped");
  }
}

// Queue control cannot accidentally start a second financial consumer on Render.
if(process.env.EA_BOT_SESSION_CONTROL==='queue'&&process.env.EA_MT5_MANAGEMENT_ONLY!=='1'){
 if(process.env.EA_SIGNAL_WORKER_MODE!=='external'||process.env.EA_OBSERVER_READINESS_SOURCE!=='controller'||process.env.MT5_PROVISIONING_CONSUMER!=='0'||process.env.EA_RELEASE_MODE!==undefined||process.env.PUBLIC_WEBSITE_ORIGIN!=='https://eacloudhoster.online')throw Error('DEMO_BOT_PRODUCER_PROFILE_INVALID');
}
logger.info({event:'bot_execution_configuration',managementOnly:process.env.EA_MT5_MANAGEMENT_ONLY==='1',sessionControl:process.env.EA_BOT_SESSION_CONTROL==='queue'?'queue':'legacy',signalConsumer:process.env.EA_SIGNAL_WORKER_MODE==='external'?'external':'local',controllerReadiness:process.env.EA_OBSERVER_READINESS_SOURCE==='controller',releaseProfileConfigured:process.env.EA_RELEASE_MODE!==undefined},'Bot execution configuration checked');

const rawPort = process.env["PORT"];

if (!rawPort) {
  throw new Error("PORT environment variable is required but was not provided.");
}

const port = Number(rawPort);

if (Number.isNaN(port) || port <= 0) {
  throw new Error(`Invalid PORT value: "${rawPort}"`);
}

const server = http.createServer(app);
const sockets = createWsServer(server);
const stopDiagnostics = startBackendDiagnostics(pool, logger, signalWorkerHealthy);
let shuttingDown = false;
let stopProvisioningConsumer=()=>{};
const shutdown = createShutdown({ server, sockets, pool, log: logger,
  stop: () => { shuttingDown = true; stopWorker(); stopPushWorker(); stopDiagnostics(); stopProvisioningConsumer(); },
  exit: () => process.exit(0),
});
process.once("SIGTERM", () => shutdown("SIGTERM"));
process.once("SIGINT", () => shutdown("SIGINT"));
// Observe fatal failures without swallowing Node's normal fatal termination.
process.on("uncaughtExceptionMonitor", (_error, origin) => {
  logger.fatal({ event: "backend_fatal_exception", origin }, "Backend terminating after uncaught exception");
});

// Open the port FIRST so the deployment health check passes and the container
// becomes ready. Startup/maintenance tasks must never gate `listen()` — if one
// of them rejects, the server still serves traffic instead of the port never
// opening and the deploy failing its readiness probe.
server.listen({port, ...(process.env.API_LISTEN_HOST ? {host:process.env.API_LISTEN_HOST} : {})}, () => {
  if (shuttingDown) return;
  logger.info({ port }, "Server listening");
  void reportMt5TransportReadiness(logger).catch(()=>logger.warn({event:"mt5_transport_readiness",code:"MT5_GATEWAY_UNAVAILABLE"},"Private transport check unavailable"));
  if(process.env.EA_MT5_MANAGEMENT_ONLY!=="1")startPushWorker(logger,signalWorkerHealthy);
  try{stopProvisioningConsumer=startProvisioningConsumer(logger);}catch{logger.warn({code:"PRIVATE_PROVISIONER_NOT_CONFIGURED"},"Provisioning consumer not started");}
  if(process.env.EA_MT5_MANAGEMENT_ONLY!=="1")void runStartupTasks();
  else logger.info({mode:"management",executionEnabled:false,startupMaintenance:false},"Account management runtime; signal execution and startup maintenance disabled");
});

async function runStartupTasks() {
  try {
    // Best-effort maintenance tasks. Failures are logged but must never block the
    // server (already listening) or each other.
    const maintenance: Array<{ name: string; run: Promise<unknown> }> = [
      { name: "seedBrokerServers", run: seedBrokerServers() },
      { name: "backfillApiKeys", run: backfillApiKeys(logger) },
      { name: "backfillEncryptedKeys", run: backfillEncryptedKeys(logger) },
      { name: "expireStaleAccounts", run: expireStaleAccounts(logger) },
    ];

    const results = await Promise.allSettled(maintenance.map((t) => t.run));
    results.forEach((result, i) => {
      if (result.status === "rejected") {
        logger.error({ err: result.reason, task: maintenance[i]!.name }, "Startup task failed");
      }
    });
    const failed = results.filter((r) => r.status === "rejected").length;
    if (failed > 0) {
      logger.warn({ failed, total: maintenance.length }, "Some startup tasks failed");
    }

    // The durable signal queue worker may ONLY start after reconciliation has
    // SUCCESSFULLY re-queued signals interrupted by the previous shutdown. If
    // reconciliation fails, skip the worker (safe degraded state) rather than
    // risk double- or missed-processing of in-flight signals.
    try {
      await reconcileOnStartup(logger);
      if (!shuttingDown) startWorker(logger);
    } catch (err) {
      logger.error({ err }, "Startup reconciliation failed; signal worker NOT started");
    }
  } catch (err) {
    logger.error({ err }, "Unexpected error during startup tasks");
  }
}
