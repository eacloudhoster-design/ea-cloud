# PR178 broker-backed demo acceptance — 2026-12-03

Official site https://eacloudhoster.online. Master***794 and follower***588 remain the original verified demo accounts with the original licence/ownership relationship. No app design or customer/licence changes. All source orders were entered by the owner. The assistant did not submit source orders or live-money trades.

## Verified results

| Operation | Broker-confirmed result |
|---|---|
| First source entry | Source2808143719 was BUY0.02 rather than requested0.01; follower1095301107 BUY0.01, deal634383617, retcode10009 |
| First opening latency | Fill11.410s; complete confirmation11.552s |
| First automatic full closure | Source exit2396977183; follower exit634386959; fill9.674s, confirmation9.808s; retcode10009 |
| Automatic Stop against active worker | SDK PID292824 active before Stop; halted automatically6.877s from request begin /1.676s after API ACK. Exactly one stopped transition; no manual SDK shutdown. Native read-only standby restored and refreshed app Stopped persisted |
| Second Start | Fresh actual worker/copy readiness and app Running verified within same original deadline; no owner-window extension |
| Second source entry | Source2808341779 was SELL0.02 rather than requested BUY0.01; follower1095323365 SELL0.01, deal634394492, retcode10009 |
| Second opening latency | Fill11.921s; complete confirmation12.087s |
| Final cleanup | Owner closed both remaining test positions after Stop. Broker read-only checks01:29:27Z verified both accounts have zero positions/orders; journal holds/pending intents/pending allocations zero |

Both recorded opening confirmations are below15s, improving on15.564/17.846s before optimization. Ideal1–5s is not met. These are two observations with differing source parameters, not a statistical concurrency/latency guarantee or a complete pass of the specified BUY0.01 test.

SL/TP was not tested in this window. The first source entry was fully closed after its size discrepancy. The second entry again differed in size and also direction, so copying was stopped and original protections restored before further modifications. Earlier broker-confirmed SL/TP10.601s remains preserved in the prior checkpoint; it is not a new verification of this window.

The copier followed the observed source directions and retained the approved fixed0.01 follower cap. It did not transform a source BUY into a follower SELL. Before any further acceptance window, the owner must ensure that the actual terminal account, entry direction and volume match the chosen test scope. No further entries are currently authorized.

## Measured bottlenecks

| Stage | First entry | Second entry |
|---|---:|---:|
| Source fill to hosted ingestion handler |1308ms|528ms|
| Authenticated ingestion and transaction/commit response |3122ms|3734ms|
| Durable claim plus signal load |596ms|574ms|
| Mentor/receiving metadata routing |1216ms|1140ms|
| Follower preparation, validation, gateway and native receipt |5249ms|6276ms|
| SDK initialization sub-stage |62ms|67ms|
| Native broker order_check sub-stage |1ms|1ms|
| Native broker order_send sub-stage |147ms|154ms|
| Native receipt verification sub-stage |63ms|84ms|

Rows include nested durations and must not simply be summed. First commit-response-to-claim-begin gap58ms. Second claim query overlapped the hosted commit ACK by166ms: PostgreSQL made commit/notification visible before Render received its commit response. Source clock offsets were verified at+7200s on both accounts; broker fill timestamps and UTC receipt timestamps are preserved.

The remaining dominant delay is hosted ingestion and database-backed routing/authorization, plus gateway/worker validation. Native broker submission was~0.15s. Legacy queueMs includes ingestion/routing/preparation and must not be described as pure queue residence. No new hot-path rewrite was deployed during acceptance.

## Safety and deployment state

Signed window started00:51:10Z and originally expired01:51:10Z. It was retired early after the two permitted source entries. Root Start gate0; Render EA_MT5_MANAGEMENT_ONLY=1, restoration deploy dep-dc8c8hu8bjmc73d3lfe0 live on commit673741d5cb3caa0b0023b14b33b55dee848a36e4. Both original global stops restored. Owner execution approval/copier permit retired. Source sharing disabled; source observer remains authenticated, healthy and connected. SDK/copier inactive; read-only standby, gateway, management and both controller services healthy. Protected owner sessions preserved.

Final broker identity/flat/permission proof: optimized-demo-final-cleanup-confirmed-20261203.json. An earlier cleanup sample occurred before the source exit reached the broker and showed one remaining source position; subsequent native OUT2397033113 and zero-position snapshot resolved it. Do not treat that earlier sample as an unresolved position or the second closure as automatically copied: final cleanup was owner-performed after Stop.

## Evidence and continuation

Evidence directory /var/lib/ea-cloud/validation:

- optimized-demo-first-entry-proof-20261203.json
- optimized-demo-first-closure-proof-20261203.json
- optimized-demo-active-stop-proof-20261203.json
- optimized-demo-second-entry-proof-20261203.json
- optimized-demo-hosted-ingestion-20261203.json
- optimized-demo-second-hosted-ingestion-20261203.json
- optimized-demo-final-cleanup-confirmed-20261203.json

Detailed state: OPTIMIZED_DEMO_ACCEPTANCE_CHECKPOINT_20261203.json. Deployment/rollback/monitoring commands remain in COPY_OPTIMIZATION_20261202.md. Preserve these working releases and journals. Current-window active Stop and opening-speed target have broker-backed evidence; SL/TP, the exact requested entry parameters, ideal5s and production-scale physical terminal capacity remain unproven. Further broker testing requires a fresh explicitly approved window; do not restore retired authorizations or generate new entries automatically.
