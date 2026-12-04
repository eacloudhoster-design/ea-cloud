# VPS engine deployment, 16 November 2026

Deployed service code: `8c0526d54e16` in
`/opt/ea-cloud/releases/engine-8c0526d54e16`. Later evidence-only commits do not
change active service code.

## Actual status

The historical Person 2 branch was fetched and verified at
`f3a9baaa9785bd3628863d4b6d042927cb14ed79`. Work continues in the isolated
`/opt/ea-engine` worktree, branch `engine/vps-completion-20261116`.
The large pre-existing staged/unstaged tree in `/opt/ea-cloud` was preserved.
No changes were pushed, no frontend was built/deployed, and Render, Cloudflare,
GitHub hosting and Neon configuration were not modified.

Six existing isolated Windows Python/MT5 adapters across JustMarkets, Deriv,
Exness, XM and RCG passed authenticated broker identity/status checks through the
newly deployed relay. All reported zero positions and pending orders. This is
read-only evidence, not fill or copier latency acceptance. Windows Python 3.13
and the actual MT5 5.0.6231 Windows SDK remain under Wine 11; Linux Python does not
load the Windows extension. The legacy port 8000 bridge remains restricted and
is not an execution route.

The focused final suite passed 66 tests with zero failures/errors/skips.
These tests use an explicit offline SDK; they place no broker orders.

An actual Windows/Wine process loaded the new signed-worker bootstrap, acquired
its separate journal lease and served authenticated `/livez`; unauthenticated
access was rejected. SDK loading was deliberately not invoked in this probe.
Its first attempt exposed the embedded Python script-path issue; adding the
entry directory to sys.path fixed it. The temporary process was terminated
without killing the account's wineserver or existing adapter.

New deployed services:

- `ea-engine-gateway`: authenticated loopback **127.0.0.1:8004**, persistent at boot.
  Registry currently has **zero execution accounts**; capabilities return 503.
- `ea-readonly-account-relay`: existing loopback **127.0.0.1:8005**, six accounts,
  now uses the hardened engine release. Existing tokens/bindings unchanged.
- `ea-execution-gates`: root stop-state publisher, one-second freshness updates.
- `ea-engine-inventory.timer` and `ea-engine-alerts.timer`: one-minute inventory
  and durable local alert outbox. No external recipient is configured.
- `ea-engine-worker@.service`: installed template, **no instances enabled**.

The existing management API on 8006, provisioner, tunnel, terminal/display units
and read-only SDK adapters remain in place. Management API liveness, authenticated database readiness and management-only
release mode were verified; this does not establish browser acceptance, ownership mappings or a financial
producer integration. No production records or secrets were changed.

## Implemented engine changes

Reused the handover's per-account serialized reconciler, durable pre-send intents,
revision conflict detection, position mappings, uncertainty/restart holds,
open/close/partial-close/SL/TP actions, broker filling modes, account identity,
private history/status projection and SDK order_check preflight.

Removed fixed two-worker router, eight-account relay/simulation and 100-account
inventory ceilings. Registry admission still rejects duplicate physical account
keys, endpoints and credentials. OS RAM/CPU/disk/ports and configured process
resource budgets constrain actual capacity. A 32-binding routing/registry test
is **not** a 32-terminal load test. This VPS has 2 vCPUs, approximately 4 GiB RAM,
2 GiB swap (heavily occupied) and approximately 4 GiB free disk. Expansion needs
measured admission/capacity management, not an unlimited-capacity claim.

Signed `ea-mt5-session-v1` live sessions are separate from legacy demo grants.
Demo grants cannot authorize live execution. Live execution requires an enabled
client configuration, an explicit `connect-execute-live` grant, exact live account
identity, and an immutable signed account risk policy. Policies bind a tenant,
source hashes, exact broker symbols and maximum per-target/gross volume, open
positions and daily drawdown. Caller settings cannot loosen these limits.

Identity checks now admit MT5 hedging, retail netting and exchange margin modes.
Netting symbols with unrelated exposure remain blocked; MT5 has one aggregate
position per symbol, so unrelated allocations cannot safely be adopted.
Netting/live lifecycle tests use an offline SDK fixture and are not broker acceptance.

`POST /observer/size-position` routes credential proof to the exact worker's
`POST /v1/size-position`. Fixed, multiplier, equity-ratio and risk-percent sizing
return a non-submitting plan. Risk-percent uses broker order_calc_profit and
explicit positive commission/spread/slippage/close-out cost reserve, rounds down
to volume step, rejects dust, caps volume and verifies order_calc_margin/free
margin. Sizing is advisory: execution retains its independent risk checks.
These endpoints are not wired into the separately hosted app in this task.

Private HTTP guards bound content-length and streamed bodies. Worker responses
are bounded; redirects and environment HTTP proxies are disabled. Tokens,
passwords and raw SDK errors are not returned. Account secrets use root-owned
private files and systemd LoadCredential; original app ciphertext/key unchanged.

The Linux supervisor validates paths, grants and private credentials, takes a
controller lease, refuses an existing read-only controller, sends private data
over stdin, and monitors process liveness without broker calls. Bootstrap input
has a deadline; an unresponsive child is killed. systemd kills the entire service
cgroup on exit. Journals/holds survive. A real hung Linux child verified watchdog
termination; the actual Wine check verified bootstrap/liveness separately.
Cross-host terminal control is not fenced by local locks: a single authoritative
execution host per physical account remains required.

## Connect an account

The existing public app remains the enrollment/owner authentication boundary.
Use its authenticated enrollment request and the existing private operator
handoff/provisioning workflow. Never assign existing demo accounts to unrelated
users, invent a tenant assignment or send passwords in chat/Git/command arguments.
The six existing adapters support read-only connection proof; connecting does not
activate copying. The original app backend still points to its existing gateway.

For a new execution worker, an operator must first provision its dedicated Unix
identity, private Wine prefix, portable MT5 terminal, compatible Windows Python,
broker-specific server, protected credentials, display/terminal units and
`/etc/ea-cloud/accounts/<alias>/runtime.env`. Do not clone active journals or
attach a second SDK controller to a running account. The installed worker
requires the standard account display/terminal units; special legacy instances
(such as the standalone jm-demo terminal) require a reviewed unit override.

Create a root-owned mode-0700 directory
`/etc/ea-cloud/engine-accounts/<alias>/` outside Git, containing mode-0600:

- `account.json`: exact `broker`, `login`, `server`, `role`, `account_mode`
  (`demo` or `live`), `terminal_path`, `journal_path`, `expected_sdk_version`,
  `enabled`, `execution_approved`, `credential_ref: "broker-password"` and policy.
- `broker-password`, `api-token` (unique strong token), `gateway-id` (32 hex),
  `mt5-session-verifier-key` (independent 32-byte random key, hex encoded).
- `mt5-session-authorization`, generated by the operator command below.

Terminal path must be exactly
`Z:\var\lib\ea-cloud\accounts\<alias>\terminal\terminal64.exe`;
journal must be inside that account's own home. Choose a new permanent journal
for first enrollment only. Preserve `.owner`, `.real-sdk-binding`,
`.real-sdk-hold`, SQLite files, mappings and issued-grant audit files thereafter.

Policy example shape (values must come from the actual owner-approved policy):

```json
{"tenant_id":"<original-owner-id>","allowed_sources":{"<64-hex-source-key>":["<exact-broker-symbol>"]},"max_volume":0.1,"max_exposure_lots":0.2,"max_open_trades":2,"max_daily_drawdown":1}
```

These example risk values are not recommendations or approval. Broker symbol
mapping must be explicitly agreed by the source/follower owner; suffix guessing
is not safe. Use the app's existing source/lot/allocation policy model.

Add the exact account to `/etc/ea-cloud/engine-router/registry.json` using the
existing account_dispatch schema: `login`, `server`, `broker`, `mode`, `role`,
`url: http://127.0.0.1:<dedicated-port>`, `token_credential: <unique-name>`.
Add a matching `LoadCredential=<unique-name>:<private api-token path>` in an
engine-gateway service drop-in. Restart the gateway after validation. Do not
copy its token into frontend variables. A loopback gateway needs the existing
approved private HTTPS/edge boundary before a remote backend can use it.

## Start a user-controlled authorized session

This deployment does not provide blanket financial authorization. No execution
session was issued, no stop was cleared and no AutoTrading permission was changed.

Select the immutable release from the active worker template:

```sh
systemctl cat ea-engine-worker@.service
```

Using that release's Python source, issue a short read session as root:

```sh
/opt/ea-cloud/infra/linux/.venv/bin/python <release>/vps-mt5-service/session_authority.py --directory /etc/ea-cloud/engine-accounts/<alias> --scope connect-read --seconds 300
```

For an explicitly authorized user-controlled demo or real-money session, use the
corresponding `connect-execute-demo` or `connect-execute-live` scope and append
`--confirm-user-controlled-execution`. That command signs a grant only; it does
not trade, change terminal permissions or clear either emergency stop.
The signed configuration must already have approved execution flags and policy;
changing signed configuration after first binding requires offline review.

Quiesce every previous SDK/controller, verify the correct owner/account/server,
current broker constraints/quotes/costs, available margin and no uncertainty holds.
Then perform the owner's explicit emergency-stop/terminal-permission procedure.
**There is deliberately no automatic stop-removal command.** Stale/missing gate
metadata, an active stop, replayed/expired grant or unresolved state blocks execution.
Stops also intentionally block the new signed adapter's SDK reads. Existing
status-only adapters remain usable while stops are latched.

Start only the enrolled worker, then inspect its authenticated `/livez`, account
status, history and capabilities. `API_PORT` comes from that account's runtime.env:

```sh
systemctl daemon-reload
systemctl start ea-engine-worker@<alias>
journalctl -u ea-engine-worker@<alias> --since '10 minutes ago'
```

Only the authorized backend/session should submit absolute position targets to
`/observer/sync-position` using the assigned gateway, original tenant/source policy
and monotonically increasing revisions. No curl order example is supplied that
could accidentally open a financial position. Expired sessions require a fresh
operator grant and a worker restart. Grants never auto-renew execution. Unknown
or partial submissions require position/history reconciliation; never delete a
hold or blindly retry. Read-only preview: `/v1/reconciliation/<mapping_id>`.

Before enabling an execution-capable app profile, its owner must integrate this
release and its live/mixed-mode capability contract through the separately hosted
app's release process. This task intentionally did not change that deployment.

## Operations, recovery and rollback

```sh
systemctl status ea-engine-gateway ea-execution-gates ea-readonly-account-relay
systemctl list-timers 'ea-*'
journalctl -u ea-engine-gateway -u ea-execution-gates --since '1 hour ago'
cat /var/lib/ea-cloud/monitor/engine-status.json
cat /var/lib/ea-cloud/monitor/engine-alert-delivery.json
systemctl restart ea-engine-gateway
```

A deployment monitoring race was repaired by systemd READY notification after
the first fresh stop observation, plus timer ordering. The repaired deployment
completed with no failed units.

Gateway crash/restart was verified without restarting terminal/account workers.
Boot enablement is configured; no VPS reboot or independent console recovery was
tested. Existing local backup timers remain, but source/config backup is not a
consistent financial-journal/database backup or offsite recovery proof. Snapshot
SQLite with its backup API or quiesce its sole writer; never restore stale
financial state. External alerts and encrypted offsite storage still need actual
owner-approved destinations/credentials and received/restore acceptance.

Each deployment exports a committed immutable engine release and records unit
backups in `/var/backups/ea-cloud/engine-<commit>/`. To roll back only this change:

1. Stop all new execution worker instances and the engine gateway. Preserve every
   credential, journal, grant receipt and hold. Keep both emergency stops active.
2. Restore `90-engine-release.conf` from `readonly-relay-override.conf` in the
   selected deployment's backup if it exists; otherwise remove only
   `/etc/systemd/system/ea-readonly-account-relay.service.d/90-engine-release.conf`.
3. Restore any backed-up pre-existing units. New-only services/timers can be
   disabled. Run `systemctl daemon-reload`, restart the status relay and verify
   all six identities using `verify-vps-engine.py` (gateway checks reflect rollback).
4. Never restore the dirty primary checkout, app deployments, old database state,
   old account journals, old encryption keys or disabled legacy trade routes.

## Remaining acceptance/blockers

This is **not a completed production trading rollout**. Zero execution accounts
are registered; no tenant production assignments were invented. Broker-backed
open/SLTP/partial/full-close/netting/live acceptance, actual copying latency,
concurrent terminal capacity, original-user app execution integration, source EA
compilation/attachment, external alert receipt, offsite restore and controlled
reboot recovery remain unverified. Pending-order copying is outside the inherited
market-target protocol and is not implemented. Physical account aliases across
independent hosts need an authoritative inventory; local SQLite locks cannot
exclude a remote competing controller. These limitations must not be presented
as functioning production features.

Exact commands to remove this engine rollout and restore the original status-only
relay (after explicitly stopping every new engine worker instance):

```sh
systemctl stop ea-engine-worker@<alias>
systemctl disable --now ea-engine-gateway ea-engine-inventory.timer ea-engine-alerts.timer ea-execution-gates
rm -f /etc/systemd/system/ea-readonly-account-relay.service.d/90-engine-release.conf
systemctl daemon-reload
systemctl restart ea-readonly-account-relay
systemctl start ea-mt5-readiness
cat /var/lib/ea-cloud/monitor/mt5-readiness.json
```

Removing that drop-in returns to the original base unit's pinned release. For a
one-release rollback instead, restore the selected backup's saved drop-in and
units. Do not run the full-removal commands during an authorized execution
session without first quiescing its workers and preserving uncertainty state.
