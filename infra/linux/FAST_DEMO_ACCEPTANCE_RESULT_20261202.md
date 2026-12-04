# EA Cloud bounded demo acceptance — 2026-12-02

Owner-authorized accounts: source ***794, follower ***588; BTCUSD.m, fixed 0.01 lot, maximum 0.02 exposure, two open trades, daily drawdown 1%. Original signed window 20:03:11.881–21:03:11.881 UTC. Two sequential owner-placed BUYs consumed; window retired early after closure. No live execution authorized or performed. Operator issued no source entries and cleanup closed no unrelated positions.

| Operation | Complete broker confirmation | Result |
|---|---:|---|
| First BUY | 15.564s (fill 15.412s) | Copied; misses 15s target |
| First SL/TP | 10.601s from source snapshot | Exact 59293.29/60872.88 verified; snapshot precision 1s |
| First full closure | 10.478s (fill 10.348s) | Pass |
| Second BUY | 17.846s (fill 17.580s) | Copied; misses 15s target |
| Controlled copier recovery | 12.733s to notification listener | Automatic restart; unchanged SDK PID/grant and permit, one follower position |
| Second full closure | 13.482s (fill 13.256s) | Pass |
| Final application Stop | SDK manually stopped after database rejection | Automatic Stop acceptance failed; repair requires live retest |

Second source position 2805896431, follower 1095050475, entry deal 634258579, exit deal 634262226. Both execution receipts acknowledged with broker retcode 10009. First source 2805565692, follower 1095013326. Broker timestamps have verified +7200-second offsets; receipt timestamps are UTC.

## Actual defect and corrections

Four persistent warm database connections plus LISTEN exhausted Aiven capacity. Lowering only the minimum did not solve this: the pool regrew and PostgreSQL 53300 prevented controller watch/poll and Stop handling. Aiven reports 20 total connections and three superuser-reserved slots. The hosted API's default pool remains ten.

PR177 (merge d48f58ed50f3d58ab4e78fa97c2988d4c155031b) sets an execution-only maximum of three connections including LISTEN and a serial controller maximum of one. It warms two connections before copier readiness. Concurrent work queues within that resource budget; this imposes no account-count restriction. Root controller commit 8f1e7b4 handles queued Stop before watch/readiness checks and shuts down all selected owned SDK processes before enrollment bookkeeping. Diagnostics retain sanitized error types/frames.

38 focused tests and TypeScript validation passed. An actual read-only Aiven check issued 12 concurrent requests alongside controller watch/poll: peak three consumer connections, no rejected reads or commands. This verifies connection budgeting, not broker latency or a repaired live Stop.

## Deployment and safety state

VPS copier release: `/opt/ea-cloud/releases/copier-budget-20261202/dist/lib/standalone-copy-engine.mjs` (dormant).
Root controller: `/opt/ea-cloud/releases/controller-recovery-980da5b/infra/provisioning/bot-session-controller.py`; its stream helper rebuilt with max1.
Controller execution gate zero; Render EA_MT5_MANAGEMENT_ONLY=1; source sharing false. Current owner execution approval and copier permit retired. Both original global stop latches restored. SDK/copier inactive, native read-only standby active; both terminals report algorithmic trading disabled. Both accounts have zero positions and zero pending orders; journal holds/pending intents/pending allocations zero. Successful owner sessions preserved.

Final Stop API acknowledgement 20:44:23.607831 UTC; direct SDK shutdown at20:44:48 UTC; persistent application Stopped at20:45:09.370966 UTC. Do not report this as successful automatic Stop.

Evidence: `/var/lib/ea-cloud/validation/fast-demo-{first-entry,first-sltp,first-closure,second-entry,second-closure}-proof-20261202.json`, `fast-demo-copier-recovery-20261202.json`, `fast-demo-database-capacity-20261202.json`, `fast-demo-database-budget-verification-20261202.json`, `fast-demo-final-flat-preflight-20261202.json`. Detailed checkpoint: `FAST_DEMO_ACCEPTANCE_CHECKPOINT_20261202.json`.

## Safe monitoring and rollback

```sh
systemctl is-active ea-copy-engine ea-engine-worker@jm-client-demo ea-engine-standby@jm-client-demo
journalctl -u ea-bot-session-controller -u ea-copy-engine --since '10 minutes ago' --no-pager
python3 /root/ea-demo-acceptance/operator.py status
python3 /root/ea-demo-acceptance/operator.py observer-status
free -m
df -h /
```

Preserve stops and gate zero during rollback. Stop SDK/copier first. Controller source rollback is available through Git history; copy the reviewed previous file to its pinned release and retain the compatible helper. Copier release path is selected in `/etc/systemd/system/ea-copy-engine.service.d/70-event-driven-recovery.conf`; change only while inactive, then `systemctl daemon-reload`. Do not restart execution or restore retired permits as rollback. App rollback uses Render's previous deployed commit with EA_MT5_MANAGEMENT_ONLY=1 retained. Do not rollback the connection budget into active execution.

## Remaining acceptance

Entry latency still misses15s and ideal1–5s. Diagnose remaining query/gateway/SDK latency offline before requesting more trades. Repaired automatic Stop requires a fresh explicit bounded demo window; this window is retired and no more entries are authorized. Broker partial closure stays deferred because0.01 is the broker minimum; no lot increase authorized. SELL and multiple followers were not tested here. Optional PC Sender remains deferred. VPS after Stop: ~1.19GiB RAM available, swap2GiB full, disk1.7GiB free; avoid heavy builds during broker tests. No production-readiness claim.
