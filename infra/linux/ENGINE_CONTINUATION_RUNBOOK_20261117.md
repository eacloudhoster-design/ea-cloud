# Private MT5 engine continuation

The latest account-enrollment and hosted-backend continuation is documented in `ENGINE_CONTINUATION_20261117.md`; use its current component paths and integration contract.

This supersedes historical provisioning documents' implementation/deployment status. Check ENGINE_DEPLOYMENT_20261117.json for observed status. Code and non-trading acceptance do not establish successful broker order execution.

The immutable release includes the existing accepted management backend with bounded engine overlays, root ownership consumer, dynamic provisioner, independent UID/home/Wine prefix per account, hot account gateway and durable account journals. Standby workers permanently deny SDK initialization; they may coexist with the original read-only SDK controllers. Execution requires exclusive handover, exact original ownership, reviewed per-account policy, short-lived signed authorization and existing emergency controls. The management deployment always disables financial ingestion and the financial signal worker.

## Enrollment contract

The existing authenticated backend contracts remain:

* Client: `/api/app/mt5-provisioning/requests`, `/api/app/mt5-accounts`.
* Mentor: `/api/admin/mt5-provisioning/requests`, `/api/admin/mt5-accounts`.
* Provision POST: `requestKey` UUID, `broker` (`deriv`, `exness`, `justmarkets`, `xm`, `rcg`), exact string `login`, `server`, `password`, `accountRole` (`follower` client, `master` mentor), `accountMode` (`demo` or `live`), `ownershipConfirmed:true`.
* After fresh broker verification, account POST accepts `login`, `server`, `password`, optional `broker`. The authenticated session supplies owner ID; clients cannot nominate another owner. GET account list and `/:id/status` return safe metadata. Credentials travel only through the authenticated private origin and encrypted database/private host configuration.
* Poll request status; `awaiting_verification` requires account connection verification. Never retry an uncertain provisioning request with a new request key. `/:id/disconnect` preserves journals and blocks a retained allocation rebind.

The root enrollment timer consumes linked, freshly proven original inventory. No original owner is synthesized from a VPS alias. Each owner may have multiple independently assigned receiving accounts. Copy fan-out requires an explicit owned execution session for each receiving account plus original linked inventory, active licence, mentor policy and global copying preference. Broker symbol mappings and final risk controls remain per account. The legacy selected-account interface remains available; additional accounts use canonical pair names resolved by their own approved worker mappings. The inventory also verifies multiple mentor sources without relying on the legacy signed-32-bit login table. Legacy UI selection of a source login beyond that table's range reports its schema limitation; inventory-backed observer routing supports those logins.

## Operations

The current immutable component releases are:

```sh
MAIN=/opt/ea-cloud/releases/engine-95a0468c7403
EXEC=/opt/ea-cloud/releases/engine-execution-6fee8fb2bcd9
OPS=/opt/ea-cloud/releases/engine-copier-6fee8fb2bcd9
RECOVERY=/opt/ea-cloud/releases/engine-ops-44c62b1201f4
```

Confirm the configured recovery path with `systemctl show ea-engine-state-backup -p ExecStart`. Do not point services at a mutable checkout.

```sh
systemctl status ea-engine-gateway ea-engine-management ea-private-provisioner ea-readonly-account-relay
systemctl list-units 'ea-engine-standby@*' 'ea-engine-worker@*'
systemctl status ea-execution-gates ea-engine-enrollment.timer ea-engine-inventory.timer ea-engine-alerts.timer
journalctl -u ea-engine-enrollment -u ea-engine-gateway --since '-15 minutes' --no-pager
cat /var/lib/ea-cloud/monitor/engine-status.json
/opt/ea-cloud/infra/linux/.venv/bin/python "$OPS/infra/provisioning/engine-enrollment.py" --consume-owned-inventory
```

The private authenticated router exposes `/healthz`, `/observer/workers`, `/observer/receiving-sessions`, per-account `/observer/account-status`, `/observer/account-capabilities`, `/observer/sync-position`, `/observer/sync-pending` and advisory `/observer/size-position`. Do not expose router tokens to browsers. Root-published routing includes separate account tokens; the API receives only sanitized assignment origins and its gateway credential. Enrollment hot reloads routing without restarting other accounts.

## Explicit user-controlled execution

Do not invoke an execution session merely to test deployment. First authenticate the original owner and link their account. Review that account's protected `account.json` and `owner-binding.json`: correct demo/live mode, `risk_policy.tenant_id` equal to `client:<original-id>`, allowed source routing roots, approved symbol mapping, volume/exposure/trade/drawdown limits, quote freshness/clock offset and broker-specific pending expiration mapping. Risk-percent sizing requires approved cap, stop and positive cost reserve. Do not reset a journal to remove a hold.

Assign `risk_policy.symbol_map` explicitly for broker suffixes (for example `{"EURUSD":"EURUSDm"}`); `allowed_sources` must contain the exact resulting broker symbol. Additional receiving accounts use their own maps rather than another account's selected symbol. Source routing roots are SHA256 of compact JSON `[mentorId, sourceLoginString, sourceServer, "*"]`.

The observed broker clock offset is **broker timestamp minus UTC**. On 2026-11-16, JustMarkets, XM and RCG ticks were approximately +7200 seconds; Deriv and Exness were approximately UTC. Verify a fresh sample for the account and session before approving `quote_clock_offset_seconds`; do not assume these observations cover daylight-saving changes. Pending expiry mappings are follower offset minus source offset. No offset or risk policy was automatically approved.

An authorized operator must independently review emergency-stop state and terminal trading settings. This runbook does not clear either stop. Session start refuses active stops. Start only during an explicitly authorized user-controlled session:

```sh
/opt/ea-cloud/infra/linux/.venv/bin/python "$OPS/infra/provisioning/engine-controller.py" start --alias ACCOUNT_ALIAS --scope connect-execute-demo --seconds 300 --confirm-user-controlled-execution
# Live accounts require the distinct connect-execute-live scope and matching live policy.
# Only after exclusive handover, enable the account terminal's Python/algo permissions
# within this authorized user-controlled session, then issue the bounded copier permit:
/opt/ea-cloud/infra/linux/.venv/bin/python "$OPS/infra/linux/copy-session-authority.py" --seconds 300 --confirm-user-controlled-execution
systemctl start ea-copy-engine
# Review session activity through the account API/journal. To stop the session:
systemctl stop ea-copy-engine
/opt/ea-cloud/infra/linux/.venv/bin/python "$OPS/infra/provisioning/engine-controller.py" stop --alias ACCOUNT_ALIAS
```

Start rechecks original ownership and the approved account risk policy, enables the requested execution mode, issues a bounded signed grant, stops only the exact read-only controller and standby for that account, then starts its SDK worker. It sends no order. Stop disables execution, preserves journals and restores that account's read-only controller and SDK-denied standby. Restore the terminal's read-only algo settings before relying on its read-only broker proof. Stop an existing session before issuing another grant. Grants expire; restarting never silently renews execution. Standbys restart after reboot with SDK denied. Execution services must not be enabled for unattended reboot sessions. The installed `ea-copy-engine` is static and inactive: it has no reboot enablement, no permit and no running process. Its permit issuer rechecks fresh original ownership and each receiving account's SDK execution capability. The consumer restricts fan-out to the permit's accounts and exits on permit expiry or a closed/stale emergency mirror. It performs no schema migration or HTTP serving. It must remain inactive until the user-controlled session above. An updated hosted source API/transport must supply authenticated observer events into the original queue; coordinate its existing consumer so older code cannot claim those events. The separately hosted deployment was not changed, and this VPS's management API remains non-trading.

Pending copying implements six MT5 pending types, placement/modification/cancellation, expiration, SL/TP, durable replacement and fill-to-position handover. Uncertain/partial broker results hold instead of resubmitting. Account-specific source allocation keys and execution receipt tags separate two accounts owned by one client. Worker journals remain the order-level idempotency authority.

## Recovery and rollback

Actual deployment backups are under `/var/backups/ea-cloud/engine-<commit>`; private provisioner/relay configuration snapshots are under `/var/backups/ea-cloud/engine-<commit>` as recorded. Stop the enrollment timer first. Stop only the new standby instances (never delete homes, encrypted credentials, journals or enrollment/audit state). Restore the saved gateway unit and relay override, provisioner configuration and any saved service overrides. For overrides newly introduced by this release, remove only those exact new files after comparing the release installer. Restore the old management ExecStart by removing its new `90-private-provisioning.conf`; restore accepted backend original credentials unchanged. `systemctl daemon-reload`, restart affected private services, then verify all six original read-only account proofs and both stops. Do not replay retained provisioning jobs or down-migrate shared tables. A missing/new account owner never justifies assigning an arbitrary existing user.

The database backup/restore evidence proves one isolated local recovery only. Offsite storage, external alert delivery, provider rescue access and a full-host reboot need their actual destination/access configured and verified before those claims can be made. Original deployments and frontend were not modified.


## Exact rollback for this VPS

These commands are prepared and were not executed. First stop any explicitly authorized session through the operator commands above; do not use rollback to reconcile unknown broker exposure. Keep all current private state and archive a copy of it before changing routing.

```sh
systemctl stop ea-copy-engine
systemctl disable --now ea-engine-enrollment.timer
for unit in ea-engine-management ea-engine-gateway ea-engine-enrollment ea-engine-inventory; do
  rm -f "/etc/systemd/system/$unit.service.d/98-private-api-release.conf"
done
rm -f /etc/systemd/system/ea-engine-enrollment.service.d/95-owner-isolation.conf /etc/systemd/system/ea-engine-inventory.service.d/95-owner-isolation.conf
for alias in jm-demo jm-client-demo deriv-demo exness-demo xm-demo rcg-demo; do
  systemctl disable --now "ea-engine-standby@$alias"
done
# Restore the units saved before the first attempted engine upgrade.
for unit in ea-engine-gateway.service ea-engine-worker@.service ea-engine-inventory.service ea-engine-inventory.timer ea-engine-alerts.service ea-engine-alerts.timer ea-execution-gates.service; do
  install -m 0644 "/var/backups/ea-cloud/engine-edddc1afbc53/$unit" "/etc/systemd/system/$unit"
done
install -m 0644 /var/backups/ea-cloud/engine-edddc1afbc53/readonly-relay-override.conf /etc/systemd/system/ea-readonly-account-relay.service.d/90-engine-release.conf
# These snapshots precede the first successful provisioner configuration change.
install -m 0600 /var/backups/ea-cloud/engine-7cdcc024d974/provisioner-config.json /etc/ea-cloud/private-provisioner/config.json
install -m 0600 /var/backups/ea-cloud/engine-7cdcc024d974/provisioner-worker-driver.json /etc/ea-cloud/private-provisioner/worker-driver.json
install -m 0600 /var/backups/ea-cloud/engine-7cdcc024d974/readonly-registry.json /etc/ea-cloud/readonly-relay/registry.json
rm -f /etc/systemd/system/ea-engine-management.service.d/90-private-provisioning.conf
rm -f /etc/systemd/system/ea-private-provisioner.service.d/90-engine-release.conf
rm -f /etc/systemd/system/ea-readonly-account-relay.service.d/91-selfservice-status.conf
rm -f /etc/systemd/system/ea-engine-worker@.service.d/zz-execution-release.conf
for unit in ea-jm-demo-readonly-api ea-account-readonly@jm-client-demo ea-account-readonly@deriv-demo ea-account-readonly@exness-demo ea-account-readonly@xm-demo ea-account-readonly@rcg-demo; do
  rm -f "/etc/systemd/system/$unit.service.d/95-engine-readonly-runtime.conf" "/etc/systemd/system/$unit.service.d/zz-engine-readonly-runtime.conf"
done
# The previous gateway had no receiving accounts. Preserve the new registry first.
cp -p /etc/ea-cloud/engine-router/registry.json /var/backups/ea-cloud/engine-router-before-rollback.json
printf '{"accounts":[]}\n' > /etc/ea-cloud/engine-router/registry.json
chmod 0600 /etc/ea-cloud/engine-router/registry.json
systemctl daemon-reload
systemctl restart ea-private-provisioner ea-readonly-account-relay ea-engine-gateway ea-engine-management
for unit in ea-jm-demo-readonly-api ea-account-readonly@jm-client-demo ea-account-readonly@deriv-demo ea-account-readonly@xm-demo ea-account-readonly@exness-demo ea-account-readonly@rcg-demo; do
  systemctl restart "$unit"
done
systemctl start ea-engine-inventory
systemctl --failed
```

New enrollment records, encrypted credentials, account homes, SDK hold/witness files and journals must remain. Keep the new recovery timer; it does not enable financial execution. The original `ea-demo-status.target` starts the six read-only adapters and their terminal/display dependencies after reboot. Full reboot acceptance remains unverified because independent provider recovery access is unavailable.

## Recovery and external configuration

`ea-engine-state-backup.timer` creates private recovery bundles under `/var/backups/ea-cloud/engine-state`, including consistent enrollment/provisioning/account SQLite snapshots, encrypted credentials, systemd host key, immutable runtime release archives and SDK binding/hold witnesses. It does not include terminal binaries. Original scheduled backups remain in place. The actual isolated restore verified eight databases, six enrollment records and 18 credentials using the current host key; fresh-host decryption and offsite restore are not claimed. Restored journals must be reconciled with current broker history before any new authorized execution.

```sh
systemctl start ea-engine-state-backup
journalctl -u ea-engine-state-backup -n 5 --no-pager
systemctl status ea-engine-state-backup.timer ea-backup.timer ea-offsite.timer
cat /var/lib/ea-cloud/monitor/offsite-status.json
```

External delivery requires the actual approved destination: `/etc/ea-cloud/alerts.env` (`EA_ALERT_WEBHOOK_URL`, optional `EA_ALERT_TOKEN`) and `/etc/ea-cloud/offsite.env` (`RESTIC_REPOSITORY`, `RESTIC_PASSWORD_FILE`, provider credentials as applicable), root mode0600. The remote restic repository must already be initialized; the runner does not initialize or prune it. Once the destination is supplied, `systemctl start ea-offsite` performs the configured encrypted upload. Verify an independent restore before claiming offsite recovery. Alert delivery needs a real recipient endpoint; none was invented or contacted.

Disk free space is about 4 GB and the host raises its below-15-percent alert. Provisioning uses physical disk/memory admission, with no fixed account-count quota. The six concurrently observed runtimes are a measured capacity result, not an account limit. Additional sustained capacity needs sufficient VPS resources; historical broker installations and uncommitted work were preserved.

Verification scope: focused engine tests, provisioning/controller tests, synthetic multi-account copier regression, real read-only broker checks, actual MQL compilation, service restart/hot reload and local restore passed. No full historical mixed-privilege/native-Windows suite, hosted browser enrollment, real broker order submission, full-host reboot or offsite restore pass is claimed.
