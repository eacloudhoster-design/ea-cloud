# Demo acceptance result — 2 December 2026

Official application: https://eacloudhoster.online. Original demo master ***794 and licensed follower ***588; no new accounts, licences or ownership records. One replacement 0.01-lot BTCUSD.m BUY was owner-placed in the 18:07:32–19:07:32 UTC approved window. Testing ended early after cleanup.

| Broker-backed result | Evidence |
| --- | --- |
| Automatic BUY copy | Source position 2804176537/deal 2396233447 → follower position 1094833858/deal 634143434; 0.01 lot; retcode 10009 |
| SL/TP synchronization | Follower broker position exactly SL 59239.23 / TP 60122.48; acknowledged action 6; retcode 10009 |
| Recovered full closure | Source exit 2396258660 → follower exit 634157107, exact position 1094833858, 0.01 lot; retcode 10009; broker positions empty |
| Stop and status persistence | Authenticated Stop command 44638977-eece-424d-b181-4108d686e241 settled stopped; repeated fresh official application reads remain stopped |
| Execution revoked | Worker/copier inactive; dedicated native standby reports sdk_dispatch_permitted=false and execution capabilities HTTP503 STANDBY_HAS_NO_SDK_CONTROLLER |

## Actual timing and limits

Entry fill-to-broker-response confirmation: **22.553 seconds** (broker fill difference22.419s). SL/TP: **16.804 seconds from source snapshot**, **12.748 seconds from backend receipt**. Snapshot timestamps have one-second precision; the actual time of the owner's terminal edit is unavailable. Do not describe that snapshot timestamp as the exact broker modification time.

The copier stopped before the owner closed the master. A safe original-client Start restored its bounded worker and copier within the same unextended window. Superseded queued snapshots were skipped without additional openings. The durable zero-target event then automatically closed the exact follower test position. Master-exit-to-follower-confirmation latency was **218.791 seconds** (218.644s to broker fill). This demonstrates broker-backed queue/restart recovery, **not a passing uninterrupted closure or 15-second-latency test**.

Commit 67df213 repairs a reproduced safety metadata precision flaw: a microsecond Python publication could appear future to a same-millisecond Node Date.now consumer. Publication now uses common millisecond precision. The three-second freshness limit, real clock-reversal refusal, root ownership and emergency latches remain enforced. Eight focused gate tests pass. The old copier shutdown did not log its exact gate predicate; this specific historical cause remains unproven. Additional diagnostic logging and stability/latency acceptance remain necessary.

Broker-backed SELL opening, partial closure, multiple followers and full-host reboot were not tested in this one-entry scope. Partial closure of0.01 is incompatible with minimum/step0.01; do not increase volume without permission.

## Restored final state

Both accounts are verified demo, flat and without pending orders. Existing account connections remain available read-only. Both global emergency stop files are restored, follower algorithmic trading is off, root EA_BOT_EXECUTION_ENABLED=0, source sharing is disabled, the signed test approval is retired and the copier permit is retired. Monitoring and redundant expiry cleanup for this finished window were stopped only after safe restoration was verified. The ordinary Stop/recovery controller timer remains enabled. Existing SDK journal, authorization epochs, broker receipts and test evidence are retained.

Render EA_MT5_MANAGEMENT_ONLY=1 is live in deploy dep-dc867ntg1s2s738s5mrg on existing application commit57cc8c1e2da1f752a7bc3bdfc8e991326318178c. Fresh official application reads report copyingEnabled=false, botRunning=false, runtime stopped and DEPLOYMENT_EXECUTION_DISABLED. The test authorization is closed; require a fresh explicit owner window before further broker execution.

## Read-only verification and evidence

```bash
sudo python3 /root/ea-demo-acceptance/operator.py status
sudo python3 /root/ea-demo-acceptance/operator.py observer-status
sudo systemctl is-active ea-engine-worker@jm-client-demo ea-copy-engine
sudo systemctl is-active ea-account-readonly@jm-client-demo ea-engine-standby@jm-client-demo
sudo python3 /root/ea-demo-acceptance/preflight.py
sudo journalctl -u ea-copy-engine --since '2026-12-02 18:07:32 UTC' --until '2026-12-02 18:31:00 UTC' --no-pager
```

Permanent protected evidence under /var/lib/ea-cloud/validation/: btc-replacement-first-broker-fill-20261202.json; btc-sltp-broker-confirmation-20261202.json; btc-full-closure-broker-confirmation-20261202.json; btc-acceptance-stop-and-restoration-20261202.json. These contain actual broker/native SDK observations and acknowledged journal receipts. They are not mocks. The latest live polling file is not a substitute for these retained receipts.

Do not roll back by clearing a stop, enabling a worker or replaying a journal. Keep the final safe state while reviewing changes. Reverting source commit67df213 alone would reintroduce the reproduced metadata precision problem; do not restart execution on a reverted publisher without review.

Stop cleanup follow-up: commit f3e2db2 retires the last private copier permit even if the consumer exited before Stop. Two isolated focused tests verify inactive-consumer retirement and protection of an active peer permit. The reviewed test permit was retired; final verification confirms no active copier permit or bot approval file.
