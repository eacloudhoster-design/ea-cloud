# PR180 demo acceptance preflight — daily risk hold

Fresh original-owner authorization for a3600s demo window was received. No execution window was signed or started. Master***794/follower***588 and the existing licence/ownership relationship remain unchanged; no source/follower orders were submitted.

## Verified at21:17–21:18UTC, 3 December

- Both original authenticated sessions and original licence relationship valid.
- Both broker identities demo, positions0, pending orders0, AlgoTrading disabled.
- Exact source/follower BTCUSD.m contract: minimum/step0.01, contract size1, tradable/fresh advancing quotes; broker offset+7200s.
- Journal allocations7/order mappings15 retained; pending intents/allocations0, holds0. Source observer healthy, inventory0/outbox0; sharing disabled.
- VPS4GiB total/~1009MiB available RAM; swap2023/2047MiB used, sampled swap traffic0; disk1.7GiB free,98% used. This is limited headroom but not the current entry blocker.
- Database reachable: seven sessions versus17 ordinary slots. Warm source-proof RTT283ms; server execution0.049–0.066ms. Pool budgets unchanged.

## Actual blocking condition

Existing follower UTC-day baseline4816.29ZAR; broker equity/balance4722.29ZAR; drawdown1.951709718%. Original maximum daily drawdown1% is already reached. The execution guard rejects exposure increases at or above the limit. A fresh test authorization does not reset its baseline or authorize a higher risk limit.

The next natural UTC-day transition is2026-12-04T00:00:00Z, which is02:00SAST on4December. Rerun fresh preflight then, with the owner available; do not assume eligibility merely from the clock. The engine may initialize its normal new-day baseline only through its existing guarded workflow. Previous daily records remain intact. No automatic financial activation is scheduled, and the approved3600-second clock has not started.

The read-only operator preflight now reports balance/equity, the existing day's baseline, daily drawdown and an overall execution_preflight_passed result. It refuses live-Windows-journal inspection when the SDK is active or execution stops are absent. New pure risk helper and four targeted tests cover the real blocked values, inclusive threshold, malformed values and new-day preparation without deleting history. Existing completed suites were not rerun.

## Protection state

Render remains management-only1. Root Start gate0; both emergency latches retained; no signed owner approval or copier permit. SDK/copier inactive. Gateway, read-only account connections and both intent controllers remain available. Original owner sessions retained; no passwords, licence records, balances or risk baselines changed. Pending proposal records genuine owner consent but execution_enabled=false while risk preflight is held.

## Cost-effective infrastructure action

No purchase or migration was performed. Current evidence does not justify a larger database CPU plan for latency: the measured SQL execution is below0.1ms while its round trip is283ms. Preserve the query/SDK optimizations already deployed, then compare low-latency placement for both Render->DB and VPS->DB. Render is verified inVirginia; exact Aiven cloud_name and VPS location are still absent from available metadata. Obtain those non-secret locations from existing provider panels before choosing a region. A change improving only one leg can worsen the other.

For capacity, reclaiming safe caches has already been done; do not delete account prefixes or recovery copies to create artificial headroom. Compare an in-place disk expansion with a larger VPS using actual provider quotes. Disk is the immediate expansion constraint; more RAM is needed before significant additional physical terminals, but current single-follower acceptance does not establish a need to buy more CPU. Pricing/plan availability has not been verified, so no exact cheapest provider SKU is claimed.

## Continuation

```sh
python3 /opt/ea-engine/infra/provisioning/owner-auth.py --role both --verify
python3 /root/ea-demo-acceptance/preflight.py
```

Require execution_preflight_passed=true before signing/arming a new window; do not use market_preflight_passed alone. Then use the existing protected owner-policy workflow and unchanged0.01 BTCUSD.m risk settings, arm restoration, cold Start, verify actual Running/SDK proof and notify the owner for one manual entry. Measure opening, SLTP, source closure and active Stop against retained PR179 broker evidence; collect new SDK/lock/fence metrics. Exact master SLTP timestamp remains a known measurement limitation. No further source trade should be placed while this hold persists.

Checkpoint: PR180_DEMO_ACCEPTANCE_CHECKPOINT_20261203.json. Detailed protected evidence under /var/lib/ea-cloud/validation/pr180-*.json. PR180 and rollback checkpoint2ba7636 remain intact. Rollback helper /opt/ea-engine/infra/linux/rollback-post179-optimization.sh remains available and does not authorize execution.
