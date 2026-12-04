# Production completion checkpoint

Baseline: broker acceptance731158d (opening8.506s, SL/TP6.547s, closure6.112s). The owner accepted functionality and retired the five-second target. These results are preserved; they do not verify the newly changed human-readable broker comment or the scanner sender.

## New implementation

All native market/pending/close/modify dispatch and backend legacy/copy/scanner senders require the licensed mentor's actual bot name and the exact `| EA Cloud` suffix. Shared formatters preserve the suffix, trim only the name to30 UTF-8 bytes (the pinned SDK previously rejected31-byte comments), and reject missing/invalid names. Generated EA Cloud trading packages use the same formatter. Existing third-party mentor PC bots are untouched; their own source-account comments are not rewritten. Copied follower orders receive the mandatory EA Cloud comment.

The scanner uses the existing absolute-target SDK dispatcher, account-specific routing and persistent journal. Stable client/account/scan/slot identities survive changed request UUIDs. A new technical intent queue supports cold workers without broadcasting a mentor signal. Protected browser authentication is mandatory; a Base64 identity hint is never authentication. Only actual broker tickets create accepted outcomes. Uncertain submissions remain held, with confirmed partial outcomes preserved. Stop cancels queued/preparing requests and is rechecked between batch slots. Server-side processing continues when the phone closes.

Normal authenticated Start consent is recorded from the verified browser session and current password fingerprint. It persists after logout, but current licence, original account binding, mentor and password checks remain authoritative. Short native leases are internal renewable authority, not one-hour product windows. Hot renewal preserves the SDK process, epoch, holds and journal. The copier permit still refreshes through a short service restart with its persistent queue.

Cloud source installation uses the original mentor's isolated terminal and capture-only observer. The account-wide observer detects manual trades and arbitrary existing PC-bot magic numbers without a PC sender. Compilation was verified in MetaEditor with0 errors/0 warnings; end-to-end fresh-account provisioning/install still needs capacity and broker-backed verification. Source readiness requires a recent authenticated healthy heartbeat; UI submission alone never means readiness.

## Financial gates

Do not enable live execution as part of code deployment. Keep Render `EA_MT5_MANAGEMENT_ONLY=1`, root `EA_BOT_EXECUTION_ENABLED=0`, `EA_BOT_LIVE_EXECUTION_ENABLED=0`, existing emergency latches asserted and all test grants retired until a newly authorized activation. No new broker orders were submitted during implementation.

The normal execution profile is `EA_BOT_AUTHORIZATION_MODE=authenticated`, `EA_AUTOMATIC_LICENSE_ROUTING=1`, `EA_SCANNER_EXECUTION_QUEUE=1`, existing `EA_BOT_SESSION_CONTROL=queue`, source/gateway bindings and original protected database configuration. A missing explicit mentor policy can derive a virtual allocation from existing client settings; an existing disabled/stricter mentor policy remains authoritative. No customer records or licences are reassigned. Broker-capacity and resource admission remain mandatory. Isolated read-only onboarding is opt-in on both provisioner layers and the intent consumer; it never grants financial execution.

## Journal compatibility and rollback

Never delete or reset account SQLite journals, owner witnesses, holds or authorization history. Journal v2 binds immutable account identity separately from mutable risk settings. A v1 transition requires a root-signed predecessor already consumed by that same journal, and records a durable transition audit. Unknown/mismatched journals fail closed. Historical ambiguous orders are never replayed blindly; identical human-readable comments are not treated as unique operation IDs.

Before rollout record each effective unit `ExecStart`, root drop-in and pinned release. Stage the reviewed source and built backend helpers in a new immutable release. Roll back API/controller code with gates closed. **After a journal has transitioned to v2, retain the v2-compatible SDK during rollback**; an old SDK cannot safely adopt the new binding. Do not restore stale journal snapshots. Preserve original731158d acceptance evidence and active credentials.

## Remaining acceptance and capacity

New comments and direct scanner execution require a fresh bounded demo authorization before actual broker-side verification. Reuse already accepted copy opening/modification/closure evidence; request only necessary new financial checks. No live-money authorization is implied.

Disk is98% of58GiB with~1.7GiB free; RAM4GiB and swap2GiB are constrained. New accounts require image size plus2GiB disk reserve and512MiB available RAM. Cache-only cleanup is insufficient to claim scale readiness. No infrastructure purchase, database migration or location change is authorized. Aiven ordinary capacity is17 connections; bounded existing pools plus one scanner coordinator must stay within that budget. The current remote database RTT is a reliability/capacity consideration, not a reason to repeat latency acceptance.
