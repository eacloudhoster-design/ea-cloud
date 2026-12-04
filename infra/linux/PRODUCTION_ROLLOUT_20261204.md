# Production completion checkpoint

> Latest acceptance: copied opening/closing comments and Chart Scanner market SELL are now broker-confirmed. See SCANNER_MARKET_ACCEPTANCE_20261204.md. Earlier pending-acceptance statements below describe historical checkpoints. Financial execution is currently disabled and protections restored.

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

## Deployed checkpoint and precise owner actions

PR181 merged as2837f43; PR182 merged asa476242. Render deployment `dep-dc999au7bikc73f2pg6g` is live. VPS release `/opt/ea-cloud/releases/production-workflows-20261204-e8374818` runs the gateway, main Start controller, independent Stop controller and disabled scanner coordinator. Both original protected sessions and their existing demo794→588 relationship verify through the official website. Actual read-only broker snapshots show both accounts flat, no pending orders and AutoTrading off. Financial worker/copier remain inactive; emergency latches remain asserted.

An additional nonfinancial preflight found an issuer edge case: different grants can share an assignment digest, but only a consumed predecessor proves journal continuity. The issuer now selects a signed grant present in that account's consumed-authorization table. A read-only check confirmed the original follower has this proof and no journal hold. It did not migrate or change the live journal.

Offline regression evidence:56 native adapter tests,35 controller tests;64 clients/128 sessions across2 mentors with isolated routing, revocation, Stop and replay checks;5-broker synthetic end-to-end restart, partial/full close and failure-isolation checks. These simulations placed no broker orders and are not broker certification. Test logs are under `/var/lib/ea-cloud/validation/production-*20261204.log`.

The original follower owner's scanner request correctly returns403 `SCANNER_ACCESS_REQUIRED`: no scanner entitlement exists. The owner must use the existing `https://eacloudhoster.online/superadmin/scanner` page, sign in normally, unlock Scanner Management with their password privately, find the existing follower client's account and select **Manage access**. A narrowly bounded acceptance grant can use Active,1 scan credit, an explicit expiry and audit reference `bounded-demo-acceptance-20261204`. Do not create a client/licence, enable unlimited credits, change customer subscriptions or send credentials/cookies in chat. Only the actual authorized superadmin can make that decision.

A fresh unsigned proposal is `/root/ea-cloud-production-verification.pending.json`. It is not an approval or execution grant. Once original-owner consent is confirmed, verify current sessions with `/usr/local/sbin/ea-cloud-owner-auth --role both --verify`; re-login is unnecessary while valid. Proposed testing uses the existing demo794/588 pair, one sequential0.01-lot copy entry and one client-confirmed scanner entry,0.02 maximum exposure,2-position limit and3600 seconds. A temporary demo-only drawdown exception requires explicit fresh confirmation; permanent policies/history stay unchanged. Partial-close broker testing remains deferred under the0.01 cap. No live-money authority is requested or implied.

Cache-only cleanup removed35,145,131 bytes. Disk remains98% full:~1.72GB free versus~2.35GB required for the next sanitized image plus reserve. No account terminal, credential, database or recovery backup was removed. Current database observation:6 service connections of20 total (3 reserved),284ms warm roundtrip and1916ms new TLS connection. Physical admission remains enforced. More RAM and disk are the cost-effective scale improvement; an8GiB-RAM/80GiB-disk VPS tier is a recommendation for headroom, not a purchase or measured account capacity guarantee. No database migration or regional move was performed.

## Safe rollback commands

Run only with financial execution already stopped and both emergency latches asserted. Keep the v2-compatible SDK after any real journal transition. Read the selected release's `DEPLOYMENT.json` and `OVERRIDES_BEFORE.json` first.

```sh
sudo systemctl disable --now ea-scanner-session-controller.service
sudo python3 - /opt/ea-cloud/releases/REVIEWED_RELEASE <<'PY'
import json,sys
from pathlib import Path
release=Path(sys.argv[1]).resolve()
if release.parent!=Path('/opt/ea-cloud/releases') or not release.name.startswith('production-workflows-'):raise SystemExit('Reviewed release required')
before=json.loads((release/'OVERRIDES_BEFORE.json').read_text())
for value in json.loads((release/'DEPLOYMENT_OVERRIDES.json').read_text()):
    path=Path(value)
    if not str(path).startswith('/etc/systemd/system/'):raise SystemExit('Unexpected override')
    if value in before:path.write_text(before[value])
    else:path.unlink(missing_ok=True)
# A read-only service config backup contains paths and pinned hashes, never new
# customer records. Restore it only if this release changed the driver pin.
saved=release/'READONLY_SERVICE_BEFORE.json'
if saved.exists():
    import os
    target=Path('/etc/ea-cloud/private-provisioner/config.json')
    temporary=target.with_name('.reviewed-rollback')
    fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as stream:stream.write(saved.read_bytes())
    os.replace(temporary,target)
PY
sudo systemctl daemon-reload
sudo systemctl restart ea-engine-gateway ea-bot-session-controller ea-bot-stop-controller ea-private-provisioner
```

Do not delete releases, SQLite journals, holds or original evidence as part of rollback. Restoring an older API does not grant financial execution.

The final controller fence also retires active authenticated runtimes when platform execution is disabled, and refuses lease renewal without the platform execution flag, current intent and clear emergency gates.36 controller tests pass. The public client bundle at `/ea-app/` contains the durable execution-status polling and uncertainty guard; both owner sessions remained valid after deployment. PR183 Render deployment `dep-dc99g5dg1s2s73acn180` is live. The final per-service deployment evidence remains under the immutable release and `/var/lib/ea-cloud/validation`.

## Native acceptance repair during the authorized comment/scanner window

Actual pinned Windows MT5 order_check accepted29-byte mentor comments but rejected30 bytes with SDK error-2 `Invalid "comment" argument`. No order_send was used for this diagnosis. Both shared formatters now cap the comment at29 UTF-8 bytes and preserve the exact `| EA Cloud` suffix. For the actual20-byte mentor name SMC BLUEPRINT EA V3+, the compatible comment is `SMC BLUEPRINT EA V3| EA Cloud`; only the final name character is trimmed. This is SDK validation evidence, not yet broker execution evidence.

A nontransactional scanner validation result is now handled separately from an uncertain financial submission. None/unavailable order_check does not create a financial recovery hold; original-account identity failures still do. New persistent hold events contain only safe call frames, epoch and binding, never credentials.58 adapter tests and4 formatter tests pass. The standby launcher is repinned alongside the execution launcher so it can parse current signed policy metadata during Stop restoration.

The false-positive pre-execution diagnostic hold was reviewed offline only after the SDK stopped, both broker exposure counts were zero, no financial or pending intents had been created in the authorized window, and no unresolved allocation existed. A technical hold-review audit was appended, the original marker was retained under a reviewed name, and no journal, authorization history or replay ID was reset. Evidence: `/var/lib/ea-cloud/validation/scanner-diagnostic-hold-review-20261204.json`.

## Expired-window safety repair

The comments/scanner window expired at2026-12-04T12:44:46Z. Both emergency stops, disabled coordinators, original account risk and read-only follower permissions were restored. No financial intents or broker trade receipts were created in that window; new broker-side comment and scanner execution acceptance are still outstanding.

A durable hold event identified the precise false-positive path: an account-status poll at12:44:46.818Z entered initialization after its signed grant expired and the generic initialization exception handler persisted a recovery hold. Expected authorization expiry and active emergency stops now deny access without creating a new financial ambiguity hold. Identity, assignment, SDK integrity and actual uncertain financial outcomes retain their holds. Existing holds are never cleared by this change.61 adapter tests include expiry/Stop refusal, preservation of an existing hold and harmless quote warmup.

Scanner market data now rejects missing, zero, crossed or stale quotes before presenting a plan. Its read-only quote accessor cannot create a fill-ambiguity hold merely because market data is warming. The host retries only these nonfinancial quote reads for up to5 seconds while revalidating the accepted original-owner intent; financial dispatch is never retried by that helper.3 readiness tests cover warmup, revocation and expiry;23 gateway tests include the complete owned scanner check payload and redacted validation field paths. The earlier gateway422 could not be reproduced with a valid complete payload after restart; a valid request on an owned standby correctly returns403, while the direct bound worker order_check passed during the approved window. Do not describe that as completed scanner trade execution.

The expiry-generated hold was reviewed offline with the matching signed grant epoch and expiry event, flat broker exposure, zero new intents and no unresolved allocations. Its marker and the review audit remain preserved. No financial execution was enabled during review.

Safe resource cleanup removed4.6MB of obsolete synthetic fixtures and a131,588,216-byte obsolete validation executable only after its SHA-256 matched a retained pinned JustMarkets image and no process referenced the obsolete path. Account files, credentials, databases and recovery backups were retained. Disk and RAM capacity remain insufficient for claiming platform scale readiness; no purchase or migration was performed.
