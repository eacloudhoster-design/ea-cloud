# Universal enrollment and worker deployment

This extends the accepted architecture; no financial test orders are required to
validate the deployment. Preserve the dirty `/opt/ea-cloud` working tree. Build
from a reviewed clean checkout and deploy immutable component release folders.
Do not reset accounts, licences, customer positions, or execution journals.

## Corrected root causes

1. The compatibility launcher had enabled an obsolete embedded provisioning
   consumer. Only the supervised, persistent original-database enrollment bridge
   may consume enrollment intents. Its database connection is reused.
2. Fresh terminals can open MT5 Options on any tab. Permission setup discovers the
   actual Expert Advisors controls and retains account/PID/path/grant fencing.
3. Empty `Requires=` in an instance drop-in does not clear a template's dependency
   list. Dynamic workers now receive complete generated instance fragments using
   their own self-service display and terminal. Template service hardening and
   global worker supervisor overrides remain effective. Existing custom instance
   fragments require review rather than being overwritten.
4. Inventory admission now uses the same pinned image size, Wine first-boot growth
   and physical reserves as the provisioner. Capacity holds are real, recoverable
   queues; encrypted credentials are retained without disclosing them.

The generator reconciles all freshly verified existing dynamic owner bindings,
not a list of mentor IDs, account numbers or broker exceptions. It does not grant
execution or resume a failed/Stopped client by itself. A fresh authenticated Start
request is the authorization boundary.

## Deployment and verification

Use `shutil.copytree(..., symlinks=True)` when copying accepted release components.
Dereferencing pnpm symlinks can produce a release with broken dependency paths.
Preserve reviewed driver SHA pins. Do not replace an entire unit or restart every
terminal for a targeted publisher change.

Before deployment, record `systemctl show` for each affected service, its selected
entry file SHA256, and active SDK/copier PIDs. Pause a controller's timer before
stopping/replacing that controller; otherwise its timer can start the old command.

After selector installation and `systemctl daemon-reload`, verify EFFECTIVE
properties, not just drop-in text:

```bash
sudo /opt/ea-cloud/infra/linux/.venv/bin/python \
  /opt/ea-final-integration/infra/linux/verify-core-runtime.py \
  --expected-commit FULL_MERGED_COMMIT \
  --output /var/lib/ea-cloud/validation/core-runtime-audit.json
```

Inspect the output before recording a trusted manifest:

```bash
sudo /opt/ea-cloud/infra/linux/.venv/bin/python \
  /opt/ea-final-integration/infra/linux/verify-core-runtime.py \
  --expected-commit FULL_MERGED_COMMIT \
  --manifest /var/lib/ea-cloud/validation/core-runtime-manifest.json --write-manifest
```

Subsequent audits with `--manifest` and without `--write-manifest` detect drift.
The audit checks running process vs systemd selector, private driver SHA pins,
competing consumers, persistent provisioner, supported broker profile parity,
effective dynamic worker dependencies and hosted API/Pages commit parity. It is
not a substitute for broker execution acceptance or financial readiness checks.

```bash
sudo /opt/ea-cloud/infra/linux/.venv/bin/python \
  /opt/ea-final-integration/infra/linux/measure-account-capacity.py
sudo /opt/ea-cloud/infra/linux/.venv/bin/python \
  /opt/ea-final-integration/infra/linux/run-core-regressions.py
```

The regression runner uses a private unprivileged copy and a resource-limited
transient unit. Its root-only ownership attestation tests run separately. It
copies source/test fixtures only, never production credentials or journals.
Windows-reference simulations are not native Windows or broker acceptance.

## Rollback

Root-only rollback evidence is under `/var/lib/ea-cloud/validation`:
`CORE_ENROLLMENT_RELEASE_20261211.json`, `CORE_DYNAMIC_WORKER_UNITS_20261211.json`,
and `CORE_INVENTORY_PARITY_DEPLOY_20261211.json`.

If a new publisher fails, stop its timer, restore its recorded prior selector,
run `systemctl daemon-reload`, and resume the timer only after review. Retain the
corrected dynamic instance fragments: rolling back the publisher must not restore
known-broken legacy dependencies. Do not re-enable the obsolete embedded consumer.
Do not replay uncertain financial journals or old queued signals as rollback.

## Evidence and limits

Configured broker parity: JustMarkets, Exness, Deriv, XM Global, RCG Markets.
Actual previous JustMarkets demo opening/SLTP/full closure and Chart Scanner market
execution/comment acceptance are retained. Actual new Exness demo SDK connection
was verified under signed connect-read scope with execution disabled. Neither
other configured brokers nor live financial orders are claimed broker-verified.

Current measured host: 2 vCPU, approximately 4 GiB RAM, 58 GiB filesystem; five
connected terminals (including two masters). Per-account resident-plus-swapped PSS
was 367–446 MiB and account disk 1.82–2.78 GiB. This is observed footprint, not a
five-account software limit or evidence of five simultaneous financial workers.
About 3 GiB free disk and 1.4 GiB available RAM do not satisfy the next allocation's
4.25 GiB disk / 1.5 GiB RAM reserve. Additional accounts remain safely queued and
retry; do not force allocations or remove reserves. A next-stage 4 vCPU / 8 GiB /
100 GiB SSD host provides sensible headroom, subject to workload measurements and
owner approval. No infrastructure purchase or migration was performed.

Authenticated normal Start/Stop remains required. A previous failed Start whose
persistent intent is false must not be silently reauthorized by a deployment.
The connected new Exness demo needs one fresh Start through its owner's app to
verify actual financial-worker activation; no new trade is required for that check.
