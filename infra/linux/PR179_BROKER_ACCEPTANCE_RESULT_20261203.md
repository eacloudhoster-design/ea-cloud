# PR179 broker-confirmed demo acceptance — 2026-12-03

Official application: https://eacloudhoster.online. PR179 merge95f886e47a7964b0c5a79b4a3974fc484e2737d7. Original-owner demo window19:03:41–20:03:41UTC was retired early after acceptance; no extension, live orders, customer/licence/ownership/UI changes, migration or new account.

## Actual results

| Operation | Broker-confirmed result | Measured latency |
|---|---|---:|
| Opening | Master2829293649/deal2401950400 BUY0.01 BTCUSD.m -> follower1099579658/deal636076949 BUY0.01, retcode10009 |7.609s fill-to-fill;7.746s full confirmation |
| SL/TP | Follower actual broker values SL50949.27/TP52925.58; acknowledged native action6, retcode10009 |7.818s source-snapshot-to-confirmation; exact master modification time unavailable |
| Full closure | Owner master OUT2401982123 -> automatic follower OUT636085908, volume0.01, magic1566139793, retcode10009; follower flat |11.157s fill-to-fill;11.435s full confirmation |
| Final Stop | Original authenticated client API stopped actual active SDK; no manual SDK shutdown; persisted Stopped |7.112s request-to-halt;1.690s ACK-to-halt |

Opening improved32.95%/35.91% against previous11.552s/12.087s. Actual opening and closure passed15s; neither met5s. SLTP exact values and native modification are proven;7.818s observed segment is below15s/above5s, but master snapshot timestamp is TimeCurrent()*1000 at1s resolution, not exact remote broker modification time. Do not claim full master-change-to-confirmation15s acceptance from this sample or use follower time_update_msc: it stayed at opening time.

Exactly one matching follower position/opening and closing deal; acknowledged journal scope/magic/receipts matched broker history. Original journals retained. No partial-close broker test at0.01 minimum; no lot-size increase.

## Stage evidence

Opening wall7746ms: source fill->handler419; authenticated ingestion/COMMIT2352; commit ACK->claim start30; decoded atomic claim292; routing/receiving metadata1132; follower preparation/broker confirmation3521.

Closure wall11435ms: source fill->handler463; authenticated ingestion/COMMIT2399; commit ACK->claim start27; atomic claim292; routing/receiving metadata1111; follower preparation/broker confirmation7143. Nested sync HTTP4763ms; capability request643ms. Native close initialize155ms, check3ms, send151ms, receipt validation201ms. Nested values overlap and must not be added to wall totals. Exact remainder inside sync needs further profiling; do not attribute it to broker execution without evidence. Opening native send146ms; SLTP145ms. Database round trips and gateway/preparation remain significant;5s objective remains open.

## Safety and recovery

Initial owner entry was XAUUSD.m0.02, outside BTCUSD.m acceptance. Worker rejected before financial submission, follower had no new deals, signals218–221 were left terminally failed without replay. Automatic Stop then took6.091s request/1.436s ACK. Owner closed that source entry; fresh broker flat/read-only proof preceded resumption within the original expiry. Correct replacement entry matched BTCUSD.m BUY0.01 exactly. No additional entries remain authorized.

First cold Start failed closed when its terminal permission helper found zero bound MT5 windows after standby handoff. Controller restored read-only terminal, identity was reverified, retry succeeded. Subsequent Start after scope cleanup succeeded. Repeated cold-start reliability remains unproven; no architecture rebuild or permissions bypass was performed.

Configured risk values remained fixed0.01, max per order0.01, exposure0.02, two positions, daily-equity drawdown1%. Follower close profit was-58.02ZAR versus4780.31 starting balance (about1.21%). The existing daily-equity guard gates exposure increases and permits protective changes/closures; it is not a guaranteed realized-loss ceiling or automatic liquidation promise. No thresholds were changed. This semantics/monitoring limitation is recorded for production review.

## Final verified state

Fresh broker proof at19:57:50UTC: master***794 and follower***588 remain verified demo identities, each zero positions and zero pending orders, algorithmic trading disabled. Pending intents/allocations and SDK holds0. Test exposure cleanup complete; follower closure was automated, not owner/manual cleanup.

Final Stop command87782523-f359-4317-aebc-621d75284400 persisted Stopped. Copier/SDK inactive; read-only standby, gateway and both intent controllers active. Source sharing disabled, original authenticated sessions retained. Both global stops restored; root EA_BOT_EXECUTION_ENABLED=0; owner execution approval retired; no copier permit. Pending proposal requires fresh authorization. Stop restoration/cleanup timers cancelled only after protection restoration and broker-flat proof.

Render EA_MT5_MANAGEMENT_ONLY=1 restoration deploy dep-dc8sjgd9fdbs73bnnfj0 is live on PR179; original environment collection/secrets retained. No error log entries in initial post-live sample. Authenticated status verification after deployment is recorded in checkpoint.

## Evidence and remaining work

All detailed proofs under /var/lib/ea-cloud/validation: pr179-broker-confirmed-opening-proof-20261203.json; pr179-opening-native-journal-proof-20261203.json; pr179-broker-confirmed-sltp-proof-20261203.json; pr179-sltp-native-journal-proof-20261203.json; pr179-broker-confirmed-full-closure-proof-20261203.json; pr179-closure-native-journal-proof-20261203.json; pr179-final-active-stop-proof-20261203.json; pr179-final-broker-flat-readonly-proof-20261203.json. Checkpoint PR179_DEMO_ACCEPTANCE_CHECKPOINT_20261203.json preserves expiry, exact tickets, receipts, safety state and limitations.

The working single-follower demo copying lifecycle is evidenced. Production readiness and consistent sub5s performance are not established. Preserve this engine; next work is exact master SLTP timing, residual gateway/SDK-preparation timing, cold-start handoff reliability, lower-latency DB placement evaluation and resource headroom. No migration or infrastructure purchase is authorized by this test. Future broker tests require fresh bounded owner authorization.
