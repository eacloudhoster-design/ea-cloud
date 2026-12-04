# EA Cloud execution optimization checkpoint — 2026-12-02

Official application: https://eacloudhoster.online. Preserve the successful broker architecture and original evidence in FAST_DEMO_ACCEPTANCE_CHECKPOINT_20261202.json. No new financial request was submitted in this optimization session. Accounts, licences, ownership and application design were not changed. All acceptance-window approvals remain retired; emergency stops and management-only restrictions remain active.

## Deployed changes

PR178 is merged at673741d5cb3caa0b0023b14b33b55dee848a36e4; Render deployment dep-dc88uarrjlhs73egfd80 is live. Batch receiving settings/inventory across eligible clients instead of two serial queries per client. Explicit inventory disconnects or a different owner still override stale legacy connected flags. Join authenticated event/robot/mentor/EA context in one query. Parallelize independent source verification, licence, position and allocation reads. Preserve fresh ownership/licence validation immediately before dispatch. Queued controls discard failed transaction checkouts, including failed BEGIN/ROLLBACK.

Retain all three capped copier connections, including LISTEN. Root Stop has an independent warm one-connection consumer that cannot Start/provision. The Start/watch consumer also retains one connection instead of repeatedly spawning Node and TLS sessions. Both use the existing authenticated command queue and claim rules. Shared nonblocking per-command OS locks prevent duplicate handling of a claimed command; stale claimed jobs are reread before SDK shutdown, and process death releases the lock immediately. Owned SDK units stop before potentially slow enrollment bookkeeping. Peer sessions/permits are retained.

The real Windows adapter keeps its existing lease-bound SDK session between requests. Every request still validates authorization expiry, clock fence, journal holds, exact account/mode and exact terminal paths. A disconnected but still-identical terminal can reconnect under the same grant. Changed identities never get adopted. Expiry/identity failure closes IPC; worker process cleanup always calls actual SDK shutdown. No Linux-native MT5 API assumption or new authorization is introduced.

## Measured evidence

| Check | Result | Scope |
|---|---|---|
| Warm database RTT |291–293ms; database/VPS midpoint offset1–2ms with~146ms uncertainty|Real Aiven read-only query|
| Cold DB connection/query |2134ms|Real Aiven read-only sample|
| Read critical-path baseline |4419ms /19 DB requests|Injected291ms RTT; synthetic broker transport|
| Optimized read critical path |2967ms /16 DB requests;1452ms saved|Same model; excludes ingress, gateway, SDK and broker|
| Multi-client routing |64 clients,128 sessions,2 mentors;123 eligible accounts dispatched; peak parallel4;4916ms measured run|Simulation, no broker orders|
| Five-worker regression |Mapping, replay, lost ACK, crash, reconnect, closure, SL/TP, sizing and isolation passed; warm p95~235ms|Five isolated synthetic HTTP/process workers|
| Authenticated deployed Stop under read load |4553ms request-to-ACK,8489ms request-to-observed persistent Stopped|Existing actual owner session, SDK already inactive; NOT active-SDK Stop proof|
| Concurrent live read budget |12 requests, peak3 test connections; controller watch/poll succeeded|Real Aiven read-only, no rejected connections|
| Shared command handling |Exactly one stopped transition after deployed lock fix|Real authenticated Stop, SDK inactive|
| Windows SQLite FULL commit |DELETE mean2.99ms /p95 3.72ms; WAL mean0.84ms|Temporary synthetic databases; production journal format unchanged|
| Existing read-only SDK snapshot |45ms,21ms,24ms; demo/flat/Algo off verified|Actual existing read-only adapter; not execution-adapter timing|

146 focused tests passed:19 Node units, five-worker regression1, scalability1, RTT comparison1, root controller32, real-adapter offline46, worker HTTP12, position journal18, gateway16. TypeScript and deployed Python/Node syntax checks passed. The SDK tests inject an offline SDK; they do not establish broker execution.

Original broker opening results15.564s/17.846s remain the latest actual opening measurements. The optimization does not yet prove consistently<15s or ideal<5s. Earlier full closures10.478s/13.482s and SL/TP10.601s remain preserved.

## Stage timing correlation

Correlate logs by signalId/clientId and authenticated ingestion signalId. Timings contain numbers/static stage names, not credentials or SQL:

1. `[Observer] authenticated ingestion and commit timing`: ingress handler elapsed and commit completion.
2. `[SignalWorker] claim and load timings`: durable queue claim and signal load.
3. `[CopyEngine] signal processing complete`: queueBeforeRunMs and mentor/subscriber/symbol, receiving-registry and batched account metadata spans.
4. Per-follower receipt timing: idempotency, settings/risk, source receipt context, licence/source/position/allocation, fresh owner licence, gateway capabilities and sync HTTP spans. Existing queueMs is a legacy pre-dispatch metric containing routing/authorization; it is not pure queue residence. Concurrent spans overlap and must not be summed as sequential wall time.
5. Sanitized workerRequestMs/gatewayWorkerRoundTripMs separate worker handling from loopback transit.
6. Native SDK journal receipts preserve initialization, broker order_check, order_send and post-receipt verification milliseconds, plus broker_receipt_observed_at_ms. Native broker deal timestamps provide fill evidence. Use verified per-account broker clock offsets; never assume one timezone for every broker. Snapshot timestamps have one-second precision.

Historical sub-stages absent from old logs cannot be reconstructed exactly. The next authorized test must use this new instrumentation rather than label old aggregate times as exact phases.

## Shared database budget

Aiven max20, superuser-reserved3 =>17 ordinary slots. Hosted API max4 per instance; cap covers8 during a two-instance rolling deploy. Management1; Start/watch1; Stop-only1; copier3 including LISTEN; scheduler1. Normal upper bound11, rolling upper bound15, leaving2 ordinary slots during rollout. These are process resource budgets, not account-count limits. Recalculate before changing replicas/pools or adding DB consumers. See DATABASE_CONNECTION_BUDGET_20261202.json. Blueprint omission preserves service-level EA_DB_CONNECTION_MAX=4; do not remove it during rollback.

Management uses an immutable release derived from the accepted application. Only its DB factory max10->max1 and application_name changed; DATABASE_BUDGET_PATCH.json records hashes. No schema or account-data changes. API currently reports account VERIFIED_DEMO_READ_ONLY, flat, and bot Stopped.

## Runtime paths and recovery

Copier: /opt/ea-cloud/releases/copier-profiled-20261202/dist/lib/standalone-copy-engine.mjs (dormant).
SDK: /opt/ea-cloud/releases/worker-session-reuse-20261202 (dormant execution template; existing connected terminals untouched).
Gateway: /opt/ea-cloud/releases/gateway-timing-20261202/vps-mt5-service.
Management: /opt/ea-cloud/releases/management-db-budget-20261202.
Controllers: /opt/ea-cloud/releases/controller-recovery-980da5b; persistent start/watch and independent stop-only units.

```sh
systemctl is-active ea-engine-gateway ea-engine-management ea-bot-session-controller ea-bot-stop-controller
systemctl is-active ea-copy-engine ea-engine-worker@jm-client-demo
journalctl -u ea-bot-session-controller -u ea-bot-stop-controller -u ea-copy-engine --since '10 minutes ago' --no-pager
python3 /root/ea-demo-acceptance/operator.py status
python3 /root/ea-demo-acceptance/operator.py engine
node /root/ea-demo-acceptance/database-capacity.cjs
free -m
df -h /
```

Expected now: gateway/management/controllers active; SDK/copier inactive; source sharing disabled; no active copier permit or owner execution approval; both original global stops present. Controller restart retries with the same persisted commands and fresh authority checks. Stop service is enabled after reboot. Existing controller timer also starts the persistent Start/watch unit; a running unit is not started twice. Shared command locks live under/run/ea-bot-commands and disappear on reboot; database command identity remains authoritative.

Roll back only while execution is stopped and stops are present. Repoint copier override70-event-driven-recovery.conf to copier-budget-20261202 (still max3). Remove zzzzzzz-session-reuse.conf from the worker template to restore prior per-account overrides. Remove gateway zz-stage-timing.conf to restore prior working directory and restart gateway. Removing controller zzzzzzzz-persistent-controller.conf restores the existing timer/oneshot behavior; disable the stop-only service only while execution is quiesced. Never restore retired permits, increase the DB pools, or clear stops as rollback. Management rollback must preserve max1 or recalculate the whole budget before use. Render rollback must retain management-only=1 and DB max4.

## Resource limits and next acceptance

VPS:4GiB RAM,~1.07GiB currently available;2GiB swap nearly full;~1.6GiB disk free. Unused simulation-only service8100 stopped/disabled after confirming no gateway reference, active connection or dependent service. No connected MT5 terminal, account, credential, journal, database or recovery backup deleted. Persistent controllers avoid repeated process/TLS startup. Physical multi-terminal capacity is still constrained; the64-client routing simulation is not proof that this VPS can run128 MT5 terminals.

Only remaining owner action: a fresh bounded demo window for master***794 -> follower***588. Reuse protected owner sessions; do not extract cookies or request credentials unless genuinely expired. Proposed scope: two sequential owner-placed0.01 BTCUSD.m BUYs; fixed/max lot0.01, allocation100%, exposure0.02, max2 open, DD1%,3600s beginning only after fresh flat/demo/session/market/resource/symbol preflight. Start, SL/TP, full closure, Stop against active SDK while flat, status refresh, second Start/entry and final safety restoration. Partial-close broker test stays deferred; no lot increase. No source orders will be placed autonomously. Restore restrictions and clean only test-created exposure. Do not generate/activate a new approval before explicit owner authorization.
