# Current completion handoff

See `ENGINE_CONTINUATION_EVIDENCE_20261117.json` for fresh runtime evidence and `HOSTED_ENGINE_CONTRACT_20261117.json` for the deployable server integration contract. The previously completed 175-test kernel suite, MT5 installations and terminal configuration were not rebuilt or rerun. This continuation changed enrollment, routing, server integration and the SDK-denied standby lifecycle.

## Deployed changes

* Ownership verification now isolates broker outages, uses bounded fair verification batches and retains original ownership independently of reachability. Account-specific enrollment errors do not poison other users.
* Actual original-owner revocation first denies routing, then stops the affected worker. Shutdown uncertainty is audited and retried; no positions are automatically closed.
* Original authenticated legacy Connect records are supported, alongside inventory enrollment. Explicit inventory disconnects override legacy selections. Conflicting owners are quarantined. Broker/mode values missing from legacy records require fresh SDK proof rather than a guessed server classification.
* Source readiness is scoped to the authenticated mentor's originally owned receivers. An unrelated tenant or offline receiver does not globally disable that mentor's ready accounts.
* The hosted backend can run `EA_SIGNAL_WORKER_MODE=external`. It does not reconcile, claim or wake the queue while the VPS is authoritative. The bounded VPS copier explicitly runs local mode.
* Hosted assignment discovery uses authenticated `/observer/assignments`; it does not require one environment update per account. Observer Access credentials can be isolated from status-transport credentials and cannot be forwarded to another origin.
* SDK-denied standbys remain independent of another account's gate changes and reject all SDK routes before credential or ledger access. Financial SDK workers retain their original stop/grant/risk checks.
* An original-session account enrollment helper is available. It accepts no owner-ID override, never fabricates a session, authenticates before resolving broker credentials, and cannot enable execution.

The private API canary passed health/readiness 200, unauthenticated account access 401 and financial write 403. The updated private API, gateway and enrollment consumer were deployed. The copier remains static/inactive with no permit. Terminal and financial execution-worker processes were not restarted by these API updates. The SDK-denied standbys were subsequently rolled to the isolated lifecycle fix, one at a time, with authenticated liveness verification.

## Exact runtime paths and commands

```sh
CURRENT=/opt/ea-cloud/releases/engine-api-9aff0426c5e1
COPIER=/opt/ea-cloud/releases/engine-copier-6b50e376c674
```

Normal authenticated app Connect records will be consumed automatically when they exist. To use an existing real original-owner session without a frontend deployment, have that owner supply their Cookie header through an approved private file on the VPS, owned by root with mode0600. Do not put a cookie or broker password into command-line arguments, a public issue, or chat. No owner ID is accepted:

```sh
python3 "$CURRENT/infra/linux/enroll-authenticated-account.py" --alias ACCOUNT_ALIAS --session-cookie-file /run/private-original-owner-cookie --check-only
python3 "$CURRENT/infra/linux/enroll-authenticated-account.py" --alias ACCOUNT_ALIAS --session-cookie-file /run/private-original-owner-cookie --confirm-account-owner
/opt/ea-cloud/infra/linux/.venv/bin/python "$CURRENT/infra/provisioning/engine-enrollment.py" --consume-owned-inventory
systemctl status ea-engine-enrollment.timer ea-engine-gateway ea-engine-management
```

These commands were not run with a genuine owner session because none was supplied or present in the original account-binding records. The real invalid-session check returned HTTP401 before broker credential decryption. Execution still needs the approved risk policy and explicit user-controlled session in `ENGINE_CONTINUATION_RUNBOOK_20261117.md`; no stop-clearing commands or automatic activation are supplied.

For a new, not-yet-provisioned account, the authenticated owner first submits the provisioning request documented in the JSON contract, then connects after real broker verification. Do not replay an uncertain request or assign a reserved VPS descriptor to an arbitrary original user.

## Hosted backend deployment

The separate frontend is unchanged. Apply the backend changes to the current accepted application source, preserving its original database, sessions, licences and encryption key. Do not replace it with a historical whole-repository checkout. The local API build was based on accepted commit `7d68249aa149513fa71dbda31bd0eb40ee911aa2` with recorded bounded overlays.

Use the JSON contract's external-consumer profile for the hosted API. It needs approved private HTTPS connectivity to the gateway metadata and scoped-capability endpoints, the server-side router credential, and any applicable observer-specific Access service credentials. Keep all such credentials out of the frontend. The hosted backend must stop its old local queue consumer when delegating to the VPS, including startup reconciliation and webhook wakeups. Existing source-event authentication and source-owner verification remain required.

The hosting service ID, deployment configuration/access and approved private gateway ingress were not available in the inspected VPS configuration or connected tools. GitHub repository access alone does not establish Render/Cloudflare runtime configuration. No separately hosted deployment was modified.

## New verification

Targeted checks passed: four owner-export cases, sixteen dispatcher cases, nine enrollment/controller/cohort cases, eight hosted-contract/transport cases, forty-four focused standby/emergency-guard checks, and the extended SQL copier regression covering a disconnected inventory account plus a genuine legacy selection. The latter used an isolated real PostgreSQL database and explicitly synthetic broker subprocesses; no real broker orders were submitted. The disposable PostgreSQL listener was stopped and its restrictive host-authentication configuration restored.

Fresh deployed checks show six real read-only broker identities and six SDK-denied standby workers, with no failed units and unchanged original stop-file hashes. This does not verify broker order execution or hosted browser enrollment.

## Precise remaining inputs

The fresh original database audit returned zero inventory accounts, zero stored client broker credentials, zero connected clients, zero mentor connections and zero provisioning requests. There is no original authenticated account-to-user mapping from which to bind the six existing VPS accounts. An original owner must submit Connect/enrollment or provide the genuine session reference through the private procedure above; aliases and the mere presence of broker credentials are not ownership authority.

The other missing inputs are hosting backend deployment/configuration access and approved private ingress/Access bindings. Existing host warnings also remain: no external alert destination, no verified offsite repository and disk headroom below 15 percent. Independent provider recovery access is still needed for whole-host reboot acceptance. Production trading remains disabled and unverified.

## Reproduce and roll back the bounded deployment

```sh
python3 infra/linux/build-management-release.py --refresh-candidate
node infra/linux/build-copy-worker.mjs
python3 infra/linux/deploy-copy-engine.py
python3 infra/linux/deploy-private-api.py
```

Deployers install committed immutable artifacts, verify checksums, refuse an existing copier permit, and never start the copier. Do not reuse an existing immutable release directory.

To roll back only the latest private API cutover, while no authorized session is active:

```sh
systemctl stop ea-copy-engine
systemctl stop ea-engine-enrollment.timer
for unit in ea-engine-management ea-engine-gateway ea-engine-enrollment ea-engine-inventory; do
  rm -f "/etc/systemd/system/$unit.service.d/98-private-api-release.conf"
done
systemctl daemon-reload
systemctl restart ea-engine-gateway ea-engine-management
systemctl start ea-engine-enrollment ea-engine-inventory ea-engine-enrollment.timer
systemctl --failed
```

This restores the prior per-service pinned configuration. It does not remove user data, credentials, registry bindings, journals or SDK holds. Full baseline rollback remains in the earlier runbook; remove this continuation's overrides as documented there before restoring old units. A rollback was prepared, not executed.
