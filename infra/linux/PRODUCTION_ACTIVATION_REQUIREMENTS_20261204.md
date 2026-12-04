# Production activation and capacity

Broker acceptance is complete for the existing JustMarkets demo copy path and Chart Scanner market SELL. Preserve SCANNER_MARKET_ACCEPTANCE_20261204.md and the original copy acceptance731158d; no repeated financial test is required. No live-money test or activation has been authorized.

## Safe remediation completed

Nine obsolete prototype services were stopped and disabled: ea-mt5-api, ea-mt5@deriv/exness/justmarkets and ea-xvfb@deriv/exness/justmarkets/rcg/xm. They were not the current account router's dedicated workers. All four owned accounts were broker-connected and flat both before and after retirement. Their current terminals, read-only APIs, displays, credential files and account data remain. The inventory now checks current gateway, relay, provisioner, controllers and stop publisher instead of retired prototypes/simulation.

Initial memory observation:4GiB RAM,2GiB swap fully used. Immediately after retirement swap use fell to1525MiB,522MiB became free and available RAM rose to1128MiB. Later samples fluctuate with normal load; memory PSI avg10/60/300 was zero after retirement. No swapoff, cache dropping, forced swap cycling or extra swap file was used. Existing swappiness10 remains.

Disposable cleanup removed97,517,568 allocated bytes: an unused stock PowerShell download archive and an unused temporary test dependency node_modules tree. Open-file/process checks passed. Dependency manifests were retained. No account terminal, credential, SQLite journal, database, recovery backup, historical trade evidence or rollback release was deleted. Disk remains98% used, about1.8GB available; this does not solve expansion capacity.

Audit evidence is under /var/lib/ea-cloud/validation/capacity-retirement-20261204.json, capacity-owned-connections-before/after-20261204.json, capacity-process-baseline-20261204.json and production-disposable-cleanup-20261204.json.

Rollback retirement if required:

```sh
sudo systemctl enable --now ea-xvfb@deriv ea-xvfb@exness ea-xvfb@justmarkets ea-xvfb@rcg ea-xvfb@xm
sudo systemctl enable --now ea-mt5@deriv ea-mt5@exness ea-mt5@justmarkets ea-mt5-api
```

All nine were enabled and active before retirement. Restore monitoring only if intentionally returning to the old topology: remove /etc/systemd/system/ea-engine-inventory.service.d/99-production-capacity.conf, daemon-reload and restart ea-engine-inventory. Never restore stale financial journals.

## Capacity plan

There are7 retained dedicated terminal accounts:4 have original owners,3 await ownership. Every active master and follower, including retained validation terminals, consumes capacity. Measured account homes are~1.94–2.87GiB. The follower terminal's recorded cgroup peak was644,222,976 bytes and its SDK worker peak182,894,592 bytes. Shared pages/cache make sums imperfect; the safe initial planning budget is1GiB per connected account,2GiB OS/control plane and25% spare capacity. Idle PSS measurements do not certify busy-market throughput.

| Hardware RAM | Initial memory planning envelope, all active terminals |
|---|---|
| 8GiB | About4; insufficient for the retained7 with this reserve |
| 16GiB | About10 |
| 32GiB | About22 |

These are planning estimates, not coded account-count limits. Existing admission still uses actual available memory, sanitized image size and disk reserve. CPU, broker behavior, trade bursts and terminal growth can reduce practical capacity. Prior64-client/2-mentor simulations do not certify64 real terminals on this VPS.

Recommended initial controlled cohort:4vCPU,16GiB RAM and120GiB disk, targeting about10 active terminals total. The current machine has2vCPU. With3 retained unowned terminals,10 total leaves7 owned terminals, for example2 mentors and5 followers. More clients require a larger approved cohort/host; they are not blocked by an arbitrary product quota. For~22 terminals plan32GiB RAM, evaluate8vCPU, and at least~160GiB disk. These are engineering estimates, not a provider quote or purchasing action.

The disk calculation preserves existing~55.5GiB of data and rollback assets, budgets3GiB for each additional account plus10GiB logs/staging, and keeps25% headroom. The10-account scenario needs~99.2GiB before rounding up to120GiB. Recalculate with `python3 infra/linux/production-capacity.py --accounts 10`; actual trading-period memory/CPU admission must remain authoritative.

After an owner-approved provider disk enlargement, this VPS currently uses /dev/sda1 ext4. Verify the disk first; only then use:

```sh
lsblk -o NAME,SIZE,FSTYPE,MOUNTPOINTS
sudo growpart /dev/sda 1
sudo resize2fs /dev/sda1
df -h /
free -m
```

These resize commands have NOT been executed. RAM/CPU plan changes may require an approved maintenance restart. Keep financial gates closed during hardware work; do not cycle swap to conceal inadequate RAM.

## Normal authenticated activation

Prepared, not installed: /var/lib/ea-cloud/production-activation/demo.candidate.conf and demo-and-live.candidate.conf. Regenerate using `sudo python3 infra/linux/prepare-production-activation.py`. Neither preparation nor deployment of this code enables execution, signs a grant or clears stops.

Normal settings for both Start and Scanner coordinators:

- EA_BOT_EXECUTION_ENABLED=1 only after owner-approved cutover.
- EA_BOT_AUTHORIZATION_MODE=authenticated.
- EA_AUTOMATIC_LICENSE_ROUTING=1 and EA_SCANNER_EXECUTION_QUEUE=1.
- No EA_BOT_AUTHORIZATION_DEADLINE or bounded owner-demo ExecStart override.
- EA_BOT_LIVE_EXECUTION_ENABLED=0 for demo-only launch;1 on API AND coordinators only for explicitly approved live-account operation.
- Render EA_MT5_MANAGEMENT_ONLY=0, existing external consumer mode/queue and authenticated Cloudflare gateway bindings retained.

The1-hour native grant is an automatically renewed internal lease, not a customer testing window. Normal Start consent persists in the database and is revalidated for ownership, licence, mentor, credentials and risk. Client-configured symbols, sizing and limits remain authoritative; normal profiles contain no BTC-only,0.01-lot,2-position or demo drawdown waiver overrides. Existing original clients' configured0.01/other risk values must not be rewritten merely because they were also used in acceptance. Stale-signal deadlines and idempotency remain permanent protections.

A former status-layer demo-only check has been corrected: live execution status is recognized only with the explicit live deployment flag and exact original-owner gateway proof. With the flag absent/zero, behavior remains closed. Journal, emergency, identity and simulation checks remain. This is nonfinancial regression evidence, not broker certification of live accounts.

Before cutover inspect pending/desired intents and existing account-specific stops; do not replay historical blocked requests. Confirm the live/demo profile matches actual broker account modes and native grant scopes. Retirement of the two operator-maintenance stop files requires owner approval and resolved underlying conditions. Current file reasons are execution-not-approved and cleanup-not-approved; account-specific emergency/risk stops are separate and must remain effective. No routine client Start should require a developer to sign a one-hour approval after normal production is enabled.

## Remaining exact requirements

1. Owner approval of hardware and target simultaneous mentor/follower cohort; authorize required downtime. No infrastructure has been purchased or migrated.
2. External alert destination: existing services report configured=false and zero confirmed deliveries. Supply /etc/ea-cloud/alerts.env privately using sudoedit with EA_ALERT_WEBHOOK_URL and optional EA_ALERT_TOKEN. Approve an actual delivery verification to the designated recipient; do not send secrets in chat.
3. Offsite recovery binding: the scheduled service reports configured=false because RESTIC_REPOSITORY and RESTIC_PASSWORD_FILE are absent. Supply the intended existing repository, root-only password file and any provider credentials in /etc/ea-cloud/offsite.env through a secure terminal. Do not repeat the database migration or completed local backup/restore work. A unit's exit0 alone does not prove an offsite copy exists; destination access and recovery evidence must be verified once configured.
4. One explicit production cutover decision: demo-only or demo-and-live, authorized owners/accounts, existing risk settings, and which resolved operator-maintenance latches may be retired. Original account-owner authentication and each client's own Start/Execute confirmation remain mandatory; platform approval never fabricates their consent.

After these requirements pass, install the reviewed profile on both coordinators, set the matching API flag, keep source/licence routing intact, confirm real worker readiness and retire ONLY approved maintenance latches. Preserve account-specific stops. Financial execution remains disabled now. No completed copy/scanner trading acceptance needs to be repeated.
