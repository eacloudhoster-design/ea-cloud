# Production fleet preparation following PR190

No completed broker acceptance is repeated. Copying and Scanner comments remain broker-confirmed under the existing evidence. No execution flags, live-account permission, emergency stop, owner binding, licence, UI or risk policy is changed by this preparation. Fleet estimates count masters AND followers, including retained validation terminals. Capacity is an engineering estimate, never a product account quota.

## Current capacity

Observed 4 December: 2vCPU, 3915MiB RAM, about1122MiB available; 2047MiB swap with1563MiB used; root filesystem58GiB,98% used, about1.7GiB available. PR190 already retired nine obsolete services and removed97.5MB of disposable caches. Do not repeat that cleanup or delete terminals, credentials, journals, backups or rollback releases. Seven retained dedicated terminals consume approximately1.94–2.87GiB disk each. Four have verified original owners; three are retained validation accounts. No additional account installation is safe under the current disk reserve. This is an infrastructure admission problem, not a software account limit.

Budget1GiB/account,2GiB/node base and25% RAM reserve, giving ten terminals per16GiB node. This includes startup/reconnection allowance above observed roughly350–430MiB/account PSS+SwapPSS, rather than extrapolating idle RSS. Validate simultaneous initialization, broker data bursts and order workload before raising density. CPU minimum4vCPU/node; shared CPU variability can require dedicated cores. Use x86-64: the existing Windows MT5/Python SDK runs through Wine, not natively on Linux or ARM.

## Capacity and estimated monthly costs

Each worker node: minimum4vCPU/16GiB/120GiB SSD; the quoted CPX42 reference provides8 shared vCPU/16GiB/320GiB. Fresh nodes require roughly3GiB/account plus image, logs and staging; preserve all existing55.5GiB on the current host. Each multi-node estimate includes ONE unassigned warm spare; this is headroom, not automatic failover already implemented.

| Connected terminals | Active worker nodes | Active RAM / minimum vCPU | Warm spares | Worker compute + spare + backup allowance/month |
|---:|---:|---:|---:|---:|
|10|1|16GiB /4|0|€79.49|
|25|3|48GiB /12|1|€287.96|
|50|5|80GiB /20|1|€426.94|
|100|10|160GiB /40|1|€774.39|
|500|50|800GiB /200|1|€3,553.99|

Calculation: €69.49/worker-month and €10/month backup allowance. Source: [Hetzner published June2026 price schedule](https://docs.hetzner.com/general/infrastructure-and-availability/price-adjustment/), Germany CPX42, excluding IPv4 and VAT. These are budget references, not reserved stock or a current checkout quote; region/availability/prices require confirmation before approval. [The live cloud page](https://www.hetzner.com/cloud/) currently marks the cheaper cost-optimized family unavailable; do not base launch on that family. Existing Linux/Wine has no added Windows-server licence in these estimates; native Windows requires a separate licensing/support assessment.

The table is NOT an all-in platform bill. Add existing Render/Aiven/Cloudflare charges, applicable tax, IPv4, overage and operational support. At25+ terminals budget two separate8GiB control nodes, provisionally2×€35.49=€70.98/month using the published CPX32 price, plus the database plan actually selected. Thus worker+backup+two-control-node subtotals become €358.94/€497.92/€845.37/€3,624.97 for25/50/100/500. At500, database throughput, queue retention and recovery headroom require measured sizing; do not describe this subtotal as a guaranteed500-account production solution. Backup allowance is an estimate, not a storage quote: actual retained compressed snapshot size/change rate must be measured. No infrastructure has been bought or migrated.

Run `python3 infra/linux/fleet-capacity.py` to reproduce all worker subtotals. Override prices explicitly when quotations change. Existing `production-capacity.py --accounts 10` includes preserved current disk data. No planner performs enrollment or changes admission.

## Multi-VPS: reuse the engine, extend placement

The existing architecture can be sharded without replacing MT5 execution, license routing, comments, risk policies or journals. It is NOT currently a drop-in multi-host deployment:

- `vps-mt5-service/account_dispatch.py` accepts dedicated loopback HTTP worker origins only. Preserve that protection; never allow arbitrary external worker URLs.
- `observer-vps.ts` requires all assignments to match one configured gateway origin. Retain this stable public facade and place a node router behind it.
- Enrollment/provisioning assumes local systemd, prefixes and encrypted credentials. A scheduler must select a node and perform the existing local enrollment there.
- Current database ordinary-connection budget is17 (20 total minus3 reserved). Cloning every controller/copier on every node will exhaust it. Keep queue coordination centralized with bounded pools; worker nodes communicate over authenticated RPC rather than opening their own full controller pools. Consider transaction pooling for compatible short transactions, keeping LISTEN/advisory/session-lock connections separate. Do not migrate databases or change Aiven plans without approval.

Fresh read-only database sample at21:35:40UTC:8 client connections including the diagnostic connection. Background processes are counted separately and do not represent consumed ordinary client slots. No connection exhaustion was observed in this sample; remaining capacity fluctuates. This supports centralizing coordination before adding nodes, not multiplying per-service pools across50 nodes.

Required extension contract before a second node is used:

1. Trusted operator-enrolled node identities and private TLS/mTLS or WireGuard connectivity. No publicly exposed native worker ports; no end-user supplied node URLs. The node-local router still forwards to loopback workers.
2. Durable account-to-node placement keyed by tenant, verified login/server and owner. One authoritative lease/fencing epoch per account. Include the epoch in dispatch and validate it at the node; expiry closes execution. Failover must fence the old node before activating another.
3. Route account status, worker lifecycle, execution and reconciliation through that placement. Keep original authenticated owner checks and licence-to-mentor matching; never load-balance the same account across independent journals.
4. Central queue fan-out with account-isolated lanes, bounded parallel RPC and priority management events respecting order. Stop fences queued entries across nodes. A disconnected account must not hold unrelated lanes. Persistent SDK journals and account-position mappings remain authoritative.
5. Planned movement transfers an integrity-checked consistent journal and broker reconciliation while execution is stopped. No replay of historical entries. Unplanned recovery reconciles account orders/deals and uncertain intents before any retry; a missing journal must not cause a fresh duplicate execution.
6. Nonfinancial multi-node transport, fencing, node-loss and Stop-race tests before actual multi-host activation. Current single-host and simulated-client tests do not certify the remote transport.

This preparation documents the required adapter; it does not claim to have deployed federation on unavailable VPSs. At10 terminals an approved single-node enlargement is the least disruptive first cohort. At25+ use nodes to bound failure impact. At100–500, consider larger dedicated x86 hosts divided into fenced worker shards if approved quotes reduce cost; losing one large host has a larger account blast radius. Avoid purchasing fifty small nodes before density and control-plane throughput have been validated.

## Reduce per-account footprint safely

- Keep obsolete broker prototypes retired. Do not run a second reader/SDK unnecessarily when the existing execution worker can provide its proven read-only status API; verify lifecycle handover before disabling anything.
- Maintain separate prefixes, credentials and journals per account. Sharing installed read-only binaries/base image pages is possible; sharing mutable profiles/login sessions is not.
- Configure future sanitized templates with bounded bars/history, no unused charts/EAs/indicators, and only required symbols subscribed. Never unload master observation or symbols required for active-position management. Test broker reconnect and symbol resolution before adopting a smaller template.
- Share a headless display only after isolation and crash impact are tested; displays are small compared with terminal/Windows-Python memory. Avoid additional desktop sessions/browser tools on execution nodes.
- Use existing deduplicated restic offsite storage and defined local retention after recovery verification and owner approval; no historical archive deletion is performed here. Do not turn off swap to hide pressure.
- Treat flat stopped accounts as candidates for managed cold standby only after automatic wake/reconnect has passed and the user-facing connection contract remains true. Accounts with copied positions must retain management and protection. No existing account is disconnected in this preparation.

## Email alerts: proposed destination prepared, not enabled

Destination: **eacloudhoster@gmail.com**. `engine-email-alerts.py` combines existing sanitized host/engine monitoring, uses a separate durable outbox, implicit TLS465, verified certificates, private password file, bounded retries and delivery receipts scoped to configuration. SMTP acceptance is transport evidence, not proof of inbox receipt. Ambiguous SMTP acknowledgement can produce a duplicate alert; it cannot execute a trade. Existing webhook outboxes are preserved.

Private examples staged in `/var/lib/ea-cloud/production-preparation-20261204/`. Needed: an authorized SMTP sender and its app password (or approved existing sender transport). Application Gmail configuration is not automatically copied out of Render. Supply privately, never in chat:

```sh
sudo install -m 600 infra/linux/production-alerts.env.example /etc/ea-cloud/email-alerts.env
sudoedit /etc/ea-cloud/email-alerts.env
sudo python3 - <<'PY'
import getpass,os
p='/etc/ea-cloud/recovery-keys/alert-smtp.password'
fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
with os.fdopen(fd,'w') as f:f.write(getpass.getpass('Authorized sender app password: ')+'\n')
PY
```

For Gmail, enter the16-character app password without grouping spaces. Do not overwrite an existing secret casually. Install script, `operations.py` and `engine-alerts.py` together into a root-owned immutable release; pin the prepared service ExecStart there. Load EnvironmentFile through systemd, not shell `source` of untrusted input. Initially omit `--send` and run the service once to validate configuration. After explicit delivery authorization, restore `--send`, install the prepared timer and enable it. Confirm a real degraded/recovered message reaches the destination and inspect `/var/lib/ea-cloud/monitor/email-alert-delivery.json`. Do not manufacture an alert by weakening security. No timer or email sending is enabled now.

## Offsite backup and recovery: secure binding prepared

The existing local snapshot uses SQLite backup APIs and includes encrypted enrollment credentials, identities, systemd credential host key and pinned runtimes. Terminals are recreated from the verified template; broker reconciliation remains required. Local backup and restore evidence is retained; no migration or repeated local snapshot is run.

A new high-entropy root-only `/etc/ea-cloud/recovery-keys/offsite.password` is prepared only if absent. It is NOT recoverable from an encrypted repository without separate escrow. Store it in the owner's secure password manager/recovery vault through a private terminal procedure, never chat, and separately from the repository and VPS. Local archives contain secrets and require private ACLs; restic encrypts them remotely. Use a separate backup provider/account or independently credentialed bucket to reduce shared-failure risk.

Needed: existing/approved HTTPS S3 or REST restic repository, restricted provider credentials, owner-held key escrow. No provider account/bucket has been created. Configure:

```sh
sudo install -m 600 infra/linux/production-offsite.env.example /etc/ea-cloud/offsite.env
sudoedit /etc/ea-cloud/offsite.env
sudo install -d -m 700 /var/cache/ea-cloud-restic
```

Use `s3:https://<endpoint>/<dedicated-bucket>/<prefix>` or `rest:https://<host>/<repository>` without credentials embedded in URL. Existing `ea-offsite.service` securely reads that EnvironmentFile. Have the repository owner initialize a NEW repository explicitly through a private systemd environment using `restic init`; never initialize over an existing repository or print credentials. Then `sudo systemctl start ea-offsite.service`. It backs up `/var/backups/ea-cloud`, not live SQLite files. Inspect `offsite-status.json`, verify an actual remote snapshot and `restic check`, then restore a chosen snapshot into a separate0700 recovery directory with enough disk. The current VPS lacks room for a full restore; use approved spare storage/host. Verify archived checksums, manifest and snapshot SQLite quick_check. Do not run restored workers or overwrite active journals.

Recovery sequence: assert all stops and execution flags off; recover the pinned code/config plus credential host key with original file owners/modes; rebuild terminal images from the verified template; restore correct account identities and latest consistent journals; verify owner/tenant bindings, broker positions/orders/deals and uncertain intents; only then request approved execution restoration. Never replay old queue entries or restore an older journal over a running account.

Target policy for approval: daily offsite snapshots plus post-configuration-change backup,30 daily/12 weekly/12 monthly recovery points. This is a proposed retention policy, not an automatic `forget/prune` operation. The existing runner deliberately does not initialize or delete repositories. Recovery-point objective is at best the last successful snapshot; a24-hour schedule is not zero trade-journal loss. Require tighter journal checkpoint replication/reconciliation and measured recovery time for a500-account fleet. Do not promise an untested RTO/RPO.

## Remaining production gates

1. Approve capacity cohort, provider quotation and maintenance window. Current4GiB/98%-full host is not launch capacity.
2. Bind authorized alert sender, approve delivery verification and confirm receipt at the proposed address.
3. Bind offsite repository/credentials, escrow the independent key, and verify remote recovery on adequate separate storage.
4. Implement/test the node-placement adapter before multi-VPS launch; enlarge database connection/throughput budget only if measured central load requires it, with approval.
5. Approve actual production cutover for demo AND live accounts once gates pass. Apply the already prepared normal authenticated profile, not acceptance windows or demo drawdown exceptions. Preserve all client-configured risk, ownership/licence checks, account stops and execution fences. Each owner still connects/authenticates and presses Start/Execute normally. No live execution is enabled by this work.

Rollback: the engine remains on PR190/current pinned releases. These new planner, SMTP adapter and templates are inactive. Remove an installed email timer/service only if deliberately enabled later; retain its outbox. Reverting these preparation files needs no trading journal or customer-data change.
