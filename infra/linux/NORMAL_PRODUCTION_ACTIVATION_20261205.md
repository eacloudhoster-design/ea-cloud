# Normal authenticated production activation — 5 December 2026

Activated at03:18:51SAST on the existing VPS following PR196. The actual owner confirmed that the replacement restic password is securely escrowed outside the VPS. This confirmation is recorded in the private rotation and cutover audits. No additional launch approval, purchase, migration, live-money test order or repeated broker acceptance was required.

## Applied configuration

Both `ea-bot-session-controller` and `ea-scanner-session-controller` use `/etc/systemd/system/<unit>.service.d/zzzzzzzzzzzz-normal-production.conf`, containing the versioned `normal-production.conf` profile:

- Execution coordination enabled for demo AND live accounts.
- Authorization mode authenticated; automatic original-licence routing and Scanner queue enabled.
- No effective development deadline, acceptance-window or drawdown-waiver environment keys.
- The3600-second renewable native authorization lease remains a permanent security control, not a customer testing window or developer approval requirement.

Render's matching live-account status permission/authentication/routing configuration was already merged and applied before cutover. Its live PR196 deployment was dep-dc9m93sipgvc739hdg7g. Official frontend and API at `https://eacloudhoster.online` served commit62e7593459ae9620aab70e9521046b0109e71c2a during the post-cutover check. Later documentation-only merges may advance the displayed commit.

Retired ONLY the two operator-maintenance stop files whose exact contents stated that replacement-password escrow was pending: `XAUUSD.STOP` and `XAUUSD.CLEANUP_STOP`. Original files are retained privately under `/var/lib/ea-cloud/production-activation/cutover-20261205/`. Their legacy filenames did not restrict trading symbols. Root stop publisher now reports stops_active:false with fresh verified metadata. All account-specific emergency/risk stops, signed grants, owner fencing, broker constraints and client risk settings remain enforced. No customer profile, licence, subscription or account ownership was changed.

## Actual final verification

- Both execution coordinators, independent Stop controller, gateway, management API, private provisioner and root stop publisher active. Coordinator restart counters0 after cutover.
- No unresolved journal holds on enrolled accounts. Pre-cutover bot commands and Scanner execution queues empty; all desired-running flags false. Historic signals remain terminal:217 success/91 failed; none were reset or replayed.
- Four original owned MT5 accounts remained connected and flat. Their current terminal permissions stayed read-only until their owners explicitly request Start/Execute. No customer bot was silently restarted.
- Existing protected mentor/client sessions passed original-owner and licensed-pair checks via GET only. Client engine status reported verified connected demo account, requested:false and copier state:paused. This is an honestly stopped account, not a claimed running worker.
- Authenticated Scanner status returned HTTP200 and executionAvailable:true. The check included the real protected browser session and matching legacy identity hint; no hint was treated as authentication. Unauthenticated access remains protected. No new scan, execution request or order was submitted.
- Official API liveness and database readiness passed. DB sample7 client connections including diagnostics against17 ordinary slots; no connection exhaustion observed.
- Current Gmail delivery proof, remote backup, repository integrity and checksum-matching recovery proof remain verified. Both email and offsite timers enabled. Exposed old repository password/key versions stay revoked.

Preserved broker acceptance: copying opening8.506s, SL/TP6.547s, closure6.112s; mandatory mentor-specific broker comments verified for both copying and Scanner; Scanner current-market execution with original SL/TP and selected sizing verified previously. Nothing in this cutover changes the formatter or execution architecture. Mandatory comment remains `[Mentor bot name]| EA Cloud`, shortening only the bot name when required by the broker/SDK while preserving `| EA Cloud` exactly. Live order execution was NOT financially tested and no additional broker certification is claimed.

## Normal customer operation

Use the official website. Mentors connect their master through Master Account; clients connect their own account through the client application. Existing valid licences resolve the correct mentor automatically. Each account owner's authenticated Start remains necessary: the bot moves to Running only after its execution worker and required source connection genuinely become ready. Stop fences new copied entries without unexpectedly closing existing positions. Scanner Execute requires its own authenticated confirmation and valid entitlement/signal/risk checks. Server-side sessions continue independently of the phone/browser under renewable authorization; no developer one-hour acceptance process is required.

The platform is enabled, but zero active customer bots at cutover is expected because every stored desired flag was false. Platform activation is not permission to manufacture customer consent or start orders independently.

## Capacity limitation, not a product quota

At cutover: about3.05GB free disk,2.01GB available RAM and load1.50 on2CPUs; baseline operational reserve passed. Disk remains approximately95–96% used, so administrator capacity warnings are appropriate. Exact new-terminal image plus Wine first-boot growth and management reserve does not currently fit. NEW terminal provisioning therefore remains capacity-deferred before queue claim, without evicting existing accounts or fabricating connection success. Registered mentors/clients have no newly introduced count limit. The owner-approved progressive upgrade strategy remains; physical headroom must be reclaimed or expanded for additional simultaneous terminals. No purchase occurred.

## Evidence, recovery and rollback checkpoint

Private evidence under `/var/lib/ea-cloud/validation/`:

- `NORMAL_PRODUCTION_ACTIVATION_20261205.json`
- `NORMAL_PRODUCTION_HTTP_20261205.json`
- `PRODUCTION_AUTHENTICATED_STATUS_20261205.json`
- `NORMAL_PRODUCTION_SCANNER_READINESS_20261205.json`
- `production-final-queue-preflight-20261205.json`
- `PRODUCTION_CUTOVER_RECOVERY_BUNDLE_20261205.json`

A focused private post-cutover configuration archive was added under `/var/backups/ea-cloud/engine-state/production-cutover-20261205T012404Z.tar.gz`, including both applied profiles and cutover metadata. It was byte-verified locally, included in the next successful encrypted remote backup and restored separately for SHA256 verification. Existing backups were not deleted and restored configuration was never executed.

The normal profile is versioned for recovery; pinned runtime releases and consistent journal/credential bundles remain in the existing recovery system. Restore with execution inhibited, reconcile broker positions/orders/deals and journal ownership before restoring customer execution. Never replay historical Start/Scanner/copy requests or restore the exposed old recovery password.

To roll back the platform configuration, first assess active customer sessions and positions; use the existing authorized Stop/emergency workflow as appropriate. Reassert reviewed maintenance stops if inhibiting execution is required, remove ONLY the two new normal-production coordinator drop-ins, daemon-reload and restart the coordinators. Previous execution-disabled profiles remain beneath them. Do not reset journals, close positions, alter licences or silently restart clients. The recorded retired stops and previous profiles are the rollback checkpoint; a future rollback must reflect its actual reason rather than falsely claiming key escrow is still pending.

No further owner authorization is pending for this completed cutover. Additional account onboarding depends on real resource admission and each genuine owner's normal application authorization.

## Core policy compatibility fix after activation

The existing client form saves an empty `symbolFilters` text value. Production policy parsing previously attempted `json.loads('')`, blocking new Start/Scanner policy creation and subsequent lease renewal. Seven existing settings rows use this representation. Empty/whitespace now has the same unrestricted-symbol meaning as unset/empty-list values; malformed explicit filters still fail closed. No customer row or risk limit was rewritten.

Six focused policy tests pass, covering copying and isolated Scanner scopes, ownership/live authorization, mentor isolation and preserved limits. A read-only preview using the original account's real ownership/settings/policy passes without issuing a grant, starting a worker or submitting an order. Existing broker acceptance remains preserved; no new source/Scanner trade is needed for this repair.

Current coordinator releases: `/opt/ea-cloud/releases/core-symbol-filter-copy-20261205` and `/opt/ea-cloud/releases/core-symbol-filter-scanner-20261205`. Each is byte-identical to its prior runtime except `infra/provisioning/production-execution-policy.py`. Persistent `zzzzzzzzzzzzz-core-symbol-filter.conf` drop-ins change only ExecStart; the normal authenticated demo/live profile remains effective. To roll back only this parser deployment, remove those two drop-ins, daemon-reload and restart the coordinators after assessing active sessions. Do not restore development deadlines, alter licences or reset journals.

Private deployment evidence: `CORE_SYMBOL_FILTER_DEPLOYMENT_20261205.json` and `CORE_REAL_POLICY_PREVIEW_20261205.json` under `/var/lib/ea-cloud/validation/`. A genuine owner Start through the existing app remains necessary to activate that owner's stopped account; operator diagnostics must not manufacture consent.

## Actual owner Start: source observer repair

The owner's genuine Start reached the controller but failed before follower provisioning. Source startup had set global algorithmic trading on, while source cold proof correctly requires it off. In addition, an existing observer token caused the installer to omit the chart symbol; after restart the capture EA had no chart to attach to. Startup now keeps algorithmic trading, live EA trading and DLL imports disabled and always uses a broker-verified chart symbol. Chart attachment does not restrict account-wide capture. Actual backend heartbeats resumed with source trading disabled. No source order, licence change or replacement ownership was introduced.

PR #199 also adds an optional expected-command header to authenticated Start/Stop requests. The database owner lock checks the current command before changing settings or queuing another intent, so a repair retry cannot override a newer Stop. Existing UI requests are unchanged. Targeted regression, TypeScript checking and API build passed.

Pinned coordinator runtimes are `core-source-start-copy-20261205` and `core-source-start-scanner-20261205`; the only differences from their previous releases are the supervisor and source installer. The `zzzzzzzzzzzzzz-core-source-start.conf` coordinator drop-ins select them. Source installer selects the same supervisor for each originally owned mentor; no account number is hardcoded in this fix. Private deployment evidence: `/var/lib/ea-cloud/validation/CORE_SOURCE_START_DEPLOYMENT_20261205.json`.

To roll back this deployment, assess active account sessions and positions first; remove only these newest coordinator drop-ins and restore the recorded previous source supervisor if required. Do not reset journals, replay historical orders, erase ownership, reapply development deadlines or manufacture Start consent. Previous source startup has known readiness defects and must not be represented as healthy.

At 02:20:11 UTC the guarded, genuinely authenticated retry reached `active` for the existing client36 and mentor2. The owner originally pressed Start; the retry used the original protected browser session and required the exact latest failed command. It did not fabricate consent or overwrite a later Stop. The follower worker and copier are running; capability proof is execution-enabled, non-simulated, demo, no journal holds, no active emergency stop. Official authenticated controls subsequently report copyingEnabled/copyingRequested/botRunning all true and executionSession active. Both original account connections are broker-verified; master execution remains read-only, and client copier state is worker_permitted. Source heartbeats are fresh and copy_enabled true. The normal hourly signed lease is automatically renewable from the ongoing authenticated owner intent, not a development cutoff. No new financial orders or repeated broker acceptance tests were initiated.

Current runtime recovery archive: `/var/backups/ea-cloud/engine-state/core-source-start-runtimes-20261205.tar.gz`. Additional private evidence: `CORE_ACTIVE_WORKER_20261205.json`, `CORE_ACTIVE_OWNER_INTEGRATION_20261205.json`, `CORE_OWNER_START_CHECKPOINT_20261205.json`. A later Stop or safety hold takes precedence over this historical checkpoint; always read current runtime status.
