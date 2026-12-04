# Broker-confirmed Chart Scanner acceptance

The original client's prior scanner window already completed the requested acceptance. Reconciliation on2026-12-04 recovered the durable request, native execution journal and direct MT5 broker history. No additional financial order was submitted during reconciliation; mentor copying remained stopped.

| Check | Actual evidence |
|---|---|
| Account | Existing JustMarkets demo follower ending588 |
| Scan | 36edfb84-8ec8-454f-b478-7db05c851ac2 |
| Request | 785e9809-4bd1-49b6-b393-b21ecc312e0a; complete |
| Market order | BTCUSD.m SELL; native action1/type1; broker historical order type1/state4 |
| Selected volume/count | 0.01 lot;1 position |
| Analytical entry | 51095.55 |
| Market request / broker fill | Current Bid50434.80; actual filled price50435.75 |
| Original SL / broker-recorded SL | 52238.40 /52238.40 |
| Original TP / broker-recorded TP | 49571.75 /49571.75 |
| Dynamic licensed bot comment | SMC BLUEPRINT EA V3\| EA Cloud |
| Native broker result | Retcode10009; order1103837417; opening deal637673144 |
| Actual reward/risk | 0.47929437217429854; analytical entry was not enforced |
| Subsequent broker history | Closing deal637698325, price49571.75; account now flat with no pending orders |

The exact original mentor name SMC BLUEPRINT EA V3+ is shortened only to meet the pinned SDK29-byte comment restriction. The full `| EA Cloud` suffix is preserved. Both the opening deal and historical opening order carry the verified comment. The closing price matches TP, but the snapshot does not expose the broker closure reason; do not claim that reason was independently verified.

Protected evidence: `/var/lib/ea-cloud/validation/SCANNER_MARKET_ACCEPTANCE_20261204.json`, `scanner-broker-confirmed-history-20261204.json` and `scanner-previous-window-requests-20261204.json`. These contain no browser session or broker password. The native journal was inspected only while its execution SDK was stopped. This proves one JustMarkets demo scanner SELL, not certification of every broker or scanner BUY. Existing BUY/SELL, restart and tenant isolation simulations remain separate evidence. Existing mentor-copy opening, SL/TP and closure acceptance was not repeated.

The fresh owner-authorized scanner-only window was used for read-only reconciliation and then restored early. The SDK and copier are stopped, read-only standby resumed, original account policy restored and both emergency stops asserted. Zero new positions were opened or closed during reconciliation. Original ownership, licences and historical drawdown records were preserved. The redundant deadline timer was cancelled after successful early restoration. Normal authenticated client execution remains gated pending production authorization.

Production code remains mergedPR189, commitbc4925ad047f327fb88df83cade33bbf33d9d930, verified on both the official website and live Render deploymentdep-dc9fcirm8hqs73e4pd50. No source-only sender or new mentor trade is required. The optional filtered Pages installer still requires its documented Dashboard settings; successful network-tuned publication does not prove a provider cache hit.

Remaining rollout constraints: the current58GiB root filesystem is98% used with~1.72GB free,4GiB RAM and nearly/full2GiB swap. An additional terminal requires the actual sanitized image plus2GiB disk reserve (~2.35GB at the prior image size); physical admission remains enforced. More RAM/disk headroom is required before claiming multi-client production capacity. No infrastructure purchase or migration is authorized. An8GiB-RAM/80GiB-disk tier is a headroom recommendation, not a measured account capacity guarantee. Live-account production activation also requires explicit owner approval and its mode-bound readiness review; no live-money test was conducted.

Do not request another duplicate scanner entry to re-prove this accepted SELL. Preserve evidence and the v2-compatible SDK/journals. Future rollout validation must address a new requirement or unresolved risk.
