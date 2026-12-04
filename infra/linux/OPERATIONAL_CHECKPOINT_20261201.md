# Operational handover — 1 December 2026

Official site: https://eacloudhoster.online. Production application PR166 (`da461c9`) includes the private registration repair and preserves Person1's PR165 account card. No interface, customer licence, subscription, Cloudflare configuration or old migration was changed by this continuation.

## Completed operational recovery

- Removed 2,304,421,888 bytes of inactive npm/browser/PowerShell downloads and obsolete generated/byte-identical validation assets. Git blob hashes and exact paths are recorded. Active terminals, accounts, databases, credentials and recovery backups are retained; the original incomplete Wine prefix is also retained.
- Reconciled original authenticated JustMarkets master request ending794, without fabricating a session/owner. Rebuilt only its incomplete credential-free runtime, required real broker demo proof and finalized the original mentor's connection through existing ownership-checked functions.
- Fixed the private helper's missing `MT5_ACCOUNT_INVENTORY=1`; automatic master registration now has its required backend setting.
- Fixed automatic engine enrollment to read the provisioner's SQLite allocator in read-only mode under the existing hardened service. No filesystem sandbox was widened. The effective service override is `zz-dynamic-allocator-reader.conf`; an earlier-numbered override would have been shadowed by existing service pins.
- Engine inventory now has7 accounts,4 owner-bound accounts and no held enrollments. Master794 and licensed follower588 are an existing valid, broker-verified demo pair. No new customer/licence is necessary. Current licence alignment was rechecked on1 December.
- Recovered an Exness138 read-only API with a missing listening socket. Added authenticated SDK-free `/livez`, bounded startup/liveness supervision, and cleanup restricted to the exact Unix owner/home/Wine prefix's read-only Python API. Wine can fork API children into its pre-existing terminal cgroup; cleanup therefore must not depend only on the wrapper's cgroup. It never kills a terminal, wineserver, strategy or execution worker.
- Rolled the read-only API fix across all7 accounts. Verified real automatic recovery by terminating only the owned Exness read-only API backend and observing systemd restart plus authenticated liveness recovery. This is non-financial API recovery, not execution-worker trading acceptance.

Focused checks:7 bootstrap-reconciliation safety tests;5 allocator-reader tests;1 two-owner/two-broker application workflow with new reconciliation coverage;8 liveness/cleanup tests;1 secret-stdin launcher test. API build/typecheck passed. Existing full suites, migrations and previous backup procedures were not repeated.

## Current deployment pins

- Private bot/provisioning controller: `/opt/ea-cloud/releases/bot-controller-b415ced78bf4-2bf002996792`.
- Automatic enrollment reader: `/opt/ea-cloud/releases/enrollment-reader-0778ff6d8fd2`.
- Read-only watchdog: `/opt/ea-cloud/releases/readonly-watchdog-ac22fd796530`.
- Detailed current state: `BOT_EXECUTION_CHECKPOINT_20261201.json`; raw sanitized evidence under `/var/lib/ea-cloud/validation/operational-*`.

Cold new terminals still require real free image bytes plus2GiB runtime space and sufficient available memory. Cleanup did not create unlimited physical VPS capacity. Existing prepared demo pair does not require another cold terminal. There is no account-count quota.

## Remaining owner-gated activation

No real execution worker or copier has been activated; no orders were submitted; both original global stops remain unchanged. Management-only is still active. No risk policy or signed approval was applied. Two source-owner observer builds exist but copying is disabled and no heartbeat has been received.

Follow the SINGLE consolidated `OWNER_ACTIVATION_20261130.md` request. The correct prepared input is `/root/ea-cloud-paired-demo-approval.pending.json`, still unconfirmed/disabled. The original mentor794 portal session and actual client588 session files are empty; active browser-session hashes in the database cannot replace genuine owner cookies. Require the approved window, sides/count/operator, retained0.01-lot risk limits, observer/follower permissions, bounded stop retirement with restoration guard and test-only cleanup permission. Broker-backed partial closure remains deferred.

Do not claim positive Start/Stop, copying, runtime persistence or financial-worker restart acceptance until those actions have been observed during the authorized demo session. Fresh empty exposure, quote clocks and source heartbeat must be checked again immediately before activation.

## Safe monitoring and rollback

```
systemctl status ea-engine-enrollment.timer ea-provisioning-intent-consumer.timer ea-bot-session-controller.timer --no-pager
journalctl -u ea-engine-enrollment.service -u ea-bot-session-controller.service -n 20 --no-pager
systemctl --failed --no-legend
systemctl list-units 'ea-engine-worker@*.service' --state=active --no-legend
```

Rollback only with both stops asserted and no execution window. Removing ONLY the following added override files restores previous pinned launchers; retain all other overrides and account data:

- `/etc/systemd/system/ea-account-readonly@.service.d/zzz-readonly-liveness.conf`
- `/etc/systemd/system/ea-jm-demo-readonly-api.service.d/zzz-readonly-liveness.conf`
- `/etc/systemd/system/ea-selfservice-readonly@.service.d/zzz-readonly-liveness.conf`
- `/etc/systemd/system/ea-engine-enrollment.service.d/zz-dynamic-allocator-reader.conf`

After a reviewed rollback, run `systemctl daemon-reload` and restart only the affected read-only API or enrollment service. Verify broker proof and ownership again. Older launchers lack the corrected liveness behavior, and the old enrollment reader may hold future dynamic account enrollment. Never restore database/licence/credential/journal files to roll back code. The prior controller pin is documented in earlier deployment manifests; keep execution disabled throughout rollback.

## Status service repair — December 1, owner sessions verified

Both existing protected owner sessions and the original licence relationship for demo master ***794 → follower ***588 now verify through the official production application. No credential re-entry is required. The intermittent 503 was caused by concurrent same-account status requests receiving STATUS_BUSY in the private VPS service. Commit 2c2157a shares only simultaneous credential-identical verification; different credentials remain isolated and successful proof is never cached. The existing transport interpreter and broker-proof rejection handling are preserved.

The immutable private-service release status-coalescing-2c2157a188cf is deployed. Three simultaneous private requests and four simultaneous hosted requests passed; hosted checks included actual broker proof. Follower positions and pending orders were both empty. Four focused service tests and fourteen helper tests passed. Helper commit 2d812f8 reports broker outages separately from authentication failures; both session files are preserved. Evidence is in /var/lib/ea-cloud/validation/owner-*-20261201.json.

Resource observation: disk 1.9 GiB available, RAM 540 MiB available, swap 2046/2047 MiB used. Avoid duplicate status subprocesses and unnecessary worker restarts; reassess capacity before additional terminals. No failed systemd units were observed.

Execution is still disabled: the source observers have no authenticated heartbeat, no approved risk policy is installed, and both emergency stops remain intact. Owner authentication does not authorize trading. The existing proposed 0.01-lot, XAUUSD.m, 3600-second policy remains pending explicit consent, source side/operator selection and permitted test actions. Broker partial-close testing remains deferred. No orders were submitted. Do not claim Start/Stop/copy acceptance until bounded owner-authorized broker-backed testing passes.

Read-only recheck (does not request credentials or enable execution):

```bash
sudo /usr/local/sbin/ea-cloud-owner-auth --role both --verify
```

## Conditional demo acceptance approval received

Project owner approved existing risk settings, BUY/SELL, maximum two OWNER-operated source entries and a single 3600-second window, expressly conditional on actual account-owner authorization. Recorded in protected pending input; owner_confirmed and execution gates remain false until that condition is met. Both existing sessions and licence relationship revalidated without credentials. Fresh read-only snapshots verify both accounts demo, positions0, pending orders0 and advancing EURUSD.m quotes; this does not substitute for fresh XAUUSD.m contract/quote preflight. No orders or order-check requests submitted.

Resources: 1.9GiB disk, 540MiB available RAM, 22MiB free swap. Existing terminals retained; no new terminals or unnecessary restarts. Signed risk policy, source observer heartbeat, bounded permits and guarded activation remain pending. The one-hour execution window has not begun. Required next owner response: explicit mentor AND client assent to the already approved settings and permissions; no credentials or new login needed while sessions remain valid. Owner must remain available to place the two coordinated source entries; engineer must not substitute automated source entries. Do not issue source-entry instructions before successful activation and worker acknowledgement.
