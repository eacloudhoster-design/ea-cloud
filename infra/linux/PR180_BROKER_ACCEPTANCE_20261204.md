# PR180 bounded demo acceptance, 4 December2026

Original demo master ***794 and licensed follower ***588; BTCUSD.m, exactly0.01 lot. Source order and source modification/closure were performed by the owner. No assistant source orders or live-money execution. Prior successful checkpoint a78beb4 preserved.

| Operation | Broker-confirmed result | Latency |
|---|---|---|
| Opening | Master2832449716 / deal2402602974; follower1100206311 / deal636273863; retcode10009 |8.506s complete confirmation,8.016s fill |
| SL/TP | Follower1100206311 SL52623.87 / TP53769.41, action6 retcode10009 |6.547s from first changed source snapshot;5.323s from ingress receipt |
| Full closure | Master exit2402633861; follower exit636283770/order1100229214,0.01lot, retcode10009 |6.112s complete confirmation,5.896s fill |
| Stop | Authenticated client Stop; automatic SDK shutdown; status persisted stopped |5.058s request->SDKstopped,0.672s after API acknowledgement |

The five-second broker target did not pass. SL/TP source time has one-second resolution and does not establish the exact owner action timestamp. Source/follower broker timestamps were normalized using the verified7200second server offsets; native confirmation timestamps use VPS UTC. Stop latency uses systemd deactivation time rather than delayed observation polling.

Opening diagnostics: native broker order_send179ms, authority/fence1237ms, identity253ms, initialization78ms and receipt validation381ms. Recorded gateway HTTP2852ms and fresh client preparation/dispatch include overlapping counters and must not be summed blindly. Database request RTT remains roughly0.28–0.30s; consecutive fresh validation and queue work dominate overall latency. Closure broker order_send161ms, authority655ms, identity156ms, initialization81ms, receipt validation126ms. No ownership/licence validation or SQLite durability controls were removed to improve the benchmark.

Both accounts were broker-confirmed flat at final check; no pending orders, no unresolved native holds or intents. Source copying disabled, authenticated Stop persisted, SDK/copier inactive, follower algorithmic trading off, both global emergency stops restored. Signed owner approval and native waiver grant were retired; permanent1% policy and historical risk baseline remain intact. Hosted EA_MT5_MANAGEMENT_ONLY reset to1; deployment evidence is tracked in the JSON checkpoint.

Before activation,102 buffered source events drained in capture-only mode. Five stale unattempted snapshots278–282 were automatically superseded by the existing queue logic without broker dispatch. Historical queue records and customer/licence data were retained. No claim of multi-follower broker acceptance, partial-close acceptance, controlled interruption acceptance or production readiness is made by this single-entry test.

Evidence: protected /var/lib/ea-cloud/validation/pr180-clean-flat-{opening-native,sltp-result,closure-result,stop-request}-20261204.json; source/follower broker snapshots in /root/ea-demo-acceptance/clean-flat-{opening,sltp,closure}-20261204.json. No session credentials are included in this report.
