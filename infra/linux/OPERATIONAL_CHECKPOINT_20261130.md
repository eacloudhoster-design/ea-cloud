# Operational continuation — 30 November 2026

Continue from PR164. Preserve the official application design, customers, licences, existing recovery backups, signed execution controls and both stop latches. No financial order is authorized by this runbook.

Storage cleanup evidence: `/var/lib/ea-cloud/validation/operational-storage-cleanup-20261130.json`. Removed only inactive generated static builds, an old downloaded test browser and npm cache. Preserved the validation checkout/dependency paths still referenced by recovery tools. Recovered 902799360 bytes; free disk was approximately 2.53GiB before targeted runtime reconciliation. Physical disk/memory admission remains required for every additional terminal; no account-count quota exists.

A real JustMarkets mentor enrollment ending794 failed during credential-free Wine bootstrap while the disk was full. Its original authenticated read-only request, root allocation, encrypted credentials and incomplete prefix were retained. Root recovery is restricted to an unexpired original request, current approved owner/licence, unchanged source selection, stopped allocation, no prepared-runtime marker and no descriptor. It preserves the incomplete prefix, recreates only that original isolated runtime, requires fresh read-only broker proof and finalizes the original owner's account through existing ownership-checked application functions. An ambiguous or previously prepared runtime is never replayed. No execution grant, risk policy or stop change is implied.

The private root helper lacked `MT5_ACCOUNT_INVENTORY=1` even though PR164's automatic master registration uses inventory. This is an independent software defect and is fixed only in the root provisioning/reconciliation context. The public application remains unchanged.

New focused verification: seven isolated recovery safety tests and the existing two-owner/two-broker application workflow extended only for the new reconciliation branch. Do not rerun old migration/build/Cloudflare work. Actual demo Start/Stop/copy acceptance still requires correct original ownership, valid licence mentor/source alignment, fresh source capture, accepted risk policy and signed bounded execution authority.

Root recovery, only after reviewing the original held request:

```
EA_ENGINE_DATABASE_CONFIG=/etc/ea-cloud/production-compatibility/active.json /opt/ea-cloud/infra/linux/.venv/bin/python <immutable-release>/infra/provisioning/reconcile-bootstrap-enrollment.py --request-id <original-request-uuid> --helper <immutable-release>/artifacts/api-server/dist/lib/bot-session-host.mjs
```

The result must be a real broker proof and connected original-owner record, not just successful Wine initialization. On failure retain every prefix/credential/journal and keep both stops. Never reconstruct an owner session from database hashes. Final runtime evidence and remaining owner instructions must be saved beside this runbook before ending the task.
