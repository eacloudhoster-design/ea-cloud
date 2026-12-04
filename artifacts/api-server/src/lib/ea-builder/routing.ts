import { createHash } from "node:crypto";
import {
  usersTable,
  easTable,
  robotBuildsTable,
  observerPositionsTable,
  mt5ConnectionsTable,
  tradeSignalsTable,
} from "@workspace/db";
import { and, eq, gt, inArray, ne, sql } from "drizzle-orm";
import type { z } from "zod";
import { robotEvent } from "./contracts";
import {sourceVerificationPredicate} from './source-verification';
export const sourceKey = (
  mentor: number,
  account: string,
  server: string,
  position: string,
) =>
  createHash("sha256")
    .update(JSON.stringify([mentor, account, server, position]))
    .digest("hex");
export async function verifiedSource(
  tx: any,
  mentorId: number,
  account: string,
  server: string,
) {
  const login = Number(account);
  if (!Number.isSafeInteger(login) || login < 1)
    return false;
  const rows = login<=2147483647?await tx
    .select({ id: mt5ConnectionsTable.id })
    .from(mt5ConnectionsTable)
    .where(
      and(
        eq(mt5ConnectionsTable.mentorId, mentorId),
        eq(mt5ConnectionsTable.mt5Login, login),
        eq(mt5ConnectionsTable.mt5Server, server),
        eq(mt5ConnectionsTable.status, "connected"),
        gt(mt5ConnectionsTable.connectedAt, new Date(Date.now() - 86400000)),
      ),
    )
    .limit(1):[];
  if(rows.length)return true;
  if(typeof tx.execute!=='function')return false;
  const result=await tx.execute(sql`SELECT id FROM mt5_account_inventory WHERE owner_kind='mentor' AND owner_id=${mentorId} AND account_role='mentor' AND login=${account} AND server=${server} AND state='linked' AND verified_at>now()-interval '24 hours' LIMIT 1`);
  return result.rows.length>0;
}
/** Shared mentor-row lock serializes activation, legacy ingestion and observer dispatch. */
export async function lockMentor(tx: any, id: number) {
  await tx
    .select({ id: usersTable.id })
    .from(usersTable)
    .where(eq(usersTable.id, id))
    .for("update")
    .limit(1);
}
export async function legacyBlocked(tx: any, mentorId: number) {
  const rows = await tx
    .select({ id: robotBuildsTable.id })
    .from(robotBuildsTable)
    .where(
      and(
        eq(robotBuildsTable.mentorId, mentorId),
        eq(robotBuildsTable.copyEnabled, true),
      ),
    )
    .limit(1);
  return rows.length > 0;
}
export async function enableObserver(
  tx: any,
  robot: any,
  legacyConsent: boolean,
  manualDemoConsent = false,
  production = false,
) {
  if (
    !["existing-observer", "integrated-ea"].includes(robot.mode) ||
    robot.revokedAt
  )
    return "Create an EA package before enabling trade sharing.";
  const [ea] = await tx
    .select()
    .from(easTable)
    .where(
      and(eq(easTable.id, robot.eaId), eq(easTable.mentorId, robot.mentorId)),
    )
    .limit(1);
  if (!ea?.isActive)
    return "Enable the owned source EA before enabling its observer.";
  if (!legacyConsent)
    return "Confirm that EA Cloud will reject this mentor's legacy webhook while observer copying is enabled. Check the original EX5's old destination independently.";
  if (robot.sourceMagic === "0") {
    if (!manualDemoConsent || robot.mode !== "existing-observer" || !robot.sourceAccount || !robot.sourceServer)
      return "Manual source copying requires explicit demo consent and a verified account observer.";
    const proof = await tx.execute(sql`SELECT id FROM mt5_account_inventory WHERE owner_kind='mentor' AND owner_id=${robot.mentorId} AND account_role='mentor' AND login=${robot.sourceAccount} AND server=${robot.sourceServer} AND (account_mode='demo' OR (${production} AND account_mode='live')) AND state='linked' AND verified_at>now()-interval '24 hours' LIMIT 1`);
    if (!proof.rows.length) return "Manual source copying requires this owner's verified demo master account.";
  }
  if (
    !robot.sourceAccount ||
    !robot.sourceServer ||
    !(await verifiedSource(
      tx,
      robot.mentorId,
      robot.sourceAccount,
      robot.sourceServer,
    ))
  )
    return "Verify this exact source login/server using the existing MT5 connection panel (successful connection within 24 hours).";
  if (
    !robot.lastHeartbeatAt ||
    Date.now() - new Date(robot.lastHeartbeatAt).getTime() > 30000 ||
    !robot.historyHealthy ||
    (robot.lastEventAt &&
      new Date(robot.lastEventAt) > new Date(robot.lastHeartbeatAt))
  )
    return "Waiting for a recent authenticated MT5 heartbeat and healthy history reconciliation.";
  if ((!production && robot.inventoryCount !== 0) || robot.queueDepth !== 0)
    return "Start flat: close eligible source positions and drain the observer outbox before enabling copying. Existing trades are never copied retroactively.";
  const pending = await tx
    .select({ id: tradeSignalsTable.id })
    .from(tradeSignalsTable)
    .where(
      and(
        eq(tradeSignalsTable.mentorId, robot.mentorId),
        inArray(tradeSignalsTable.status, ["pending", "executing"]),
      ),
    )
    .limit(1);
  if (pending.length)
    return "Wait for the existing mentor execution queue to settle first.";
  const duplicate = await tx
    .select({ id: robotBuildsTable.id })
    .from(robotBuildsTable)
    .where(
      and(
        eq(robotBuildsTable.mentorId, robot.mentorId),
        eq(robotBuildsTable.sourceAccount, robot.sourceAccount),
        eq(robotBuildsTable.sourceServer, robot.sourceServer),
        eq(robotBuildsTable.copyEnabled, true),
        ne(robotBuildsTable.id, robot.id),
      ),
    )
    .limit(1);
  if (duplicate.length)
    return "Another observer already owns copying for this source account.";
  await tx
    .update(robotBuildsTable)
    .set({
      copyEnabled: true,
      activatedAt: new Date(),
      startSequence: robot.lastSequence || "0",
    })
    .where(eq(robotBuildsTable.id, robot.id));
  return null;
}
export async function routeSnapshot(
  tx: any,
  robot: any,
  payload: z.infer<typeof robotEvent>,
  receiptId: string,
) {
  if (!["SNAPSHOT","PENDING"].includes(payload.kind))
    return { state: "capture_only", signalId: null };
  const key = sourceKey(
      robot.mentorId,
      payload.sourceAccount,
      payload.sourceServer,
      payload.kind==="PENDING"?"pending:"+payload.orderId:payload.positionId,
    ),
    sequence = payload.sequence!;
  // Mentor-first locking remains in capture. Read/advance the position and its
  // fresh source proof in one statement; concurrent/stale updates fail closed.
  const result=await tx.execute(sql`WITH prior AS MATERIALIZED (
    SELECT sequence,symbol FROM ${observerPositionsTable} WHERE key=${key} FOR UPDATE
  ), advanced AS (
    INSERT INTO ${observerPositionsTable}(key,robot_id,mentor_id,position_id,sequence,volume,side,symbol,updated_at)
    SELECT ${key},${robot.id},${robot.mentorId},${payload.kind==='PENDING'?'pending:'+payload.orderId:payload.positionId},${String(sequence)}::bigint,${String(payload.volume)},${payload.side},${payload.symbol},now()
    WHERE NOT EXISTS(SELECT 1 FROM prior WHERE sequence>=${String(sequence)}::bigint OR symbol<>${payload.symbol})
    ON CONFLICT(key) DO UPDATE SET sequence=excluded.sequence,volume=excluded.volume,side=excluded.side,updated_at=excluded.updated_at,robot_id=excluded.robot_id,mentor_id=excluded.mentor_id,position_id=excluded.position_id
    WHERE observer_positions.sequence<excluded.sequence AND observer_positions.symbol=excluded.symbol
    RETURNING key
  ) SELECT (SELECT sequence FROM prior) AS sequence,(SELECT symbol FROM prior) AS symbol,
    EXISTS(SELECT 1 FROM prior) AS existed,EXISTS(SELECT 1 FROM advanced) AS advanced,
    ${sourceVerificationPredicate(robot.mentorId,payload.sourceAccount,payload.sourceServer)} AS verified`);
  const current=(result.rows??result)[0];
  const prior=current.existed?current:null;
  if (prior && Number(prior.sequence) >= sequence)
    return { state: "stale_snapshot", signalId: null };
  if (prior && prior.symbol !== payload.symbol)
    return {state:"blocked_position_identity_change",signalId:null};
  if(!current.advanced)return {state:'stale_snapshot',signalId:null};
  if (!robot.copyEnabled || sequence <= Number(robot.startSequence || 0))
    return { state: "capture_only", signalId: null };
  if (
    robot.revokedAt ||
    payload.sourceMagic !== robot.sourceMagic ||
    payload.mixed
  )
    return { state: "blocked_source_filter", signalId: null };
  if (
    !current.verified
  )
    return { state: "source_verification_expired", signalId: null };
  if (!prior && payload.volume === 0)
    return { state: "already_flat", signalId: null };
  const signalInsert = tx
    .insert(tradeSignalsTable)
    .values({
      mentorId: robot.mentorId,
      eaId: robot.eaId,
      observerEventId: receiptId,
      signal: "SYNC",
      symbol: payload.symbol,
      orderType: payload.side,
      lots: String(payload.volume),
      openPrice: String(payload.price),
      stopLoss: String(payload.stopLoss),
      takeProfit: String(payload.takeProfit),
      ticket: key,
      comment: robot.displayName,
      rawPayload: JSON.stringify({
        protocol: payload.kind==="PENDING"?"EA_OBSERVER_PENDING_V1":"EA_OBSERVER_SYNC_V2",
        ...(payload.kind==="PENDING"?{orderType:payload.pendingType,state:payload.pendingState==='active'?'active':'cancel',price:payload.price,stoplimit:payload.stopLimit??0,typeTime:payload.typeTime,expiration:payload.expiration}:{}),
        robotId: robot.id,
        sourceKey: key,
        sequence,
        sourceVolume: payload.volume,
        sourceMagic: payload.sourceMagic,
        accountMode: payload.accountMode,
        side: payload.side,
      }),
      status: "pending",
    })
    .returning({ id: tradeSignalsTable.id });
  // Same transaction/commit semantics; INSERT RETURNING and its notification
  // share one round trip. No wake is visible before the outer COMMIT.
  const made=tx.$with('created_copy_signal').as(signalInsert);
  const [signal]=await tx.with(made).select({id:made.id,notified:sql`pg_notify('ea_copy_signals',${made.id}::text)`}).from(made);
  return { state: "enqueued", signalId: signal.id };
}
