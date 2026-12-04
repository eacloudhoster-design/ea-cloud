# Demo execution repair checkpoint — 2 December 2026 SAST

Official website: https://eacloudhoster.online. Application PR169/e11c4cd is live; PR167 manual-demo opt-in and Person1 PR168 supported-broker changes are preserved. No UI, customer identity, licence, subscription, password or ownership changes. No orders were submitted or requested from the owner.

## Actual evidence

Both original protected sessions verify the original master ***794/follower ***588 relationship. Exact XAUUSD.m contracts match (100 oz, minimum/step0.01); both accounts were demo and empty. A capture-only, magic0 source observer was obtained through the actual mentor package endpoint, compiled by the installed MetaEditor (zero errors/warnings), installed and authenticated with healthy empty inventory. Source algorithmic trading remains off; only the official WebRequest origin was added.

The real signed follower SDK session reached execution_enabled=true, simulation=false, account_mode=demo, journal_holds=0, with persistent journal and absolute targets verified. This is actual capability proof, not proof that a broker order was copied. The copier then exposed a private CA permission error; corrected using systemd credentials, preserving verify-full TLS. A separate restricted DynamicUser read-only query verified the same Aiven connection over TLSv1.3. The copier now uses Type=notify and sends READY only after DB access and startup reconciliation. Its positive execution startup still requires the next authorized window; the closed/expired-permit startup was verified to fail systemctl Start rather than falsely acknowledge success.

The last owner Start/Stop failures were also traced to BlockingIOError: enrollment held its mutation lease during broker network calls. The export now runs before that lease and freshness is rechecked before mutation. Owner handover waits up to55seconds rather than failing immediately. Stop was verified through systemd PrivateTmp with this repair, the SDK worker is inactive, standby/read-only API restored, and the hosted client persistently reports stopped.

Wine mapped the inaccessible root0700 stop directory to ENOENT. The new fixed-path, root-owned mirror contains a directory_verified attestation, required for Windows ENOENT fallback. Missing/unverified/stale metadata and real latches remain closed. The initialization-only hold was reviewed with both latches asserted, worker stopped, real broker positions/orders0 and ALL allocation/order/pending journals empty; the hold marker was archived, not erased, and epochs/authorization history retained. No permissions on /etc/ea-cloud were widened.

The restoration guard now sets both absolute UTC and monotonic deadlines, avoiding a later restoration deadline after a forward wall-clock adjustment. Actual Windows/Wine probing confirmed asserted stops block execution. Focused tests: exact contract6, manual demo activation4, worker diagnostics12, attestation2 plus existing gates6, controller recovery17, engine controller3, enrollment7, allocator reader5, restoration6. These checks do not replace broker acceptance.

## Standby and authorization

The original signed approval expired at 2026-12-01T21:55:34Z (23:55:34 SAST). No automatic renewal occurred. Both original stop contents/hashes are restored. Root EA_BOT_EXECUTION_ENABLED=0; Render EA_MT5_MANAGEMENT_ONLY=1 is deployed. Copier inactive, SDK worker inactive, read-only services/standby active, no failed units observed. The source observer is authenticated but copyEnabled=false via the normal mentor disable-copy endpoint. The protected pending input preserves historical approval and now requires a new explicit window; it cannot silently reuse owner_confirmed=true.

Existing 0.01 fixed lots,0.02 exposure,2 open trades,1% drawdown, XAUUSD.m, both sides and at most2 OWNER-operated source entries remain the proposed scope. Broker partial-close/pending-order tests remain deferred. Do not request the first trade until actual copier READY, active controller acknowledgement and successful owner-scoped source enablement all pass with sufficient remaining time. Check current gold tradability before starting the next window. Do not increase lots or extend approval to finish a late test.

## Current pins and commands

```bash
sudo /usr/local/sbin/ea-cloud-owner-auth --role both --verify
systemctl status ea-private-provisioner ea-engine-enrollment.timer ea-bot-session-controller.timer ea-execution-gates --no-pager
systemctl status ea-engine-worker@jm-client-demo ea-engine-standby@jm-client-demo ea-account-readonly@jm-client-demo ea-copy-engine --no-pager
journalctl -u ea-bot-session-controller -u ea-copy-engine -n 30 --no-pager
python3 /root/ea-demo-acceptance/operator.py status
python3 /root/ea-demo-acceptance/operator.py observer-status
```

Protected operator helper uses existing owner cookies and actual official API endpoints; it does not place source orders. Never print its cookie files, package token or backend-runtime.json. Do not sign in again while verification passes.

Root controller: /opt/ea-cloud/releases/owner-lifecycle-c56e5ac. Enrollment: /opt/ea-cloud/releases/enrollment-contention-c56e5ac. Worker: /opt/ea-cloud/releases/worker-private-errors-0aedbcf. Mirror publisher: /opt/ea-cloud/releases/stop-attestation-40a4c7c. Selected pair read-only APIs: /opt/ea-cloud/releases/readonly-gold-d1b5194. Dormant copier: /opt/ea-cloud/releases/copier-readiness-e11c4cd. Guard: /opt/ea-cloud/releases/demo-stop-deadline-82d404d/demo-stop-restoration.py.

The copier's40-private-ca.conf mounts backend-runtime.json, engine token, permit and postgres-ca.pem as credentials. backend-runtime.json retains original DB/session values with only sslrootcert redirected to /run/credentials/ea-copy-engine.service/postgres-ca.pem. Never broaden directory ACLs or disable TLS verification to repair it.50-readiness.conf pins the notify-capable bundle. Root owner lifecycle uses zzzz-diagnostics.conf; enrollment uses zzz-owner-contention.conf.90-authorized-demo.conf under /run currently sets execution0; base unit also defaults0 after reboot.

Only after a newly authorized window and fresh preflight, use the existing policy helper and arm the immutable guard for the remaining signed lifetime. Preserve existing original owner sessions. Never independently renew the HMAC approval or copier permit. Enable Render management0 through the existing environment MERGE mechanism, preserving all other keys. Restoration must return management1 and root execution0, stop the owned SDK session through engine-controller, disable the test source through the normal endpoint, restore both latches and verify stopped status.

For immediate safety recovery:

```bash
python3 /opt/ea-cloud/releases/demo-stop-deadline-82d404d/demo-stop-restoration.py --restore
python3 /root/ea-demo-acceptance/operator.py stop
systemctl stop ea-bot-session-controller.timer ea-bot-session-controller.service ea-copy-engine.service
EA_ENGINE_DATABASE_CONFIG=/etc/ea-cloud/production-compatibility/active.json /opt/ea-cloud/infra/linux/.venv/bin/python /opt/ea-cloud/releases/owner-lifecycle-c56e5ac/infra/provisioning/engine-controller.py stop --alias jm-client-demo
```

Quiesce the controller service before a manual controller handover to avoid racing a claimed command. Preserve journals, SDK epochs, authorization history and account directories. Do not remove stop attestation to get capability proof. Do not roll back to the pre-notify copier while calling process start readiness evidence. For code rollback, retain management1/execution0 and both stops; restore the previous immutable pins only during stopped maintenance. No schema rollback, migrations, database restoration or credential rotation is required.

Evidence: /var/lib/ea-cloud/validation/authorized-demo-live-sdk-capability-20261201.json, demo-acceptance-restrictions-restored-20261201.json, empty-sdk-hold-review-20261201.json, copier-notify-failure-gate-20261201.json and associated focused test logs. Actual entry/SLTP/full-close/Stop-non-copy acceptance remains unverified and must be reported as such.

## Subsequent authorization received; market gate held

The actual owner authorized a new3600-second window with unchanged accounts/risk/permissions and owner-operated entries. Both protected sessions and the current licence pair were reverified without credentials. Fresh broker snapshots at2026-12-01T22:19Z show both demo accounts empty, journals empty/no SDK holds, exact XAUUSD.m contracts valid, and source observer healthy. Gold ticks on BOTH accounts were not advancing and were1322–1379seconds stale after broker-clock correction. Resource observation:529MiB RAM available,1.9GiB disk,1MiB swap free. No new HMAC approval or copier permit was issued, no stop retired and the new window clock has NOT started.

Current preflight blocker is the gold session break. Published JustMarkets XAUUSD specifications list a midweek01:00 server reopening; measured broker time isUTC+2, suggesting01:00SAST on2December. The live symbol feed, not this estimate, must pass. Source: https://justmarkets.com/markets/commodities/xauusd . Reuse the recorded authorization after the feed resumes; do not ask for another owner sign-in/consent unless genuinely expired or scope changes.

At the next tradable session, first run the protected non-trading probe:

```bash
python3 /root/ea-demo-acceptance/preflight.py
```

Proceed only when market_preflight_passed=true, inventories remain empty and source heartbeat/owner sessions/resources remain valid. Never replace a stale gold quote with an EURUSD quote or enlarge quote-age tolerance to bypass the market gate. Evidence: /var/lib/ea-cloud/validation/renewed-demo-preflight-20261202.json.

## BTC symbol change and active first-trade checkpoint

Owner explicitly approved BTCUSD instead of gold, with unchanged sizing/risk/duration. Both broker SDKs discovered the unique BTCUSD.m contract: contract size1, tick size0.01, minimum/step0.01, trade mode4, advancing fresh quotes. Both inventories and all execution journals were empty. The owner-approved disabled policy was changed only in allowed_sources/symbol_map. An offline empty-ledger binding review preserved account identity, SDK epoch/highwater and ALL prior authorization rows; old binding witness was archived privately. No journal was replaced or reset.

A real race caused a false stop: mirrored_stop_active sampled time BEFORE reading a concurrent root publication, making a newer valid file look future-dated. Commit495cffa samples time after the read, preserving explicit clock-reversal and3-second expiry gates. Seven gate tests passed and80 actual Wine gate reads completed with0 false stops. Empty initialization-only holds were reviewed with both stops asserted and broker inventories/journals empty; history and epochs retained. Worker pin: /opt/ea-cloud/releases/worker-mirror-clock-495cffa.

Master status verification did not refresh its actual verification timestamp and would reject a still-connected source after24hours. PR170/51958ea refreshes only exact owner/login/server/mode/broker verification freshness AFTER actual credential-bound proof, through the existing authenticated status workflow. No identity, password, licence, selection or UI changes. Production API build passed and actual authenticated source activation succeeded.

Current verified state: SDK worker and notify-ready copier active, source copyEnabled=true, normal application trading-controls reports botRunning=true and executionSession.active with fresh heartbeat. First manual source entry prompted: BTCUSD.m0.01 on demo master***794; await owner ticket/direction before advancing to modification/closure steps. Financial copy/SLTP/closure/Stop acceptance is STILL UNVERIFIED until actual broker evidence is recorded. Window expires2026-12-01T23:26:59Z /2December01:26:59SAST; do NOT renew automatically.

Protected /root/ea-demo-acceptance/observe-test.py reads only authenticated source events and real follower snapshots, filtering BTCUSD.m; it submits no orders. Latest evidence is /var/lib/ea-cloud/validation/btc-acceptance-latest-20261202.json. Source/follower were empty at22:40Z. Do not fabricate a test fill or place source entries for the owner.

The original restoration guard is armed. A second calendar cleanup unit ea-btc-owner-cleanup-<issued epoch> additionally sets root execution0, sends normal client Stop, quiesces the controller before owned SDK handover, restores standby and disables the test source at the same signed expiry. It does NOT place or close financial orders and refuses a different/newer approval. Render management1 must still be restored through the connected Render environment MERGE operation when the engineer ends testing. Do not claim external environment restoration from the local timer alone. Only explicitly identified test-created exposure may be cleaned up within the authorized session; no blanket close-all.

## Actual first BTC trade failure and expired-window checkpoint (2 December)

The owner opened master***794 BTCUSD.m SELL0.01, position2788906017. No follower fill was verified. Initially only the captured DEAL arrived; copying uses absolute SNAPSHOT observations. An unchanged-state outbox reached256 messages and starved heartbeat delivery. The original outbox was privately archived. With source observation stopped and broker/journals reconciled, financially identical queued snapshots were compacted retaining original IDs and the latest original absolute snapshot. Native observer transport now uses bounded10s HTTPS requests, ordinary JSON headers, heartbeat priority every10s and unchanged-snapshot suppression20s (changes immediate). The exact official WebRequest allowlist was corrected without enabling master trading. Generated source compiled with zero errors/warnings; native snapshots subsequently reached the backend. PR171/ed3477bb is live on Render. Eight generated-package tests pass. No UI, ownership or licence changes.

Once delivered, the first follower dispatch failed BEFORE order_send: the actual Windows SDK returned None/-2 Invalid comment argument for the31-character comment. Journal id1 and allocation history were retained. Exact broker positions/orders and48-hour history (including broker clock offset) showed no matching execution. The mapping is now audited verified_not_submitted, allocation confirmed0; no epoch/history reset. Commit01fe341 uses22-character URL-safe Base64 comments preserving every bit of the original112-bit operation nonce for market and pending requests; legacy comment validation remains accepted. Inactive worker pin is worker-comment-01fe341. Forty focused adapter tests pass, including nonce roundtrip/length. A second actual native nontransactional order_check with the exact replacement comment returned0/Done; the original still returns-2. Neither diagnostic calls order_send. Evidence: btc-compact-comment-broker-check-20261202.json.

The grant expired overnight. It was NOT renewed. Automatic deadline cleanup restored both original global stops, normal client Stop, source copy disable, root execution0 and follower read-only standby. The SDK worker and copier are inactive. Render management-only1 restoration deployed, then PR171 deployed live. Normal authenticated client status persists botRunning=false/copyingRequested=false/state=stopped. Protected mentor/client sessions remain retained; pending authorization now explicitly expired/renewal_required.

At09:27Z both broker identities remained verified demo; follower positions/orders0; source positions1/orders0; both algorithmic trading off. The source's existing position has not been closed outside the expired grant. Source last heartbeat subsequently observed04:04Z, so require a fresh observer heartbeat and native snapshots before another activation; service-active alone is insufficient. Resource observation:1.7GiB disk free(98% used),515MiB RAM available,2MiB swap free. Recheck physical headroom before activation; no arbitrary account count restriction.

Remaining acceptance is blocked by a new explicit bounded owner authorization, fresh resources/session/observer/risk checks and reconciliation of the existing source position. Do not ask the owner to place another source entry yet. Keep0.01lot, max0.02 exposure/two positions/DD1%, BTCUSD.m mapping and no live-money execution. Broker-backed copying, SL/TP propagation, full closure and Stop-prevents-copying remain UNVERIFIED. No cleanup closed any position, and no success is inferred from order_check or HTTP health.

Follow-up recovery at09:34Z: terminal logs proved WebRequest4014 and the actual Options dialog had an empty URL list after overnight terminal restarts. Restored ONLY https://eacloudhoster.online using the existing Expert Advisors allowlist, keeping algorithmic trading and DLL imports off. Fresh native heartbeats resumed; backend historyHealthy=true/inventoryCount1 and backlog decreased256→232 without discarding any additional observations. Nonfinancial recovery monitor continues recording backlog drain to btc-source-recovery-monitor-20261202.json. Require a fresh heartbeat and drained backlog before activation. Persistence of this allowlist over another terminal restart has NOT been verified. MetaQuotes documents that custom startup configuration files are read-only and GUI changes are not written back to that custom file: https://www.metatrader5.com/en/terminal/help/start_advanced/start . Do not claim reboot recovery for this permission based on a service-active check.

Both retained authenticated sessions and the original licence pair were reverified through ea-cloud-owner-auth --role both --verify. No sign-in was repeated. Local protected operator now refuses start/observer activation before making an HTTP request when pending authorization is expired or renewal_required; ordinary Stop/status operations remain available. This additional local refusal does not replace backend signature/ownership/risk checks.
