# Final offsite binding following PR194

## Completed nonfinancial verification

Current Gmail sender configuration matches a positive durable SMTP receipt:4 confirmed deliveries,0 pending at the recorded check. Owner also confirmed inbox receipt. Evidence: `/var/lib/ea-cloud/validation/EMAIL_DELIVERY_ACCEPTANCE_20261205.json`. No credential is printed or committed. Automatic email timer remains enabled.

Fresh checks: all four original owned MT5 accounts broker-connected and flat with AutoTrading off; database query succeeded,6 client connections including diagnostic connection against17 ordinary slots; no pending Start/Stop commands and no desired-running runtime. Official website and API serve PR194 mainc8f121e27e99daec8bd538af9aecd9b026a64b03, health and database-readiness endpoints pass. Current VPS baseline resource check passes at the recorded sample (~3.11GB free disk,1.66GB available RAM, load1.29/2CPUs). New-terminal creation still defers when image plus Wine first-boot growth and management reserve do not fit; existing accounts are not evicted. These are nonfinancial checks, not repeated trading acceptance or a claim of live-account broker certification.

Both coordinators use authenticated authorization and have no effective `EA_BOT_AUTHORIZATION_DEADLINE`. Normal demo-and-live profile is prepared. Financial flags remain0 and emergency stops remain asserted until remote backup/recovery passes. Stop-file reasons now accurately state the unresolved offsite condition, rather than suggesting launch approval is missing. Production scope and existing-VPS rollout are ALREADY approved. Mandatory dynamic mentor comments, copied-trade behavior, Scanner market execution, original ownership/licences and risk policies remain unchanged.

## Selected offsite route: free private Backblaze B2 bucket

Backblaze publishes the first10GB storage free and signup without a credit card: [pricing](https://www.backblaze.com/cloud-storage/pricing), [signup](https://www.backblaze.com/sign-up/s3). The current local backup source is about7.3GiB before restic deduplication/metadata. The initial copy may fit; do not promise unlimited free retention. No account/bucket has been created remotely and no payment method or paid usage is authorized. Preserve all local backups.

Required owner steps in the Backblaze dashboard:

1. Sign in/create a B2 Cloud Storage free account and verify its email. Do not add a payment method or upgrade a plan.
2. Under **B2 Cloud Storage → Buckets → Create a Bucket**, choose a unique name such as `ea-cloud-recovery-0352e4fd`; set **Files in Bucket Are: Private**. Use a dedicated empty bucket for this repository; retain normal restic-compatible object deletion for locks. No public access, CDN or event-notification integration is needed. Record the bucket's displayed **S3 Endpoint**; copy it exactly, including its region. Suggested bucket name is stored privately in `offsite-b2-proposal.json`; it is a proposal, not remote provisioning evidence.
3. Under **Application Keys → Add a New Application Key**, name it `ea-cloud-vps-backup`, restrict it to that bucket, select **Read and Write**, and restrict the filename prefix to `production/`. Enable **Allow List All Bucket Names** if required by the S3 integration. This permits bucket-name discovery, not reads of other buckets' objects. Restic needs object deletion for its transient locks; the scheduled runner never prunes or forgets backups. Save **keyID** and **applicationKey** privately; do not use the account master key. See [Backblaze's restic guide](https://help.backblaze.com/hc/en-us/articles/4403944998811-Quickstart-Guide-for-Restic-and-Backblaze-B2-Cloud-Storage) and [S3-compatible keys](https://www.backblaze.com/docs/cloud-storage-s3-compatible-app-keys).
4. Under **Caps & Alerts → Edit Caps**, clear **No Cap** and set paid-spend caps to **$0** for storage/downloads and transaction categories. Keep cap alerts enabled to the owner's email. If the dashboard does not accept zero-spend/free operation, stop before enabling billing and report the exact setting. [Provider cap instructions](https://www.backblaze.com/docs/en/cloud-storage-create-and-manage-caps-and-alerts). Free-allowance exhaustion must produce an operational alert/failed backup, not an unauthorized purchase.

## Exact private VPS commands

The installed root-only helper validates the Backblaze hostname and constructs the repository URL. It reads keys through hidden prompts, stores private0600 files and never puts secrets in argv or chat.

```sh
sudo /usr/local/sbin/ea-cloud-production-config offsite-b2
```

Enter the displayed S3 Endpoint, private bucket name and the two restricted keys. For the dedicated EMPTY bucket select **new** to use the already prepared high-entropy restic password. For an existing initialized restic repository select **existing** and supply its actual password; do not initialize over it.

Before initializing a new repository, escrow `/etc/ea-cloud/recovery-keys/offsite.password` in the owner's secure password manager through the private SSH session. Do not paste it into chat. This independent encryption password is essential for recovery if the VPS is lost; the bucket keys alone cannot decrypt the backup. The helper retains prior bindings privately before replacement.

ONLY for the dedicated new repository:

```sh
sudo systemd-run --unit=ea-offsite-initialize --wait --collect --pipe -p EnvironmentFile=/etc/ea-cloud/offsite.env /usr/bin/restic init
```

For either a successfully initialized new repository or an existing one:

```sh
sudo /usr/local/sbin/ea-cloud-production-config verify-offsite
sudo systemctl enable --now ea-offsite.timer
sudo cat /var/lib/ea-cloud/monitor/offsite-recovery-verification.json
```

The verification uploads EXISTING local backups, checks the repository, restores the newest existing consistent recovery bundle into a new0700 audit directory, and compares SHA256. It also refreshes the host monitor's offsite-status file after successful recovery, avoiding a duplicate immediate upload. It does not repeat a database migration/local backup, delete retention, overwrite live files or start a restored worker. All three booleans `remote_backup_verified`, `repository_check_passed` and `consistent_bundle_restore_verified` must be true. The initial upload may take time; do not treat command acceptance or timer enablement as backup evidence. Keep both encryption-password escrow and remote credentials available privately; never post either.

## Remaining agent-owned cutover after credentials

Revalidate current SMTP receipt, remote backup/restore, resources, unresolved journal holds and stopped/no-pending intents. Match Render's approved live-account flag with both normal authenticated coordinators. Apply the prepared demo-and-live profile, retaining signed renewable native leases, account isolation, original licence routing and all client risk settings. Retire only reviewed operator-maintenance stops; preserve account-specific risk/emergency latches. Confirm real worker-ready status on genuine authenticated client Start; do not generate financial test orders. Existing broker acceptance and mandatory mentor-specific comment evidence are sufficient and are preserved. No new launch approval is required.

The only essential external input now is ownership of the offsite account/bucket and its private restricted credentials. No such credential is available through the connected infrastructure tools. Platform financial activation cannot truthfully be reported before verified remote recovery.
