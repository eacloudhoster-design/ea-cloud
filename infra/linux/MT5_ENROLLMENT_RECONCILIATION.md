# MT5 enrollment reconciliation

PR #205 handled known failures before allocation and documented a one-time recovery. The recurring consumer now checks older review holds with erased credentials. It checks a bounded number of rows per cycle, including when there is no capacity to create a new terminal.

The private provisioner requires its existing service credential. Its hash-pinned driver takes the allocator lock and checks the existing SQLite ledger and audit trail, the static registry, enrollment descriptors, account-specific files, supervised services and processes. It seals the original request ID under that lock. The application releases the unchanged review row only after receiving the exact no-allocation receipt, recording the transition in the existing audit trail. Repeated checks are safe, and the sealed request cannot be replayed. If any evidence conflicts or is unavailable, the existing hold remains.

The owner must submit fresh credentials through the existing Connect form. A new authenticated attempt uses a new request ID; it never reuses the erased password or silently clears the old review record. The private allocator may reuse a stopped, never-verified terminal only when the owner, account, broker and role exactly match, all account processes/services are inactive, the credential configuration denies execution, and no enrollment descriptor exists. It preserves encrypted credential history and original audit evidence, fences the old request ID, and requires fresh broker identity proof before linking. Different owners, verified accounts, active resources and uncertain stop outcomes are rejected. An incomplete bootstrap still requires its separate retained-terminal review. Dispatched requests still require fresh broker authentication before becoming Connected. A previously allocated terminal whose broker login failed still requires the existing retained-terminal recovery procedure, because the presence of an allocation prevents treating it as an unstarted request. No saved credentials, account ownership, licences, stops, or execution permissions are changed by automatic reconciliation.

## Production rollout

Deploy the reviewed merge commit through the existing Cloudflare and Render Git integration. The hosted consumer, if explicitly enabled, needs the additive migration applied first. The production provisioning VPS uses the private timer and helper. Start from a clean checkout of the reviewed commit on that VPS with the usual dependencies installed. Confirm the existing private timer is the sole provisioning dispatcher and allow any in-flight request to finish before running the command.

Run one command from that checkout:

```sh
(cd artifacts/api-server && node build.mjs) && sudo python3 infra/linux/deploy-enrollment-reconciliation.py
```

The installer applies the idempotent timestamp migration over the existing TLS-verified database connection, checks for the PR #205 audit constraint, pins the private service and consumer to the commit, and resumes the timer if it was running. It does not restart terminal, copier, Scanner, or execution services. If the consumer is busy, retry after its current request finishes. The original provisioning config and selectors are retained in the root-only release backup. For rollback, restore those selectors and config and restart only the private provisioner during an idle enrollment window. Keep the additive column, audit records, and request fences.

Check the timer journal for `readonly_enrollment_reconciled`. Verify the owner sees the fresh-credentials prompt and can complete an authenticated connection through the portal. Check the request audit and fresh account status on the authenticated production system. Health endpoints alone do not prove an account is connected.

## Trading comments

Updated MT5 workers generate `{MentorBotName} | EA Cloud`, truncating only the bot name to the SDK's verified 29-byte limit. Existing fill receipts and old worker comments remain recognized using the exact expected legacy form for the same licensed mentor name. Copy and Scanner dispatch still use the resolved mentor name. Worker code already running will use its old formatting until the operator deploys the new worker bundle through the existing maintenance process. Apply that bundle at the next authorized worker rollout without restarting active sessions for this enrollment change.

## Verification scope

Run the private provisioner HTTP tests, driver tests, SQL integration, broker routing simulation, Scanner comment and owner-isolation tests, and Start/Stop recovery tests before release. These fixtures exercise eligibility, identity fencing, account-specific routing and lifecycle actions without placing broker orders. Live authentication, production reconciliation and deployed execution are separate verification steps.

## Broker directory and continuous verification repair (10 December)

A fresh BLACKOUT EA master request reached the API, allocated an isolated terminal, and failed SDK initialization with -10005. The generic image contained no broker server directory. A credential-free official Exness installer supplied only public program/directory assets; the same still-valid owner request was explicitly reviewed, its prepared runtime retained, and actual SDK account/server/demo identity verified before linking. No orders were submitted. SWIFT's retained request was not changed.

All five configured broker image profiles now contain pinned public `servers.dat` metadata and the vendor compiler needed by the generated cloud observer. The image publisher copies no accounts.dat, account credentials, strategy files, certificates, profiles, trade history or Wine prefixes. Deriv/XM/RCG public directory seeds came from existing configured broker directories; authentication to arbitrary accounts at those brokers remains unverified until their owners connect. Missing directory/compiler assets fail before allocation rather than creating an unusable terminal.

The enrollment timer also rotates through linked, approved, selected masters whose proof is older than one hour. Only a fresh credential-bound SDK identity match refreshes verified_at; failed/disconnected/wrong-owner/wrong-mode proofs never extend it. This preserves the 24-hour source verification safeguard without requiring the mentor to keep a browser open or reconnect daily. A root-only cursor ensures fair verification; no licences, runtime Start/Stop requests or trading permissions are changed.

Prepared-terminal repair requires the explicit `--review-prepared-runtime` flag on reconcile-bootstrap-enrollment.py and the original still-valid, latest owner request. Its default early-bootstrap safeguards remain intact. Auto mode resolves only from actual broker proof. Expired authorizations cannot be revived by this tool; use a fresh normal authenticated Connect request.
