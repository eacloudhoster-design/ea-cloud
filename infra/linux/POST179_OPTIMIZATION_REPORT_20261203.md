# Post-PR179 optimization and rollback checkpoint

Official site: https://eacloudhoster.online. Starting broker evidence: commit040270c. App PR180 merged03c660ab183595e097bd41174445bf2d9a569a9f and Render deploy dep-dc8t0h4ipgvc73d6r52g is live. VPS core524f12d, native profiling64fddad, acceptance observere39707b, approved-volume regression7a36283. No customer accounts, credentials, licences, ownership records, subscriptions, design, database schema or broker orders changed.

## What changed

- Position row locking/advancement and fresh source verification share one SQL statement. Mentor-first locks, stale-sequence rejection, symbol binding and atomic receipt/signal transactions remain.
- Fresh client owner and original licence resolve in one snapshot; explicit revoked/expired keys cannot fall back to unrelated email licences. No entitlement cache.
- Receiving settings and original-owner inventory, including disconnected/foreign legacy identity overrides, share one query. No extra account-count limit.
- Opt-in dedicated `-verified` sync routes check original account credentials, current capability gates, journal holds and bound account mode under the same execution lock as synchronization. Native pre-order gates remain. One private capability HTTP/worker RPC is eliminated. Old workers/default callers retain the original path; missing/wrong atomic proof is uncertain, never an automatic legacy fallback/replay. The flag is enabled only on the dormant new VPS copier.
- Durable authorization fencing uses a single conditional UPDATE RETURNING instead of SELECT followed by UPDATE. Every-call clock/epoch/binding checks and full durable commits remain; no throttled clock persistence or permission cache.
- Timing now records worker lock wait, authority/fencing cost, raw SDK read calls, and private native identity IPC/authority totals. Native receipts retain the identity/authority costs; timings overlap and are not additive.
- Bound follower terminal is recreated after readers stop and before grant-checked permission setup. This addresses the observed missing-desktop cold handoff condition; actual repeated broker/terminal Start acceptance is still needed.
- Acceptance monitoring samples after copier receipts, coalesces bursts, and uses a20s fallback, replacing full-history reads followed by a3s sleep. This reduces diagnostic contention without changing execution scheduling. SDK/copier monitoring was not started.

## Measured evidence

Latest **actual broker** results remain unchanged: opening7.746s; SLTP observed source snapshot->confirmation7.818s; full closure11.435s; final Stop7.112s request/1.690s ACK->SDK halt. SLTP exact master modification timestamp was not available. These are PR179 results, not new-code broker acceptance.

Isolated comparison using actual ingress, atomic claim and copy functions; two database query slots, simulated291ms RTT, synthetic gateway300ms:

| Operation | PR179 model | New model | DB requests before/after |
|---|---:|---:|---:|
| OPEN |6.257s|5.379s|22 /19|
| SLTP |5.943s|5.031s|21 /18|
| CLOSE |5.948s|5.077s|21 /18|

The production multi-account path additionally saves one settings/inventory request. At modeled50ms DB RTT the corresponding software paths were1.261s/1.216s/1.231s. Actual terminal detection, gateway capability work and broker execution are excluded from these models. The new atomic gateway savings are verified by request count and safety tests, not added speculatively to broker timings. Consistent sub5s broker performance is **not proven**.

Two-mentor simulation:64 clients,128 owned sessions,123 eligible recipients in the simultaneous phase; p95 dispatch1.847s, max1.873s with local database. Two query slots, peak eight synthetic dispatches across two concurrent mentors (four per signal). Includes revoked licence, foreign ownership, stopped bot, missing cached mentor resolved through original licence, and replay checks. At291ms RTT with eight clients/16sessions, concurrent p95 was12.382s/max12.408s. This proves routing/connection bounds, not physical MT5 terminal capacity.

Windows SQLite3.50.4 synthetic journal validation: conditional fence accepts only exact epoch/binding and monotonic clock; uncommitted child-process crash rolled back; committed crash remained durable; integrity check passed. No SDK was imported. A naive WAL experiment was rejected:80 FULL-durability update cycles took824ms in DELETE mode versus1609ms in WAL mode with this connection lifecycle. **WAL was not enabled.**

Focused checks passed: TypeScript; ingestion authentication/atomicity; five-worker HTTP replay, partial/full close, reconnect/crash and mapping regression; combined licence equivalence; atomic transport proof/no-fallback; comparative latency; two scalability runs. Python:47 real-adapter offline cases,21 router,15 worker,19 synchronization/partial/recovery,3 lifecycle,1 observation-filter test. Simulation-only fixtures never prove broker execution.

## Remaining queues and processing costs

Actual PR179 commit->claim-start delays were30ms opening/27ms closure; the healthy NOTIFY path, rather than its2s fallback poll, handled those events. Do not blame those measured latencies on a2s poll. Actual source ingress/COMMIT was2.352s/2.399s. Follower preparation/confirmation was3.521s/7.143s; closure sync HTTP4.763s included only151ms native order_send. New profiling is needed to split lock wait, SQLite fencing, identity IPC and individual SDK reads under a fresh demo window.

Unchanged source snapshots deliberately refresh every20s. They support reconciliation, newly started followers and external position changes. They were **not blindly discarded** to improve a benchmark. Historical failed queue entries, including out-of-scope XAUUSD signals218–221, were not replayed or deleted.

## Capacity and placement evaluation

A fresh source-proof query took288–329ms round trip; server execution0.049–0.163ms. This sampled query is dominated by round trips, not database CPU. Aiven max20 with three reserved =>17 ordinary connections. Observed seven sessions including diagnostics/scheduler; existing steady upper budget11 and rollout15 remain. Pool sizes were not increased. More connections alone would trade latency for exhaustion on this plan.

Render region is verified as Virginia. The Aiven service `cloud_name` and actual VPS region are absent from available local management metadata; cloud-init reports nocloud/unknown. Do not infer geography from timezone, hostname or IP alone.

| Placement option | Evaluation required before approval |
|---|---|
| DB close to current VPS | Measure both copier->DB and hosted API->DB; fixing one leg can worsen ingress. |
| DB close to Render Virginia | Verify VPS distance first; API improvement alone does not guarantee follower latency. |
| API/copier/DB co-located or otherwise low RTT | Modeled50ms result supports evaluation; measure real p50/p95 and broker path before selecting. |
| Async read replica or licence cache | Not adopted: stale entitlement/revocation checks would weaken the current contract. |

Owner input needed only to select an exact placement: Aiven Console -> existing PostgreSQL service -> Overview cloud/region (`cloud_name`), and VPS provider panel -> server location. No passwords/tokens should be supplied in chat. Aiven availability varies by project/service: https://aiven.io/docs/platform/reference/list_of_clouds . A region change is a separate consequential action: https://aiven.io/docs/platform/howto/migrate-services-cloud-region . No migration, service creation, purchase or paid upgrade occurred.

VPS4GiB RAM, approximately1GiB available after tests;2GiB swap nearly full. Isolated validation briefly reduced available memory to369MiB, so memory-heavy tests were serialized. A partial sample of six active account-terminal cgroups totaled767MiB (median126MiB); this excludes other services and is not a per-account capacity guarantee. More RAM is needed before substantial physical terminal expansion; no arbitrary software account quota was added.

Root58GiB disk remains98% used with roughly1.7GiB free. Reclaimed133,601,059bytes of regenerable apt binary indexes. Installed apt.conf documentation verifies the cache settings; /etc/apt/apt.conf.d/99ea-cloud-small-disk-cache prevents their recurring regeneration. Packages, package lists/archives, active terminals, account data, credentials, journals, databases and recovery backups were retained. Most storage is account Wine/terminal prefixes (about35GiB); more storage headroom or an owner-reviewed retention decision is needed before more terminals. Do not delete old/incomplete account prefixes just by filename.

## Deployment and rollback

Active gateway: gateway-atomic-profile-20261203. Dormant SDK template: worker-atomic-profile-v2-20261203. Dormant copier: copier-atomic-profile-20261203. Intent controllers: controller-terminal-handoff-20261203. Prior PR179 releases and overrides retained. Production management-only stays1, root Start gate0, both emergency stops present, no owner execution approval/copier permit, SDK/copier inactive. Original owner sessions and read-only connections remain. New gateway rejected unassigned synthetic requests403 and missing authentication401 without forwarding a financial request.

Read-only verification:

```sh
systemctl is-active ea-engine-gateway ea-bot-session-controller ea-bot-stop-controller ea-copy-engine ea-engine-worker@jm-client-demo
python3 /root/ea-demo-acceptance/operator.py status
```

Safe VPS rollback (script refuses active execution or missing stops):

```sh
bash /opt/ea-engine/infra/linux/rollback-post179-optimization.sh
bash /opt/ea-engine/infra/linux/rollback-post179-optimization.sh --apply
```

It removes only the post179 service pins, restores the original acceptance observer and restarts gateway/controllers; it never starts SDK/copier or changes account data/grants. Hosted rollback is a separate Render deployment of retained PR179 commit95f886e47a7964b0c5a79b4a3974fc484e2737d7 with management-only1. Storage-cache configuration can be reversed independently:

```sh
rm /etc/apt/apt.conf.d/99ea-cloud-small-disk-cache
```

## Next broker acceptance, not currently authorized

Fresh original-owner bounded authorization is required. Use original master***794/follower***588 and BTCUSD.m, fixed/max0.01 lot, exposure0.02, max2 positions, daily drawdown1%, fresh flat/market/session/journal/resource checks and monitored stop retirement. No source entries now authorized. Compare actual new opening, protective modification and closure against preserved PR179 native receipts; collect new lock/authority/identity/SDK counters and exact clock uncertainty. Verify Start after cold handoff and Stop against actual SDK, refresh persistent status, and restore restrictions in every exit.

Partial-close logic and recovery are validated offline, including rejection of a0.005 target under a0.01 minimum without inventing an increased lot, then restart-safe full closure. A real partial close of a0.01 follower cannot meet the current0.01 minimum/step. Increasing fixed/max lot to0.02 would be a separate owner risk decision; it was not performed or inferred from the0.02 aggregate-exposure limit. Preserve the existing drawdown semantics recorded in the broker report: it gates exposure increases, not guaranteed liquidation at exactly1% loss.
