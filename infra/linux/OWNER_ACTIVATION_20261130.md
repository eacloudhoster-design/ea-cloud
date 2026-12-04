# One consolidated demo activation authorization

Official production application: https://eacloudhoster.online. Continue from PR166 and the 30 November operational checkpoint. Do not repeat migrations, Cloudflare setup, builds or UI work.

## Verified existing pair

The original mentor's JustMarkets **master ending794** and their licensed client's JustMarkets **follower ending588** are both broker-verified demo accounts. The master was recovered from its original authenticated connection request. Existing licence and ownership associations match; no customer, licence or subscription needs creation or reassignment. The earlier master ending352 belongs to a different source owner and must not be substituted.

The master source alias is `ss-bc3fce5a82f10114ec`; the follower is `jm-client-demo`. Source gold `XAUUSD.m` is a 100-ounce contract, with minimum and step 0.01 lots. The follower's previously verified gold contract is also `XAUUSD.m` with the same minimum/step. Refresh both immediately before acceptance. The recovered master was empty at inspection. Empty positions AND pending orders on BOTH accounts, fresh advancing quotes, verified broker clock offsets, original owner sessions, source capture, journal reconciliation and healthy stop monitoring remain mandatory before activation.

## The single owner response still required

Confirm all of the following together, with NO credentials in chat:

1. The actual mentor/master owner and client/follower owner approve this existing **794 → 588** demo pair.
2. Risk: fixed 0.01 lots; allocation100%; max lot0.01; gross exposure0.02 lots; max2 open trades; daily drawdown1%; only `XAUUSD.m`; authorization3600 seconds without renewal. Broker partial-close testing stays deferred; do not increase volume.
3. Specify the date, time and timezone of the tradable window; permitted source entry side(s); maximum total source entries; and whether owners or the operator will create those DEMO entries. Two entries allow an initial copy and a post-Stop non-copy check, provided the owner explicitly approves that count. No entry side is chosen by the engineer.
4. Explicit permission for installing the read-only source observer with WebRequest to the official origin, follower algorithmic/external Python trading, demo SL/TP modifications and full test closures, temporary retirement of global stops after preflight with the restoration guard armed, and cleanup of ONLY test-created tickets. State separately whether demo pending-order/cancellation checks are permitted. No real-money trading is permitted.
5. Supply only the protected file paths containing each original owner's current authenticated session, as described below. These sessions authenticate the actual owners; a project-admin session or a database hash is not a substitute.

The prepared input is `/root/ea-cloud-paired-demo-approval.pending.json`, root0600. It remains `owner_confirmed:false`, execution disabled, permissions false, with no signed approval or usable permit. Broker clock offsets remain unset until measured from fresh quotes; do not guess them.

## Secure interactive sign-in — no browser-cookie extraction

Use your own trusted interactive VPS terminal (SSH or provider console). Do not enter credentials in chat or run the helper through a terminal-recording/tee command. This private operator helper uses only the official application's existing login/profile/status/logout endpoints over verified HTTPS. It does not create accounts or licences, write the database directly, issue risk policies, clear stops or activate workers.

```bash
sudo /usr/local/sbin/ea-cloud-owner-auth --role both
```

The actual mentor owner enters their **EA Cloud email and password**, then the actual client owner enters theirs. Both prompts are hidden; these are application credentials, not broker passwords. Each sign-in receives a genuine server-issued secure session and verifies the original account identity. Client verification also requires that the current licence resolves to this master owner. Wrong-owner/setup-only sessions are refused; sessions are never fabricated from response identity hints or database hashes.

If the mentor has already succeeded, retry only the client:

```bash
sudo /usr/local/sbin/ea-cloud-owner-auth --role client
sudo /usr/local/sbin/ea-cloud-owner-auth --role both --verify
```

The repaired helper privately preselects the existing follower owner's application email and asks for its password twice. It preserves password spaces/Unicode, rejects terminal paste-control bytes before transmission and reports precise safe API error categories. It does not sign the mentor in again or overwrite its successful session. See `CLIENT_AUTH_REPAIR_20261201.md` for the verified request comparison and test evidence.

If the owners authenticate separately:

```bash
sudo /usr/local/sbin/ea-cloud-owner-auth --role mentor
sudo /usr/local/sbin/ea-cloud-owner-auth --role client
sudo /usr/local/sbin/ea-cloud-owner-auth --role both --verify
```

The helper saves only the verified sessions, root-owned0600, at the existing protected paths `/root/ea-demo-sessions/mentor-794.portal.cookie` and `/root/ea-demo-sessions/jm-client-demo.client.cookie`. It does not save passwords or print cookies. Existing valid sessions are reused after original-owner verification. Authentication alone never approves trading or changes the pending authorization.

After both owners have authenticated, report only **“Both owner logins verified”** and return the consolidated consent/settings above. Stay signed in during acceptance. The next approval is a single3600-second demo window beginning only after explicit activation confirmation and successful preflight, without renewal. Source entry side(s), maximum total entries and who places them still require owner confirmation. Two entries permit the initial copy and post-Stop non-copy check; no financial side is selected implicitly. Pending-order and broker partial-close checks remain deferred unless separately approved; never increase the0.01-lot cap.

After the engineer has verified Stop, restored restrictions and finished test-only cleanup, revoke these helper-created sessions through the normal logout endpoints:

```bash
sudo /usr/local/sbin/ea-cloud-owner-auth --role both --logout
```

This revokes only the supplied helper sessions; it does not log out other browser sessions or alter customer data. Keep sessions available until Stop/cleanup/restriction restoration are complete.

## Engineer sequence after confirmation

1. Revalidate demo identities, ownership/licence, exact contracts/volume grid, BOTH empty inventories, fresh source/follower quote clocks, no journal holds and healthy stop monitoring. Refuse the window if any prerequisite is uncertain.
2. Use the existing authorized source owner's EA workflows to prepare/install the read-only source observer; require fresh authenticated heartbeat and inventory. No observer build currently has a heartbeat or copying enabled. Do not install an unrelated strategy or fabricate its token/owner approval.
3. Complete only the confirmed fields in the pending input; apply the existing signed policy helper using the current immutable controller helper. Keep execution disabled during preparation. Revalidate current sessions immediately before issuance; no permanent or renewed grant.
4. Arm the existing stop-restoration guard for the remaining authorized window while BOTH stops are still present. Only then may explicitly authorized terminal permissions and global-stop retirement occur. Preserve their contents and monitoring. Use the established queue/controller execution profile for the approved window only.
5. Actual client Start must produce real SDK worker/capability proof, copier permit and active runtime acknowledgement. Enable only the authorized observer's copying once the receiving bridge is ready. Verify broker-backed entry, exact 0.01 follower copy, SL/TP, full closure, refresh/login/reconnect persistence, Stop revocation and no further copying. Pending-order checks require separate explicit permission. Do not treat HTTP202 or a database preference as success.
6. Stop, reconcile and close/cancel only test-created exposure under the approved cleanup permission. Restore BOTH stops, read-only terminal permissions and management-only standby; retire grants/permits, preserve evidence and verify recovery. Any unexpected state triggers immediate stop restoration; do not renew an expired grant.

This preparation is not a successful trading acceptance result. Actual demo Start/Stop and copying remain pending owner authorization and evidence.

## Status service repair — December 1, owner sessions verified

Both existing protected owner sessions and the original licence relationship for demo master ***794 → follower ***588 now verify through the official production application. No credential re-entry is required. The intermittent 503 was caused by concurrent same-account status requests receiving STATUS_BUSY in the private VPS service. Commit 2c2157a shares only simultaneous credential-identical verification; different credentials remain isolated and successful proof is never cached. The existing transport interpreter and broker-proof rejection handling are preserved.

The immutable private-service release status-coalescing-2c2157a188cf is deployed. Three simultaneous private requests and four simultaneous hosted requests passed; hosted checks included actual broker proof. Follower positions and pending orders were both empty. Four focused service tests and fourteen helper tests passed. Helper commit 2d812f8 reports broker outages separately from authentication failures; both session files are preserved. Evidence is in /var/lib/ea-cloud/validation/owner-*-20261201.json.

Resource observation: disk 1.9 GiB available, RAM 540 MiB available, swap 2046/2047 MiB used. Avoid duplicate status subprocesses and unnecessary worker restarts; reassess capacity before additional terminals. No failed systemd units were observed.

Execution is still disabled: the source observers have no authenticated heartbeat, no approved risk policy is installed, and both emergency stops remain intact. Owner authentication does not authorize trading. The existing proposed 0.01-lot, XAUUSD.m, 3600-second policy remains pending explicit consent, source side/operator selection and permitted test actions. Broker partial-close testing remains deferred. No orders were submitted. Do not claim Start/Stop/copy acceptance until bounded owner-authorized broker-backed testing passes.

Read-only recheck (does not request credentials or enable execution):

```bash
sudo /usr/local/sbin/ea-cloud-owner-auth --role both --verify
```

## Superseding acceptance checkpoint — 2 December

Both original owner sessions and explicit consent in both roles have been verified. The first signed window expired without source trades; original restrictions are restored. Do not repeat login or infer another window. Read DEMO_ACCEPTANCE_REPAIR_20261202.md and the updated BOT_EXECUTION_CHECKPOINT_20261201.json. Next owner input is only a new bounded execution window with the already agreed scope. No first source trade may be requested before verified copier READY and source activation.
