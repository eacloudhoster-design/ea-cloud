# Cloud copier latency and recovery hardening

Preserves the broker-confirmed BUY, SL/TP and full-close implementation. Trading stays disabled until a new owner-approved demo window. No PC Sender or UI changes.

## Changes

- Source observer wakes every200ms; account transaction callbacks mark history dirty. The durable account-wide history scan remains authoritative and retains its2-second fallback. No HTTP or trading request occurs inside the transaction callback.
- Absolute snapshots/pending targets leave the durable source outbox before audit-only DEAL receipts, in original actionable order. Acknowledgement must match the exact event ID before removal. No artificial1-second delay between acknowledged events; existing network-error backoff is preserved. Proven native transport/recovery repairs are included in generic toolkit generation.
- Transactional pg_notify wakes a persistent LISTEN connection on the VPS. Notification payloads are hints only: existing durable SQL claims and authorization remain authoritative. Two-second polling remains as missed-notification fallback. Reconnection always performs queue catchup; shutdown drains in-flight work.
- A single queue claim safely settles only superseded, unattempted absolute snapshots with matching authenticated receipt/source/mentor and no execution row. Executing work, retry/uncertain attempts and legacy ordering barriers are unchanged. This lets current closures/protection reach the broker without dispatching obsolete intermediate snapshots.
- Subscriber/name/symbol reads run in parallel. Accounts without an active owned execution session cause no unused credential/settings lookups. Copier database connections remain warm120seconds; hosted app defaults and connection-count limits are unchanged.
- Root recovery restarts only an interrupted copier under existing unexpired owner/SDK authorization and its existing bounded permit. It never clears stops, creates SDK grants, enables terminal trading, restarts a missing worker, retries a hold or extends a session. Permits are capped by actual SDK/owner/command deadlines after slow preflight.
- Gate exits retain safe timing diagnostics. Millisecond-compatible stop metadata publication remains in force. The original interruption predates these diagnostics; its precise historical predicate cannot be reconstructed conclusively.

## Verification

Real PostgreSQL TEMP-table tests cover oldest-mentor ordering, supersession, in-flight barriers, uncertain attempts, tenant separation and malformed receipts. A real LISTEN connection sees commit notifications in285ms in the measured test, ignores rollback notices, and reconnects after termination of its own test backend. This is notification latency, not a new broker execution result.

Focused root regressions cover recovery without new grants, expired permits, failed SDK capability, Stop/owner revocation, bounded deadlines and peer isolation. Observer package/credential tests and an actual MT5 compilation pass. Real browser-session API regression includes cross-owner refusal and restricted-token rotation/revocation. TypeScript checking passes.

The67 historical failed signals remain terminal, not replayed or deleted:61 observer-disabled/revoked,3 gateway-verification failures,2 paused bots and1 original SDK comment rejection. All latest source inventories for those scopes are zero. The ambiguous original signal20 matches retained SDK mapping1, classified verified_not_submitted after order_check error-2 before order_send. Broker-confirmed current test receipts and original journals remain preserved.

## Acceptance boundary

No new broker performance result is claimed. Prior measured entry22.553s, snapshot-to-SLTP16.804s and recovered closure218.791s remain the honest baseline. The1–5second goal and15second maximum must be measured again in a fresh, explicitly authorized demo test after this deployment. Do not replay old source trades to generate that test.

A private source observer token is rotated through the original mentor session while sharing is disabled and the source is flat. Broker credentials, account sessions, robot identity, event IDs, source ownership and durable outbox/state are preserved. No maintenance form is added.
