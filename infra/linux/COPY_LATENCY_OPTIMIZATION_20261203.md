# Copying latency optimization — 2026-12-03

## Scope and safety

Incremental changes after PR #178; no UI, accounts, licences, ownership, migrations, broker orders or execution approvals changed. PR #179 merges commit 95f886e47a7964b0c5a79b4a3974fc484e2737d7. Python implementation commit 475b79b. Management-only remains enabled. SDK/copier remain stopped, execution approval/permit absent, both emergency-stop files retained. Existing authenticated owner sessions preserved.

## Changes

- Load token owner while obtaining the existing mentor-first lock, then revalidate and lock robot. Combine final source heartbeat and event status writes within the same transaction.
- Insert signal and transaction-scoped notification together. Durable event receipt, same-position order and post-COMMIT wake preserved.
- Return schema-decoded signal rows from the atomic claim; remove reload.
- Combine settings, account-scoped previous execution outcome, symbol and risk-policy reads. Combine source receipt, current position, allocation and fresh source proof in one query. Retain fresh licence/ownership validation before dispatch; no authorization cache.
- Explicit v2 worker proof in fresh authenticated account status removes one worker RPC for updated SDKs. Partial/invalid proofs fail closed. Older workers retain the original validated two-call path.

## Evidence and limits

Latest actual broker results remain opening 11.552s and 12.087s; closure 9.808s; active SDK Stop 6.877s from request and 1.676s after ACK. Previous SL/TP 10.601s was not retested in that window. These predate this optimization; no new broker latency is claimed.

Comparative isolated full handler + atomic claim + follower dispatch model, database RTT 291ms, two query slots, synthetic gateway 300ms:

| Operation | PR178 model | New model | Requests before/after |
|---|---:|---:|---:|
| OPEN | 8.629s | 6.238s | 32 / 22 |
| SL/TP | 8.249s | 5.913s | 31 / 21 |
| CLOSE | 8.250s | 5.936s | 31 / 21 |

At modeled database RTT50ms: OPEN1.456s, SLTP1.336s, CLOSE1.365s. These exclude actual terminal observation, real gateway/network and broker work. They are simulations, not an acceptance result or capacity guarantee.

Measured live source-proof SQL execution 0.068–0.120ms, planning0.187–1.052ms, end-to-end285–347ms. Network distance/round trips dominate this sampled query; another index or CPU alone will not remove them.

64-client/128-owned-session, two-mentor simulation: 123 eligible account dispatches, two DB query slots, peak four parallel dispatches, full test workload3.843s; per-recipient phase maxima1.853s/1.253s. Revoked licences, other owners, Stop and replay checked. At291ms RTT with eight clients/16sessions, eight-recipient phase maximum10.281s from run start. This identifies fanout sensitivity to database latency without opening extra production connections or broker orders.

Tests passed: actual ingestion authentication/replay/atomicity; existing five copier integration scenarios including mapping, SLTP, partial/full closes, crash/replay; comparative OPEN/SLTP/CLOSE model; two multi-client simulations; TypeScript; three focused signal-ordering/policy/external-consumer checks; Python account-dispatch19, adapter46, worker12. Test logs and JSON evidence are under /tmp/ea-*-regression*.log and /var/lib/ea-cloud/validation/*20261203.json.

## Infrastructure

Aiven max20, three reserved =>17 ordinary slots. Existing bounded budgets retained: ordinary steady upper11, rollout15 including scheduler, leaving two spare. Actual read-only snapshot at02:10UTC: seven database sessions including diagnostics/scheduler, no exhaustion. No pool increase required for current two-account acceptance. More clients need measured load tests before changing budgets.

VPS4GiB RAM,2GiB swap essentially full; sampled swap-in/out zero after warmup. Available RAM fluctuated0.6–1.1GiB during isolated tests. Root58GiB,1.8GiB free,97% used. Removed only unused apt package indexes and npm content cache:165,671,083bytes. No terminals, credentials, journals, databases, backups or installed dependencies removed.

For reliable terminal expansion, more RAM and disk headroom are needed; simulation is not evidence of physical MT5 capacity. For a consistent <5s objective, first measure and choose authorized application/copier/database placement with much lower RTT (model uses50ms). No paid upgrade, database move or region migration performed; those require a separate consequential decision. Larger connection pools alone are unsafe on17 ordinary slots.

## Runtime deployment and rollback

Hosted PR179 deploy dep-dc8cupm0tbcc73fdcnqg reached live at2026-12-03T02:11:03Z. Post-deploy original authenticated client read-only status remains Stopped with DEPLOYMENT_EXECUTION_DISABLED. Management-only remains1. Render error-log query after live returned no entries. Authenticated gateway health returned200/status ok: seven standby bindings, four owned bindings, execution_readiness_claimed=false. Unauthenticated health requests correctly return401.

VPS gateway active release: /opt/ea-cloud/releases/gateway-inline-proof-20261203. Dormant worker template: /opt/ea-cloud/releases/worker-inline-proof-20261203. Dormant copier: /opt/ea-cloud/releases/copier-roundtrips-20261203. Previous immutable releases retained.

Inspect without activating:

```sh
systemctl is-active ea-engine-gateway ea-copy-engine ea-engine-worker@jm-client-demo
# Unauthenticated health must return401; do not put router credentials on the command line.
curl --silent --output /dev/null --write-out "%{http_code}\n" http://127.0.0.1:8004/healthz
python3 /root/ea-demo-acceptance/operator.py status
```

Rollback new gateway/SDK overrides without authorizing execution:

```sh
rm /etc/systemd/system/ea-engine-gateway.service.d/zzz-inline-proof.conf
rm /etc/systemd/system/ea-engine-worker@.service.d/zzzzzzzz-inline-proof.conf
# Restore copier ExecStart to the previously retained release:
cat > /etc/systemd/system/ea-copy-engine.service.d/70-event-driven-recovery.conf <<'UNIT'
[Service]
ExecStart=
ExecStart=/usr/bin/node /opt/ea-cloud/releases/copier-profiled-20261202/dist/lib/standalone-copy-engine.mjs
UNIT
systemctl daemon-reload
systemctl restart ea-engine-gateway
```

Do not start copier/SDK as a rollback check. Hosted rollback is a separate deploy of retained PR178 commit673741d5; keep management-only1 and original controls.

## Remaining broker acceptance (not authorized by this task)

Use existing owner workflow and sessions; fresh3600s confirmation only after preflight. Confirm both accounts are demo, master***794/follower***588, licence/ownership, empty positions/orders, broker reconciliation, no unresolved intents, fresh BTCUSD.m mapping/quotes/contract volume settings and sufficient resources. Retain fixed0.01 lot, max0.01 per entry,0.02 aggregate exposure, two positions,1% daily drawdown, BUY/SELL only as explicitly authorized. Do not repeat prior owner ticket mismatches: review the actual source ticket before confirming an entry.

Start through existing client API/button; observe real active SDK and refreshed persistent Running. Ask owner for one0.01 BTCUSD.m entry only when ready. Record source broker time, observer capture/send/ACK, backend receive/COMMIT, claim, per-stage validation/gateway, native check/send, follower broker deal time and confirmation. Measure normal SLTP and full closure the same way; target<5s, acceptance ceiling15s, report each actual value. Verify Stop against active SDK and refreshed/logged-in status; no new source entry after Stop. Restore permissions, management-only, stop latches and retired approvals in all exits; reconcile/clean only test-created exposure.

Do not increase lots for partial-close testing. At0.01 minimum, retain already passing isolated partial-close simulation unless a compatible broker volume subdivision exists within approved limits. No new account, licence or second follower required for this acceptance.
