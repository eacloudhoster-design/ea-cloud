# Universal activation reuse and truthful status

Baseline: genuine client Start accepted 2026-12-10 22:43:55.267 UTC,
active 22:45:11.841 UTC: **76.574 seconds**. This includes about 20 seconds
terminating/restarting an already connected terminal, repeated ownership reads,
permission handover and a shared copier restart. A later old-controller recovery
Start took 88.562 seconds including hosted polling; it is not an optimized result.

Fresh private authorization on the real production database, five sequential
read-only requests over each persistent host helper:

- Original warm proof: 3514, 3511, 3506, 3511 ms.
- Optimized warm proof: 303, 302, 307, 303 ms.
- First process/connection initialization: 6338 -> 2531 ms.

These are database authorization measurements, not broker order or full Start
measurements. The five-second healthy Start target must be assessed separately
from first-time master observer compilation and terminal permission handover.

Changes apply by original authenticated owner and current licence, with no
mentor, bot, broker or account-number special case:

- One fresh MVCC authorization snapshot; no entitlement cache.
- Healthy original terminal reused after reader shutdown. Fresh signed approval,
  exact owner/identity proof and grant-checked terminal permissions still required.
- Source reuse requires the original capture token, current source selection,
  fresh healthy heartbeat, matching template revision and root startup descriptor.
- Shared copier consumes an atomic root-owned, group-readable live permit.
  Joining or renewing one client no longer restarts peer copying. Empty permits
  pause dispatch while retaining database connections, without granting execution.
- Per-account guards, SDK grants, emergency gate, durable journals, ordered claims
  and Stop fencing remain authoritative. An expired/unsafe permit fails closed.
- Status polling reads fresh controller state, without re-running activation.
  Account financials remain independent; last verified values during handover
  are display-only and explicitly marked unavailable/stale.
- Concurrent identical account reads coalesce only while in flight. No cached
  connection or execution permission is used to start or dispatch.
- Duplicate authenticated Start reuses a fresh active session; Stop always
  persists a new fence. Client transition polls do not overlap.

Regression evidence under `/var/lib/ea-cloud/validation/start-fast-*` includes
12-mentor/12-client authorization isolation, revoked licence/password/Stop cases,
existing multi-client fanout simulation, browser-session integration, controller
lifecycle, root permit safety and consumer draining. Simulation is not broker
acceptance. Existing copy/scanner broker acceptance evidence is retained.

## Deployment and rollback

Build the reviewed checkout with `pnpm --filter @workspace/api-server run build`.
Use `infra/linux/deploy-start-reuse.py --base <existing-release> --release
/opt/ea-cloud/releases/<new-name>` for preflight, then add `--apply`.
The script pauses trigger timers before controllers, drains the copier, mirrors
only an existing valid permit, installs reversible unit overrides and verifies
native worker PIDs. It submits no orders and does not extend authority.

Systemd requires `RuntimeMaxSec=infinity` for this continuously gated consumer;
`0` on this VPS means an immediate timeout. Signed lease expiry remains enforced.
Always verify `/proc/<MainPID>/cmdline` against the selected release: a controller
trigger timer can otherwise start the previous command during deployment.

The root-private `START_REUSE_DEPLOY_*.json` record lists exact overrides. To
roll back, pause controller trigger timers, drain the copier, remove only those
overrides, daemon-reload and start copier/controllers, then restore timers.
Do not reset journals, clear holds or replace credentials. If a lease expired or
a hold was recorded, use the genuine authenticated Start workflow after checking
broker identity, positions/orders, source health and the recorded failure.

No financial testing or customer/licence changes are required for these changes.
The mandatory mentor-specific `MentorBotName | EA Cloud` formatter is unchanged.

Recovery validation also identified the root consumer's `UMask=0077` stripping
reader-group permission from newly published permit files. Publication now sets
0640 explicitly after assigning the designated group; a restrictive-umask
regression test covers renewal. No world-readable permit is introduced.

Source compiler and URL permission operations must use the original account's
Wine namespace through isolated `PrivateTmp=no` transient services. Running
these inside the controller's private temporary namespace can spawn a separate
Wine desktop, lose effective WebRequest permission and wait for a nonexistent
bound window. The consumer sandbox remains intact. Source URL configuration
requires an originally bound mentor, keeps algorithmic trading disabled and
verifies unchanged trading permissions. Template revision is recorded only after
successful installation/reuse, never before a failed compilation or UI step.

## Follow-up: complete status projections and shorter private transactions

The deployed relay had additional provisioning-proxy and precise error-handling
work absent from the checkout. That implementation is retained in source; the
repair must not replace it with an older status-only relay. Native status,
read-only probes, gateway and relay now carry actual profit/leverage as well as
balance/equity. A missing optional financial field no longer hides other values.
Actual official-app evidence confirms connected balance/equity/P&L with the bot
Stopped (`START_REUSE_STOPPED_FINANCIALS_20261211.json`).

Authenticated intent now reads browser credential/runtime together and writes
settings, command, runtime and scanner Stop fences in one mutation statement,
under the existing owner advisory transaction lock. Finish uses the same fenced
atomic pattern. Duplicate pending/healthy Starts retain their nonce; repeated
Stops always create a new nonce. A late completion cannot overwrite a newer Stop.
The frontend distinguishes local pending intent from actual Running and prevents
repeated identical clicks from restarting an in-progress activation.

A fresh private owner snapshot can be forwarded over root-only stdin rather than
opening another database connection in each subprocess. These facts are checked
for original enrollment, exact account/owner, uniqueness and five-second freshness.
Copy ownership is freshly queried for all currently authorized clients in one
snapshot, including licence/password revocations and selected-account conflicts.
It contains no passwords. Actual SDK capability, signed grant, lease deadline,
emergency and journal checks remain mandatory; standalone CLI calls retain the
independent ownership-export path. Failed SDK warm-up no longer repeats an
expensive global ownership export on each readiness poll.

Stop first revokes the native worker. A healthy terminal then disables both
algorithmic and external-Python trading in its exact bound Options dialog and
must pass a real read-only SDK identity proof. A cold terminal restart remains
the fallback. Explicit idle copier permits contain **zero** accounts and grant
no financial execution; they retain database connections across Stop/restart.
Idle startup does not depend on an MT5 gateway still binding its HTTP listener.

Measured before the final intent-transaction reduction:

| Measurement | Actual result |
| --- | ---: |
| Original accepted Start to active | 76.574 s |
| Latest measured controller lifecycle | 17.764 s |
| Latest measured website Stopped-to-Running | 23.779 s |
| Repeated healthy website Start, same worker/command | 2.693 s |
| Website Stop, with actual read-only restoration | 14.491 s |
| Warm ownership authorization | approximately 0.303 s |

These are non-trading activation measurements on the existing authorized demo
pair. **Five-second Stopped-to-Running is not established.** Actual Windows
import profiling measured 2.316 s for worker imports, 0.413 s for Uvicorn and
0.690 s for SDK import, 3.882 s launch-to-exit, without SDK initialization or
orders. `engine-startup-timing.json` beside each worker's owned journal separates
private packet/import/binding, HTTP lifespan and first broker snapshot readiness.
A process-ready metric is never treated as broker execution readiness.

Actual renewal has also been verified with SDK and copier PIDs unchanged and
renewed permit mode 0640. Existing broker trade/comment/scanner acceptance is
reused; no financial test orders were placed for this optimization.

Current private deployment records:

- `/var/lib/ea-cloud/validation/START_REUSE_DEPLOY_*.json`
- `/var/lib/ea-cloud/validation/ACCOUNT_FINANCIALS_DEPLOY_20261211.json`
- `/var/lib/ea-cloud/validation/START_REUSE_WARM_CYCLE_20261211.json`
- `/var/lib/ea-cloud/validation/START_REUSE_ACTUAL_RENEWAL_20261211.json`
- `/var/lib/ea-cloud/validation/start-fast-*`

The financial-status deployment record lists every unit override and the prior
`statusDriver` selector. Rollback restores only that selector, removes only the
listed overrides, reloads systemd and restarts gateway/relay/private status and
already-active read-only services. Worker template changes apply on the next
safe lifecycle; do not restart active financial workers just for display fields.
No customer record, licence, journal, account prefix or credential is reset.

Final isolation checks retain **all** originally owned, licensed active SDK
accounts, not only the account currently shown by the client settings card.
A missing required target cannot borrow another healthy client's permit to
appear Running: the issuer must include every account this Start actually
approved. New regression cases cover multiple accounts under one owner and a
healthy peer with an unavailable requested target.

The existing account card retains only last verified financial readings during
a same-session, same-account refresh failure. Its connection label becomes
unconfirmed; connection/execution permission is never inherited from the old
snapshot. Another account/server/session cannot inherit those values. No layout,
forms, themes or trading controls are added.

The independent `ea-bot-readiness-controller` now validates active sessions with
one fresh multi-owner SQL snapshot, parallel native capability checks and
command-fenced heartbeat batches. It cannot grant execution, provision accounts,
start/stop workers or clear holds. A long activation cannot starve another
client's readiness. The lifecycle controller still owns signed renewal and
recovery, and renews earlier when independent checking is enabled. Stop has its
separate consumer and every batch rejects stopped/superseded/expired sessions.
Stale readiness is explicitly unconfirmed rather than a fabricated Stopped state.

Install from a reviewed, built checkout with a new release directory:

```bash
sudo python3 infra/linux/deploy-independent-readiness.py \
  --base /opt/ea-cloud/releases/universal-start-reuse-v2-20261211 \
  --release /opt/ea-cloud/releases/universal-readiness-NEW
sudo systemctl status ea-bot-readiness-controller ea-bot-session-controller
sudo journalctl -u ea-bot-readiness-controller --since '-10 minutes' --no-pager
```

Deployment records original overrides under root-only validation files and checks
that SDK/copier PIDs are unchanged. On failure it restores those overrides and
removes the new checker. For manual rollback: stop the session-controller timer,
stop the lifecycle/Stop/scanner controllers, restore each exact `old` override
from the deployment JSON, disable/remove only the new checker unit, daemon-reload,
then restart the three controllers and timer. Never restore account state,
credentials, leases or execution journals from a code rollback.

Actual production nonfinancial isolation check: the main lifecycle controller was
paused for **26.689 seconds**. Four authenticated official-site samples all
reported Running and their readiness timestamps advanced continuously. Native
worker and copier PIDs were unchanged; both demo accounts remained broker-confirmed
flat. Evidence: `START_REUSE_INDEPENDENT_READINESS_20261211.json` in the private
validation directory. A cold first deployment exceeded the initial eight-second
health wait and rolled back; the unchanged SQL subsequently passed against actual
PostgreSQL. Deployment now allows cold startup before requiring fresh proof.

Final regression: 63 controller tests passed, plus the four focused Node suites
covering actual route/browser auth fixtures, twelve isolated mentors, command
fencing, account-display isolation and client pending/Stop/remount behavior. These
are automated fixtures/simulations, not additional broker trade acceptance.
Both TypeScript projects and the API build passed. Existing broker trade evidence
is preserved; no financial orders were sent for this change.
