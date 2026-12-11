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
