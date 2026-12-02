/** Server-side receipt timing, never a claim of source-to-broker latency. */
export function copyTiming(createdAt: Date | string, startedAt: number, elapsedMs: number) {
  const receivedAt = new Date(createdAt).getTime();
  const processingMs = Math.max(0, Math.round(elapsedMs));
  const queueMs = Number.isFinite(receivedAt) ? Math.max(0, startedAt-receivedAt) : null;
  return { queueMs, processingMs, backendToReceiptMs:queueMs===null?null:queueMs+processingMs,
    targetMs:15_000, sourceToBrokerVerified:false };
}
/** Concurrency bounds resource use, not account enrolment or eligible recipient count. */
export function followerConcurrency(jobCount:number, configured=process.env.COPY_ENGINE_ACCOUNT_CONCURRENCY) {
  const count=configured===undefined?4:Number(configured);
  if (!Number.isSafeInteger(count)||count<1) throw Error('INVALID_COPY_ENGINE_ACCOUNT_CONCURRENCY');
  return Math.min(count,jobCount);
}
