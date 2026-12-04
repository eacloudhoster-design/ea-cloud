# EA Cloud engine continuation — 2 December 2026

Official application: https://eacloudhoster.online. This is an engineering and nonfinancial verification checkpoint, NOT successful broker-copy acceptance. No financial order was submitted during this continuation. The prior signed execution window remains expired; both global stops, deployment management mode and authenticated client Stop remain in effect.

## Deployed work

Application PR172, merge46568cd0d5ae542b12754224fe08e8e8efde8b35, resolves recipients through an existing valid licence when their cached mentor ID is null, and revalidates the current authoritative licence immediately before dispatch. Explicit other-mentor assignments, invalid licences and changed allocation ownership still fail closed. No client/mentor/licence records were rewritten. It also wakes source transmission after successful enqueue into an empty healthy outbox, preserves failure backoff, records queue/processing/backend receipt timings in existing execution receipts, and makes follower concurrency configurable (default4, scheduling only; no enrolment count limit).

PR173, mergebcf0ae6683f07c6ece906de4f3bb299bf8743ca5, clears in-memory observer arrays before durable recovery and deduplicates historical position/pending identifiers. The actual source had four saved copies of position2788906017 after chart reinitialization; normal recovery now maintains one. Cursors, global revision counters, event IDs and journals were retained. Original source state/outbox files were privately archived. Unchanged pending snapshots are suppressed for20seconds; changes remain immediate. Both PRs are live on Render; UI/design unchanged.

VPS commit92bf19b replaces permanently non-executing Wine standbys with a native Linux denied-only endpoint. Windows MT5 SDK execution remains in Wine. All7 standbys passed authenticated liveness, unauthenticated401 and broker-route503 checks. Actual child loss and automatic systemd recovery passed. Commit48b6e25 makes unexpected clean child exits fail nonzero, so Restart=on-failure actually recovers them; intentional systemd Stop remains clean. Existing broker terminals were retained during standby rollout.

Source network recovery is committed in f92e233/302cd9c/f46066c. The actual MT5 custom startup loses the approved WebRequest URL on restart. A separate account-owned, hardened oneshot restores ONLY https://eacloudhoster.online through the normal MT5 Options controls. It checks the bound terminal executable and exact login, original fresh mentor binding and disabled source trading/DLL permissions. It imports no broker SDK, receives no broker password and never grants execution. A dedicated credentials namespace avoids the terminal post-start metadata read failure without widening ACLs. It is wired automatically after verified dynamic mentor enrollment, follows source restarts and has bounded retry. The real restart proof recovered the missing URL automatically after51.285seconds, including one safe refusal/retry. Both source algorithmic trading and DLL imports stayed off; position/state remained intact. This is cold source transport recovery, not a broker-copy restart test. Unsupported terminal language/control changes fail closed and require inspection.

Unused credential-free transport lab services were stopped. Rebuildable apt cache and five inactive November PostgreSQL validation clusters under /tmp were removed after confirming no PostgreSQL process, postmaster PID or open files. Temporary cluster cleanup recovered206,668,807bytes. Production Aiven, official recovery backups, account prefixes, credentials and customer data were preserved. Available RAM improved from687MiB to approximately1.1–1.3GiB after verification workloads exit. Disk remains about1.9GiB free; swap can remain mostly allocated, although the final short sample showed no active swap-in/out. The2-core/4GiB host still imposes physical capacity constraints; no software account quota was added. Cold account admission remains subject to actual storage/memory availability.

## Evidence and limits

- Live native source capture after repair:9 existing BTCUSD.m SNAPSHOT observations, median833ms, maximum1320ms from broker timestamp to backend receipt, correcting measured7200-second broker offset. Timestamp resolution is1second. This excludes broker order execution and does not prove the15-second fill target.
- Isolated actual backend/SQL/HTTP-to-five-synthetic-workers test passed: licence fallback, mentor isolation, broker symbol/lot mapping, SL/TP, partial/full reductions, retries, disconnect, restart replay, uncertainty fencing and concurrent retry. It is explicitly simulation, not broker acceptance. Full report is copier-e2e-isolated-20261202.log.
-10 observer/timing tests, standalone queue-order/drain/receiving-account tests,3 partial-cap simulations,3 source permission/binding tests and7 enrollment tests passed. API typecheck/build passed. Actual generated MQL compiled with0errors/0warnings. These were focused checks, not a repeat of the entire historical suite.
- Post-recovery live SDK checks: both original accounts verified DEMO with advancing BTCUSD.m quotes; follower***588 has0positions/0pending orders; source***794 has1position/0pending orders; algorithmic trading off on both; no SDK hold. The one original attempted dispatch remains audited verified_not_submitted; journal/authorization history retained.
- Actual original comment rejection and compact replacement check remain broker/SDK-confirmed preflight evidence only: original31-character comment returnsSDK-2, exact22-character replacement returnsorder_check0/Done. No follower fill has been verified.
- Normal authenticated client controls persist copyingRequested=false, botRunning=false, executionSession.state=stopped. Both retained sessions were used successfully. No credential re-entry requested.

Evidence directory: /var/lib/ea-cloud/validation. Specific files: native-standby-rollout-20261202.json, native-standby-recovery-20261202.json, source-automatic-url-recovery-20261202.json, source-capture-latency-final-20261202.json, post-recovery-broker-preflight-20261202.json, licensed-mentor-account-inventory-20261202.json, obsolete-cluster-cleanup-20261202.json and new-copier-expiry-gate-20261202.json. Private authentication, raw state archives and terminal configurations remain outside Git.

## Activation blockers and one consolidated owner request

The interactive request is pending; a preselected answer is NOT authorization. Required: a fresh explicit3600-second demo window for original owners794→588, maximum2 OWNER-entered BUY/SELL source entries, BTCUSD.m, allocation100%, exposure0.02lots, max2positions, DD1%, SL/TP/full closures, monitored temporary stop retirement/restoration and test-only cleanup. Existing source position2788906017 must first be closed by its actual owner so both inventories start flat. Do not bypass the existing start-flat gate or retroactively copy it. Do not place another source entry before actual SDK/copier readiness is acknowledged.

At the retained0.01lot cap and0.01minimum/step, broker-backed partial closure is impossible. Owner must either retain0.01 and defer that financial acceptance check, or explicitly approve a dedicated0.02lot source/follower test (fixed/max0.02, gross exposure still0.02, one position at a time), permitting partial close0.01. No risk increase has been applied.

Only follower588 is currently connected under a matching valid original mentor licence. A second actual follower test requires another genuinely owned/authorized demo account, already licensed to the same mentor and connected through the normal client app. No unrelated client licence or account may be reassigned.

The optional PC Sender release and its dual-transport contention acceptance remain gated on the user's requested prerequisite: successful authorized cloud copying first. Existing account-observer packages already use the common backend, but do not claim simultaneous PC/cloud operation safe or complete merely because a package compiles. Separate robots for the same source are activation-fenced; same-package dual-host contention still needs explicit acceptance work in that phase.

## Operations and rollback

Nonfinancial checks (no credentials in chat):

```bash
sudo /usr/local/sbin/ea-cloud-owner-auth --role both --verify
sudo python3 /root/ea-demo-acceptance/preflight.py
sudo python3 /root/ea-demo-acceptance/operator.py status
sudo systemctl status 'ea-engine-standby@*.service' --no-pager
sudo systemctl status ea-source-observer-url@ss-bc3fce5a82f10114ec --no-pager
sudo systemctl reload ea-source-observer-url@ss-bc3fce5a82f10114ec
```

The last command restores only approved read-only network configuration using current original-owner metadata; it does not authorize trading. Inspect the private account home/source-webrequest-status.json and journalctl -u ea-source-observer-url@<alias>. Normal account connection/enrollment installs this service automatically for verified dynamic mentor sources. Clients continue to use existing app Connect/Start/Stop controls after authorization; no new form or manual database edit is required.

Current pins: native-standby-48b6e25; worker-supervision-48b6e25; copier-licensed-latency-46568cd; source-enrollment-f46066c. SDK worker and copier are intentionally inactive. Inspect exact ExecStart using systemctl show before altering any pin.

Immediate emergency restoration:

```bash
sudo python3 /opt/ea-cloud/releases/demo-stop-deadline-82d404d/demo-stop-restoration.py --restore
sudo python3 /root/ea-demo-acceptance/operator.py stop
sudo systemctl stop ea-copy-engine
```

Never clear stops or renew permits as part of diagnostics. Source disconnection/Stop does not imply closing existing positions. Cleanup may touch only identified test-created exposure within explicit unexpired permission.

Rollback application code by reverting PR172/173 through GitHub and the normal Render deployment, retaining management mode1. To revert VPS code pins while execution remains stopped, remove only the new override files:

```bash
sudo rm /etc/systemd/system/ea-engine-standby@.service.d/zzzz-native-standby.conf
sudo rm /etc/systemd/system/ea-engine-worker@.service.d/zzzzz-engine-supervision.conf
sudo rm /etc/systemd/system/ea-copy-engine.service.d/60-licensed-latency.conf
sudo rm /etc/systemd/system/ea-engine-enrollment.service.d/zzzz-source-recovery.conf
sudo systemctl daemon-reload
```

Restart only non-executing standby instances as necessary; reverting native standby increases RAM/swap pressure. Do not start SDK workers/copier, delete journals or alter owner bindings during rollback. To disable source URL automation, stop its specific oneshot and remove its specific60-source-observer-url.conf only after reverting the enrollment pin; otherwise enrollment legitimately reinstalls it. This removes recovery and does not create execution permission. Old releases and original configuration remain available. Temporary validation clusters are reproducible test copies, not rollback databases.

## Renewed owner window, 11:35 UTC continuation

The actual owner renewed3600seconds for794→588 under retained risks; recorded in the protected pending input. Both protected sessions and current licence relationship reverified without login. Window is NOT signed/started yet: source still has the original position and must be closed by its owner for the existing start-flat gate. Follower empty; both verified demo; BTCUSD.m fresh;1.2GiB RAM/1.9GiB disk available. Render execution-capable profile0 is now deployed, while root execution0, both stops, expired prior signatures and source copy disable remain protective. No new financial order or authorization grant was issued. Do not delay single-follower acceptance for another account. Retain0.01 fixed/max; broker partial close requires separate0.02lot approval because the volume grid is0.01.

Prepared worker override worker-acceptance-clock fixes diagnostic history retrieval to cover both UTC and measured broker-clock windows and preserve real broker millisecond fields when supplied.41 adapter checks,18 observer-sync checks and the targeted union-window regression pass. Commit64c30bd/2a9f207/7f7bc67 also persist UTC broker-receipt observation time. The protected observer now correlates source DEAL timestamp, exact journal allocation/receipt/deal and native follower history, reporting broker-fill and full confirmation latency independently. No made-up precision or broker-fill success is inferred.

Immediate owner action already requested: close master position2788906017 manually, leave both positions/pending orders empty, and do not place a new entry until actual SDK/copier/source readiness is acknowledged. Once flat is independently verified, issue the newly authorized bounded grant, arm restoration, configure only approved follower permissions and proceed through the normal authenticated Start workflow. PC Sender work remains next after actual cloud copying succeeds.

## Signed window outcome and final handover repairs

The owner closed the original master position; both actual demo inventories were independently flat. Genuine sessions/licence and fresh BTCUSD.m quotes passed. The signed window ran12:59:34.851–13:59:34.851UTC. First Start was correctly blocked because enabling terminal trading BEFORE the strict read-only ownership export invalidated that export. The new automatic handover keeps the terminal read-only for fresh ownership proof, issues the existing signed account grant, quiesces the SDK reader, applies only the authorized follower algorithmic/Python permissions, then starts the SDK worker. Permission setup validates both the account execution grant and mode/owner/risk-bound approval, including expiry. Tests cover ordering and denial for expired, unsigned, read-only or mismatched owner frames.

The bot command consumer uses PrivateTmp. Its native Wine permission step must reach the existing dedicated terminal, so this bounded, grant-checked step now runs in its own hardened transient service without changing the consumer sandbox. DLL permission is preserved. Stop retains the existing disabled-config terminal restart and read-only/standby restoration. Commits b917223/b7cd817; current pin controller-handover-b7cd817. SDK diagnostic history now covers UTC/broker clock ranges, exposes genuine millisecond fields where supplied, and journals UTC receipt observation time for end-to-end measurement; worker-clock-7f7bc67. No historical journal, epoch, key or binding was reset.

Actual authenticated worker capability returned execution_enabled=true, simulation=false, account_mode=demo, emergency_stop_active=false and journal_holds0. Copier readiness was recorded at13:11:28UTC after database startup reconciliation. This proves real SDK/session startup, NOT a fill. Source copying had not yet been enabled and no owner source entry was requested/placed when the subsequent continuation arrived at14:23UTC, after the immutable expiry. No automatic renewal was issued. Deadline cleanup had already returned all recorded steps0, restored both original stop hashes, stopped SDK/copier, disabled the test source and restored read-only standby. Both actual brokers are flat and the journal still contains only the single original reviewed not-submitted mapping. Durable source queue has no pending/executing rows; previous outcomes were preserved.

PR174/57cc8c1e2da1f752a7bc3bdfc8e991326318178c is live. Trading-controls previously read settings and runtime separately; a Start/Stop transaction between those reads could yield a torn response. They now come from one database snapshot, preserving types, password omission and all freshness/activation checks. The isolated requested/active/stopped snapshot test, API typecheck and build passed. This is a correctness repair; actual refreshed active UI acceptance remains unverified until the next signed test. Render management1 is restored; API reportsStopped and both latches remain intact.

A single interactive request for a fresh3600second window under the SAME0.01 limits is pending. Both owner sessions and the flat baseline are preserved: no repeated login or closure is needed. Do not infer authorization from the default selection or the word continue. Do not sign a new grant until a genuine response authorizes it. Then require actual receiving SDK/copier readiness, normal mentor source enablement and a fresh consistent client status before promptly requesting the first owner-operated demo trade. Do not defer single-follower proof for another account. No broker order or broker-confirmed trade-copy success has been recorded. PC Sender implementation remains after that prerequisite.

Evidence: renewed-window-outcome-20261202.json, btc-window-deadline-cleanup-20261202.json, expired-window-flat-reconciliation-20261202.json, broker-clock-snapshot-tests-20261202.log, receipt-latency-observer-tests-20261202.log, permission-handover-tests-20261202.log and bot-controls-snapshot-tests-20261202.log. Private original sessions, activation helper input and native configuration remain outside Git.
