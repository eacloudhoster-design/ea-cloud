# PR192 continuation: reclaimed capacity and private operational binding

The progressive launch approval for authenticated demo and live accounts remains valid. No additional launch approval, broker trade, customer record change, licence change, UI change or infrastructure purchase is requested or performed.

## Completed on the VPS

- Pruned only unreferenced pnpm store metadata/packages using `pnpm store prune`; live installed dependencies are retained.
- Verified three registry entries (deriv-demo, xm-demo, rcg-demo) are awaiting_owner, broker-connected, AutoTrading off, zero positions/pending orders and no active execution worker. Stopped their display, terminal, read-only API and standby units. All account directories, credentials and identities remain. Removed their readers from the development boot target and health-monitor inventory, preserving every owned connection. They remain retained validation accounts, not customer-account reassignment or deletion.
- Compressed the inactive, unreferenced bridge development lab into `/var/backups/ea-cloud/retired-development/bridge-lab-20261205.tar.gz`, mode0600. Verified all4111 regular files byte-for-byte and symbolic-link targets, then reclaimed the original unused tree. Archive SHA256:46a6a42b6c99d5d5f26d9c14acaa82b17af15def4a53ff7da7e7945db7bd01f6. Net recovered1,307,660,288 bytes. Existing recovery archives and customer terminals were not deleted.
- Verified the four original owned accounts remain broker-connected, AutoTrading off, zero positions and pending orders. Financial orders submitted:0.
- Observed free disk3.11GB, available memory1.74GB, swap use about1.0GiB (down from1.56GiB), and one-minute load1.53 on2 CPUs. Baseline resource admission passes at that observation; it is re-evaluated continuously and the worker driver adds exact image size for each allocation. This is not a guarantee that unlimited accounts fit or that every future request will be admitted.
- Installed `/usr/local/sbin/ea-cloud-production-config` and the pinned email adapter release `/opt/ea-cloud/releases/production-ops-config-20261205`. The email timer is installed but disabled. No SMTP credential, remote repository or provider identity has been invented.
- Corrected an additional admission gap: first-boot Wine files grow beyond the sanitized image. New-terminal admission now retains the2GiB management disk reserve AFTER at least2GiB Wine expansion plus actual image size. The pre-claim consumer budgets this too. Current baseline reserve passes for retained accounts, but NEW terminal creation remains deferred because that larger growth budget does not fit. This does not stop existing accounts or impose a registered-account quota. Native driver/consumer are pinned to `/opt/ea-cloud/releases/production-resource-admission-20261205/`; the previous pinned release/config remains available for rollback.

Evidence: `/var/lib/ea-cloud/validation/UNOWNED_VALIDATION_RETIREMENT_20261205.json`, `RETIRED_LAB_ARCHIVE_20261205.json` and `capacity-owned-connections-post-retirement-20261205-20261204.json`. The last name retains the older checker’s date convention; its internal timestamp is the current verification. Private rollback configuration is retained under `/var/lib/ea-cloud/production-preparation-20261204/`.

## Exact owner commands: email

Run in a private SSH terminal on this VPS:

```sh
sudo /usr/local/sbin/ea-cloud-production-config email
```

Enter an authorized Gmail sender address, then its16-character Gmail app password in the hidden prompt. The recipient is fixed to the requested `eacloudhoster@gmail.com`. This is an operational sender credential, not an EA Cloud customer password. Existing bindings are privately backed up before replacement. Credentials never appear in command arguments, process output or chat. No manual browser-cookie extraction is involved.

Then authorize delivery by running:

```sh
sudo systemctl start ea-engine-email-alerts.service
sudo systemctl enable --now ea-engine-email-alerts.timer
sudo cat /var/lib/ea-cloud/monitor/email-alert-delivery.json
```

Confirm the operational message reaches the inbox. `configured:true` alone is insufficient: look for a positive confirmed_deliveries count and delivery_verified:true, then confirm actual receipt. The transport uses certificate-verified implicit TLS465 and a durable retry outbox; it does not alter execution controls. If there is no current alert, the adapter does not manufacture a critical incident just to force delivery. Diagnose transport privately; do not paste secrets or authentication transcripts in chat.

## Exact owner commands: offsite

Use an existing/approved remote HTTPS restic repository, with a dedicated restricted bucket/prefix or REST identity. No purchase or new provider account is performed by these commands.

```sh
sudo /usr/local/sbin/ea-cloud-production-config offsite
```

Enter the remote S3/REST URL without embedded credentials. Choose `existing` for an already initialized repository and supply its actual encryption password in the hidden prompt. Choose `new` ONLY for an approved empty repository using the independently prepared local password. Supply restricted provider credentials in hidden prompts. An existing key is privately retained before replacement. Escrow the repository encryption password in the owner’s secure password manager separately from the VPS and backup bucket; without it, encrypted backups cannot be recovered.

For an already initialized repository, proceed directly to verification. ONLY for an approved empty NEW repository, initialize it explicitly:

```sh
sudo systemd-run --unit=ea-offsite-initialize --wait --collect --pipe -p EnvironmentFile=/etc/ea-cloud/offsite.env /usr/bin/restic init
```

Then verify remote backup AND recovery:

```sh
sudo /usr/local/sbin/ea-cloud-production-config verify-offsite
sudo systemctl start ea-offsite.service
sudo systemctl enable --now ea-offsite.timer
sudo cat /var/lib/ea-cloud/monitor/offsite-recovery-verification.json
```

`verify-offsite` checks access, uploads existing local archives (no database migration or repeated local snapshot), runs restic repository check and restores the newest existing consistent SQLite/credential recovery bundle into a new0700 validation directory. It compares its SHA256 with the local bundle. It never initializes/prunes/deletes repositories, overwrites live state or starts restored workers. Errors are sanitized; no provider credential is printed. The small restored validation bundle is retained for audit. This verifies bundle recovery, not a measured full-host disaster-recovery RTO.

## Activation after the missing credentials are supplied

External email delivery and remote recovery remain unverified until the commands above succeed. These are the remaining essential owner inputs; platform launch scope is already approved. Execution gates remain closed while those bindings are absent. After verification, recheck current resource reserve, original ownership/licence/mentor routing, client intent, broker modes, unresolved journals and account-specific stops. Apply the already prepared normal demo-and-live profile to both coordinators and match the Render live-account flag; retire only the approved operator-maintenance stops. Preserve account-specific emergency/risk stops. No completed trading acceptance needs repeating and no live-money test is needed.

## Retirement rollback

Restore the lab only if needed for development, with its services stopped:

```sh
sudo sh -c 'cd /var/backups/ea-cloud/retired-development && sha256sum -c bridge-lab-20261205.tar.gz.sha256'
sudo tar -xzf /var/backups/ea-cloud/retired-development/bridge-lab-20261205.tar.gz -C /var/lib/ea-cloud
```

The checksum must pass before extraction. Restore its original private ownership/modes from the archive. No lab service is automatically enabled.

To restore the retained validation terminals deliberately, restore the saved development target and readiness inventory, then enable their previously enabled standby services and start the display/terminal/read-only units. Exact prior enable states and unit names are in `UNOWNED_VALIDATION_RETIREMENT_20261205.json`; this is separate from original customer accounts. Recheck resources before doing so. Normal client registration/provisioning continues to use actual capacity, not this fixed historical validation set.
