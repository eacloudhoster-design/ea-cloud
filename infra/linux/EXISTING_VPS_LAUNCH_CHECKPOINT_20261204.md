# Existing-VPS launch preparation

Owner decision: launch progressively on the existing VPS, support authenticated demo AND live accounts, no arbitrary registration/account/subscription quota and no purchases. This supersedes the earlier requirement for an up-front hardware purchase. It does not supersede physical admission, original owner consent, broker/risk checks or the instruction to resolve critical activation blockers. No additional platform-scope confirmation is requested.

## Changes deployed without financial execution

`resource-admission.py` checks measured disk, MemAvailable and one-minute CPU load before new dynamic slot identity creation. Disk requires exact image bytes plus at least2GiB reserve; memory requires at least1GiB for the new account plus512MiB management headroom; load above CPU count defers new provisioning. These are resource reserves, not numbers of permitted clients. Existing management and Stop/closure processing do not call this admission gate and are not stopped by it. The OS can still exhaust resources if growth goes unchecked: this guard reduces risk and cannot guarantee survival after disk or memory exhaustion.

The enrollment consumer checks baseline host reserves BEFORE claiming a queued request. Under pressure it emits `provisioning_capacity_deferred`, `queue_claimed:false` and exits successfully. Existing periodic polling resumes admission when resources recover; original request expiration/security still applies. Exact image size is rechecked in the serialized worker driver. A race or partial driver failure remains held for reconciliation, never blindly retried. Original encrypted credentials, account data and requests are preserved.

The inventory adds resource-admission reasons to its existing durable infrastructure alert outbox. The monitor reports degradation with exit1 intentionally; that is an operational alarm, not a worker crash. No accounts are evicted or existing trades closed to free resources. No marketing/subscription limit has been added.

Installed files: `/opt/ea-cloud/releases/production-resource-admission-20261204/`. The private provisioner driver path/hash, inventory drop-in and consumer drop-in point at this release. Gateway/controllers/SDK/MT5 terminals remain on their previous working releases. No customer schema or records changed.

## Verified results and remaining blockers

Five focused admission/queue tests and25 provisioning regression cases passed; no broker trading test repeated. Production preflight observed about1.80GB free disk,1.15GB available RAM and load4.31 on2 CPUs. All three new-account resource checks fail. Even the2GiB baseline disk reserve fails before adding an image. Existing evidence puts sanitized-image-plus-reserve near2.35GB; actual image size remains authoritative at allocation. Core gateway and private provisioner remain active. Successful new consumer invocation logged capacity deferral without queue claim. Upgrade reasons are durably queued, but external email delivery is not configured.

Normal authenticated demo/live candidate configuration already exists. No temporary account IDs, BTC-only scope, fixed test sizing, two-position testing override, temporary drawdown waiver or customer one-hour window is introduced. Original client settings stay intact, even where their chosen values match old test limits. The3600-second automatically renewed native authorization lease remains a permanent credential lifetime, not a developer acceptance window.

Critical blockers to enabling financial execution today:

1. Current disk and memory reserves are insufficient and CPU is saturated. Disposable caches were already reduced; remaining small caches cannot establish reliable expansion headroom. No important data, backup, connected terminal or rollback release is deleted. A limited launch on existing hardware still needs enough measured operational reserve for the accounts activated. An owner-approved retention/archival decision or a later resource upgrade can resolve this; neither an arbitrary account quota nor disabling reserve checks is a substitute.
2. Administrator notification cannot reach `eacloudhoster@gmail.com` until an authorized SMTP sender/app password or existing approved webhook transport is privately bound. PR191's prepared SMTP adapter remains inactive. The destination address is not a sending credential.
3. Offsite recovery has no destination/provider credentials or verified remote restore. A private encryption password and templates are prepared; local backups are preserved. Do not represent an unbound timer as verified offsite protection.

Both financial flags remain0 and operator stops remain asserted. Supporting both account modes is implemented/prepared, but financial execution is NOT activated. Platform scope and progressive rollout are approved; the remaining blockers are resources and missing external operational credentials, not another routine owner approval request. Live-money test orders are neither needed nor authorized.

## Rollback resource deployment

```sh
sudo cp /var/lib/ea-cloud/production-preparation-20261204/provisioner-before-resource-admission.json /etc/ea-cloud/private-provisioner/config.json
sudo cp /var/lib/ea-cloud/production-preparation-20261204/inventory-before-resource-admission.conf /etc/systemd/system/ea-engine-inventory.service.d/99-production-capacity.conf
sudo rm /etc/systemd/system/ea-provisioning-intent-consumer.service.d/zzzzzzzzzzzz-resource-admission.conf
sudo systemctl daemon-reload
sudo systemctl restart ea-private-provisioner
```

These commands only restore the previous admission/monitor wiring. They do not change terminals, ownership, journals or execution stops. Do not remove admission merely to force an unsafe new account installation. Retain this checkpoint and private rollback configuration.
