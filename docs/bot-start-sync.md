# Bot startup and status rollout

The UI posts a single copyingEnabled intent to /api/app/trading-controls. Pages routes this path to MT5_MANAGEMENT_ORIGIN when configured, otherwise BACKEND_ORIGIN. Identify the actual service first. The API verifies the browser session, app access and client authorization. In queue mode it serializes commands per owner in PostgreSQL. The existing controller verifies ownership and entitlement, claims the latest command, checks terminal/SDK and copy authority, and publishes a fenced result. An accepted command does not establish execution.

## Preflight

* Record the release IDs on Pages, the serving API and the controller. Check the API startup event bot_execution_configuration. A management-only profile rejects Start by design. Preserve the approved profile, emergency stops and external consumer settings. Do not enable execution as a troubleshooting step. The current queue producer guard in index.ts pins PUBLIC_WEBSITE_ORIGIN to the original domain. Browser trust for the new domains is separate.
* Verify app_access.app_access_enabled exists on the serving database. A missing migration breaks client access before queueing. Do not assume the previous registration incident was repaired. Verify the session and command migrations against that same database. No schema change is part of this release.
* Check a redacted PATCH and GET pair. A 401/403 requires checking session, access and origin. Inspect a 409 reason before retrying. A 202 means pending. Compare bot_control_intent commandId and ackMs with client network timings. ackMs covers intent persistence only. A high network time with a low ackMs may include cold start, proxy, session or licence checks.
* For an affected owner, use a bound integer parameter in this read-only query. Keep results private.

```sql
SELECT r.command_id, c.action, c.state AS command_state, r.state AS runtime_state,
       r.desired, s.copying_enabled, r.error_code,
       clock_timestamp()-c.created_at AS command_age,
       clock_timestamp()-r.updated_at AS runtime_age, r.expires_at
FROM ea_bot_runtime r
JOIN ea_bot_commands c ON c.id=r.command_id AND c.owner_id=r.owner_id
LEFT JOIN client_settings s ON s.client_id=r.owner_id
WHERE r.owner_id=$1;
```

* Pending with no claim requires checking the existing controller poller, bot_waiting_for_ownership, bot_enrollment_wake_failed, verified owner publication and scanner locks. For claimed commands correlate bot_activation_stage and bot_execution_transition by command ID. Check the assigned terminal's connected identity, SDK readiness, expiry, policy and source observer health. Do not clear holds, rewrite runtime rows or automatically replay commands.
* Queued Running requires enabled settings, active runtime and fresh, unexpired readiness. A stale heartbeat is unconfirmed. The client checks pending status about every 1.5 seconds and active queue status every 5 seconds while visible. The 90-second warning ends the busy state only. The command may still complete. Stop remains available during Start. Existing Stop semantics apply. No new trade-close operation is introduced.
* Symbol mappings are saved and verified before Start. The copier reads settings and symbols from the database. Fixed and multiplier sizing retain the existing policy gates. Visual modes are presentation preferences. No visual mode grants a new trading strategy.

## Release

Validate on the isolated stack first. Publish the API build on the actual upstream, retaining its existing start command. Roll the controller file through the existing private release process after confirming a safe handover window with no in-flight activation. Preserve journals, leases, independent Stop and readiness services. Never start another controller or restart MT5 to apply this UI fix. Publish the combined Cloudflare Pages build including /ea-app/. Confirm the deployed revisions. With an authorized demo only, check one Start, duplicate suppression, Stop during startup, confirmed Stop and Resume, including a browser refresh. For rollback restore the previous matched releases in a safe handover window without editing command history.
