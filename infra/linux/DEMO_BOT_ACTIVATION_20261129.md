# Demo Start/Stop activation checkpoint — 29 November 2026

Official application: https://eacloudhoster.online. PR156 remains the verified management-only production checkpoint. This change adds a shared-database intent journal and root consumer; API health alone is not evidence of execution.

## Safety and current state

No owner consent or risk values are inferred from an account alias, an admin session, a prior Start preference or an existing connection. No usable demo approval, SDK grant or copier permit is created by installation. Both `/etc/ea-cloud/acceptance/XAUUSD.STOP` and `XAUUSD.CLEANUP_STOP` are **global execution latches**, including other symbols. Keep both until the original owners approve a bounded demo session and the checks below succeed.

The root consumer defaults to `EA_BOT_EXECUTION_ENABLED=0`. It can process Stop and recovery while Start is held. The copier remains static, inactive and unavailable without its independently verified permit. An issued SDK grant is never silently extended after restart. Unexpected in-flight intent recovery holds and stops that owner's worker rather than replaying Start.

## Deployment

Commit both reviewed checkouts, build the application, then run:

```bash
node /opt/ea-final-integration/artifacts/api-server/build.mjs
/opt/ea-cloud/infra/linux/.venv/bin/python /opt/ea-engine/infra/linux/deploy-bot-controller.py --app-checkout /opt/ea-final-integration
systemctl status ea-bot-session-controller.timer ea-bot-session-controller.service --no-pager
journalctl -u ea-bot-session-controller.service -n 30 --no-pager
```

Installation applies only `migrations/20261128_bot_execution_commands.sql` (two additive tables), pins immutable code and bundles, and uses `/etc/ea-cloud/production-compatibility/active.json`. It does not repeat the Aiven migration, backups, alter licences or clear stops. Existing Render configuration stays management-only until the new application revision is deployed and explicitly configured.

## Required owner input

Use a protected root-owned mode0600 JSON file. The actual client and mentor owners must authenticate normally; reference mode0600 Cookie files containing their original `ea_client_session` and `ea_portal_session`. Never paste these or broker credentials into chat or logs. Existing enrollment bindings must already identify those same owners. A portal administrator cannot substitute for a mentor owner.

Required fields (values deliberately omitted):

- `owner_confirmed: true`, `alias`: approved demo follower alias, `source_alias`: approved demo mentor alias, `seconds`: approved session duration, at most the existing 3600-second safety window.
- `client_cookie_file`, `mentor_cookie_file`: protected paths to genuine current owner sessions.
- `mentor_policy`: `enabled: true`, `lotMode` (`fixed` or `proportional`), `fixedLotSize`, `allocationPercent`, `maxLotSize`, `maxExposureLots`, `maxOpenTrades`, `maxDailyDrawdown`. Use the existing copy-policy validation; no suggested financial values are supplied.
- `broker_symbols`: exact approved follower contracts; `symbol_map`: explicit source-to-follower map.
- `quote_clock_offset_seconds`, `source_quote_clock_offset_seconds`: verified broker clocks; `specified_day_as_datetime` and optional `risk_economics` only where approved broker contracts require them.

Run with the immutable release returned by deployment:

```bash
release=/opt/ea-cloud/releases/REPLACE_WITH_DEPLOYED_RELEASE
EA_ENGINE_DATABASE_CONFIG=/etc/ea-cloud/production-compatibility/active.json /opt/ea-cloud/infra/linux/.venv/bin/python "$release/infra/provisioning/prepare-demo-bot-policy.py" --input /root/APPROVED_DEMO_INPUT.json --helper "$release/artifacts/api-server/dist/lib/bot-session-host.mjs"
# Review disabled candidate files privately; then apply the original owners' approved configuration:
EA_ENGINE_DATABASE_CONFIG=/etc/ea-cloud/production-compatibility/active.json /opt/ea-cloud/infra/linux/.venv/bin/python "$release/infra/provisioning/prepare-demo-bot-policy.py" --input /root/APPROVED_DEMO_INPUT.json --helper "$release/artifacts/api-server/dist/lib/bot-session-host.mjs" --apply
```

The helper revalidates both sessions, licence/mentor association, enrollment ownership and demo identities. It refuses to overwrite an existing mentor allocation. It installs disabled account risk configuration and an HMAC-signed, assignment-bound, expiring approval. It does not activate an SDK session or issue a copier permit. Additional approved followers use their own original-owner input and enrollment; there is no account-count quota.

## Terminal and stop-clear prerequisites

Verify both bound terminals are the intended broker **demo** identities, root journals have no unresolved dispatch/reconciliation holds, source observer ingestion is fresh and correctly mentor-bound, symbol contracts/lot steps and broker clock/expiration mappings are approved. Existing position and pending-order inventories must be reviewed by owners; activating a copier can synchronize existing source exposure. Do not create source orders for verification.

Inside the explicitly authorized demo session, verify MT5 Tools → Options → Expert Advisors permits algorithmic trading and external Python API trading for the bound follower terminal, and account permissions allow trading/expert trading. The real worker checks `trade_allowed`, `trade_expert`, `tradeapi_disabled`, identity, portable terminal paths, emergency latches and journals before reporting execution enabled. Do not change permissions on unapproved accounts or activate another terminal against the same account. SDK handover must use `engine-controller.py`; never run a second SDK process manually.

Only after original-owner session authorization, exact risk acceptance, journal reconciliation and actual terminal identity checks may the operator retire **both** stop latches within the authorized window. Preserve their contents/audit hashes; do not delete or suppress the stop-mirroring service. Reassert either global latch immediately if any identity, journal, source or broker condition becomes uncertain. Stop does not close existing positions or cancel broker orders: it stops further copying and revokes/restores the owned SDK worker. Owners retain responsibility for existing exposure.

## Hosted execution configuration (not activated by this change)

After deploying this application revision, Render service `srv-dbb8b1lg1s2s738j57eg` → Environment must use:

```text
EA_MT5_MANAGEMENT_ONLY=0
EA_SIGNAL_WORKER_MODE=external
EA_BOT_SESSION_CONTROL=queue
EA_OBSERVER_READINESS_SOURCE=controller
MT5_PROVISIONING_CONSUMER=0
PUBLIC_WEBSITE_ORIGIN=https://eacloudhoster.online
```

`EA_RELEASE_MODE` must be unset. Preserve the existing authenticated status-relay HTTPS URL, bearer token, paired Cloudflare Access service-token headers, original database and session secret; do not expose values or replace the environment collection. Current direct `dist/index.mjs` startup validates this profile; `node demo-bot-start.mjs` is the explicit alternative. The root worker connects to the same original database and uses the loopback gateway; no public financial execution endpoint or weakened Cloudflare policy is required.

Only with approved policies and the authorized demo window, add a reviewed systemd drop-in setting `EA_BOT_EXECUTION_ENABLED=1`, daemon-reload and restart its timer. This enables consumption of subsequent authenticated Start intents, not unattended session renewal.

## Evidence required before claiming Start/Stop works

Sign in as the actual approved client on the official site. Start returns202 with `copyingEnabled:false`, `copyingRequested:true` until the root consumer verifies the original session, ownership, signed demo approval and stops; hands off the SDK; obtains actual broker capabilities; issues the bounded copier permit; starts the copier; and acknowledges active. A later Stop supersedes an earlier Start and disables copying immediately in the database. Root Stop revokes that owner's SDK session and restores standby; other authorized owners stay isolated. Refresh must report actual runtime state, fresh heartbeat and broker proof. Session expiry/recovery must hold execution, never auto-renew.

Inspect without orders:

```bash
systemctl status ea-copy-engine 'ea-engine-worker@APPROVED_ALIAS' 'ea-engine-standby@APPROVED_ALIAS' --no-pager
journalctl -u ea-bot-session-controller.service -u ea-copy-engine -n 50 --no-pager
/opt/ea-cloud/infra/linux/.venv/bin/python "$release/infra/linux/demo-execution-preflight.py" --alias APPROVED_ALIAS
```

A synthetic test of these transitions is not broker execution evidence. Actual positive Start/Stop acceptance remains pending owner inputs and the authorized session; no financial orders should be submitted for this check.

## Rollback

Keep/reassert emergency latches; use the existing owner-scoped engine-controller Stop for every active approved alias, then `systemctl stop ea-copy-engine`. Disable the timer with `systemctl disable --now ea-bot-session-controller.timer`. Restore the prior Render management profile (`EA_MT5_MANAGEMENT_ONLY=1`, `EA_SIGNAL_WORKER_MODE=disabled`; remove queue/controller-readiness flags) before reverting application code. Restore the previous copier unit by removing only `ea-copy-engine.service.d/30-bot-controller.conf` and daemon-reloading. Leave the additive journal tables and original owner/account records intact. Never erase execution journals to recover.

## Continuation: renewal, account modes and owner-session revocation

PR157 is deployed on the official website with `EA_SIGNAL_WORKER_MODE=external`, `EA_BOT_SESSION_CONTROL=queue`, controller readiness and provisioning consumer disabled. Management-only and root Start-disabled gates remain intentional until actual owner authorization. No Cloudflare rule change is required by the currently working browser/API route; the local status tunnel service is `ea-mt5-status-tunnel.service`, not `cloudflared.service`. Aiven SQL/TLS access is available; provider administration credentials are not.

The continued controller requires **every selected receiving account** to pass actual capability checks before issuing the copier permit and acknowledging Start. Active heartbeats also revalidate the original browser session, licence, enabled mentor policy and account ownership. Revoked/expired owner sessions stop and hold their workers. Claimed intent recovery quiesces an empty copier, and Stop intents are polled ahead of new Start intents.

An identical existing enabled mentor policy can now be reused for a new explicitly approved bounded session, with a renewal audit entry. Different policy values are rejected for explicit review; renewal never overwrites or duplicates existing allocation. This does not automatically renew any SDK grant.

`prepare-demo-bot-policy.py` remains demo-only. The separate `prepare-bot-policy.py` supports existing demo/live SDK scopes, requiring explicit `account_mode` and `source_account_mode` matching the bound terminals. Live account preparation additionally requires `live_execution_confirmed:true` from the actual owners. New approvals use the HMAC domain `ea-bot-execution-approval\0` and protocol `ea-bot-execution-approval-v1`, bind the exact account mode/assignment, and live execution cannot reuse a legacy demo approval. Legacy signed demo approvals remain demo-only. No live approval or execution is authorized by this continuation.

The current acceptance request must consolidate the actual source/follower selections, original-owner session references, approved sizing and risk caps, exact symbols/maps, broker clocks, duration, terminal permissions, the global stop-clear window, and whether owners authorize demo acceptance trades and synchronization of existing source exposure. A protected unapproved input skeleton is prepared at `/root/ea-cloud-demo-approval.pending.json`; it is not a usable grant. Populate it only with genuine owner choices and reference protected cookie files rather than pasting credentials in chat. If multiple followers have different owners, obtain each owner's original session and explicit policy separately; do not infer a shared owner.

Actual source-to-follower order acceptance remains unverified until this input is supplied. Empty journals and read-only broker connectivity do not prove copying. Service timer restart is verified; a disruptive full-VPS reboot, external alert destination and offsite repository acceptance have not been performed or fabricated.

## Private read-only account enrollment consumer

`ea-provisioning-intent-consumer.timer` now dispatches original authenticated queued provisioning requests from the existing database through the existing loopback provisioner (`127.0.0.1:10040`) and verifies broker status through the existing credential-bound relay (`127.0.0.1:8005`). It uses the original active database/session binding and protected local tokens; it introduces no public provisioning or execution ingress and does not grant financial SDK scopes. Render's `MT5_PROVISIONING_CONSUMER=0` remains correct: provisioning runs on the VPS.

The hosted API must set `MT5_SELF_SERVICE_PROVISIONING=1` for explicitly requested account assignment and `MT5_LIVE_READONLY_ACCOUNTS=1` to accept explicitly selected live accounts in read-only mode. These flags never authorize live orders. Existing broker/role validation, original client licence checks, original mentor approval, ownership isolation, encrypted credential handling, private per-account terminal provisioning and fresh read-only broker proof remain authoritative. Each request is claimed once with PostgreSQL row locking; uncertain results enter review, not automatic order/provision replay.

Abandoned `provisioning` claims older than the worker's bounded completion window (10 minutes) are stopped with resources retained where possible, moved to `review_required`, audited and stripped of the queued encrypted password. They are never requeued automatically. Other accounts and completed owner records are preserved. An empty queue is a safe non-financial installation check; it is not evidence that a new client's credentials were accepted by a broker.

```bash
systemctl status ea-provisioning-intent-consumer.timer --no-pager
systemctl show ea-provisioning-intent-consumer.service -p Result -p ExecMainStatus
journalctl -u ea-provisioning-intent-consumer.service -n 30 --no-pager
```

For rollback, disable only this new consumer timer with `systemctl disable --now ea-provisioning-intent-consumer.timer` and set `MT5_SELF_SERVICE_PROVISIONING=0` before removing its deployed code. Preserve requests, audit, account resources and encryption keys. Do not restart a request in `review_required` without resolving its retained provisioning outcome.

The existing private provisioner requires both global stops to be asserted during new terminal creation. The private consumer preserves this rule and leaves new requests queued while an execution window has retired either stop. It does not weaken the provisioner gate to create terminals during copying. Existing authorized workers can run concurrently; new enrollment resumes in the next closed-stop maintenance window.

After an execution handover, Stop now restarts only that bound terminal with its existing reviewed read-only startup configuration before restoring its read-only API and standby. This resets session-enabled AutoTrading; the relay continues to reject terminals that still advertise algorithmic trading enabled. An already idle read-only Stop does not restart its terminal. Broker exposure and execution journals are retained. Actual post-execution permission reset still requires the approved demo session acceptance; this change does not enable terminal permissions.
