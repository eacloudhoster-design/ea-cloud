# Safe automatic recovery after PR #202

The owner's latest genuine Start reached broker-ready active execution on the existing demo pair. A prior attempt had failed because engine-controller required a reachable broker to export original ownership while its SDK/terminal were being handed over. Fresh ownership now comes from the existing approved database associations, with account, owner, role and explicit broker/mode matching. The new root-only `--owned-identity` export does not decrypt or export credentials and makes no SDK request. It does not establish broker readiness: the signed, isolated worker must still verify actual identity, terminal path, account mode, permissions, stops, journal and risk policy before any execution. Conflicting ownership remains excluded.

The official SDK returns unavailable/None during transient disconnects. Nonfinancial identity/read/initialization failures, transport timeouts and SQLite busy/locked fences now deny the current operation without inventing an unknown-fill hold. Actual account/path/mode changes still hold. Loss of identity or confirmation **after order submission** still creates a durable uncertainty hold; tests prove this behavior. Existing holds and journal history are never cleared by reconnecting. No ownership, risk, emergency-stop or replay protection was removed.

A restarted worker previously inherited an already-consumed signed authorization from its systemd credentials. The supervisor now checks the existing replay ledger before loading the SDK and exits 77 when fresh authority is needed. `RestartPreventExitStatus=77` stops unsafe local replay loops. The existing root controller observes the unavailable worker, verifies current authenticated owner intent/licence/credentials, and performs fresh grant handover. Stop supersession remains authoritative throughout; no cached grant or expired browser session is fabricated.

## Actual nonfinancial verification

- Broker-confirmed master/follower positions and pending orders were empty; execution was real, demo and free of holds.
- One bounded supervisor SIGKILL triggered automatic recovery in **119.81 seconds**. No manual Start, login, SDK grant, hold removal or financial request was issued by the verifier after the interruption.
- The controller created fresh authorization and a new SDK epoch in the original journal, restored worker/copy engine readiness and persistent Running status. Existing order/replay history remained intact; final holds were zero.
- A separate service restart check exercised the consumed-grant guard. The consumed-grant guard logged `ENGINE_FRESH_SESSION_REQUIRED`, exited 77, and the controller automatically restored active execution at 13:03 UTC from the existing authenticated intent.
- Prior broker-confirmed opening, SL/TP, full closure, Scanner market execution and mentor-specific comments are reused. No additional financial tests or live-money orders were submitted.

Focused regression: 71 adapter, 7 supervisor, 6 original-ownership export, 2 owner/role/broker/mode binding and 37 lifecycle/controller tests pass (123 total). Changed identity, post-send uncertainty, original holds, credential privacy, Stop priority and authorization replay remain covered. Earlier disconnect tests now explicitly create a pre-existing hold when checking hold preservation; an ordinary disconnected read is not an unknown financial fill.

## Deployment and rollback

Pinned roots: `core-safe-recovery-worker-v3-20261206`, `core-safe-recovery-copy-v2-20261206`, `core-safe-recovery-scanner-v2-20261206` under `/opt/ea-cloud/releases/`. Worker selector: `zzzzzzzzzzzzzz-safe-recovery.conf`; coordinator selectors: `zzzzzzzzzzzzzzzz-safe-recovery.conf`. Both authenticated demo/live paths remain enabled, with no development deadline or account-count cap. No frontend/interface, licence or customer-record changes were made.

Rollback: first assess actual account positions and owner intent; remove only these newest selectors and daemon-reload. The old adapter/supervisor retain known transient-hold/replayed-grant defects. Never reset journals, replay old requests, silently restart a stopped client or retire an unexplained hold. The recovery archive and private runtime evidence are recorded under `/var/backups/ea-cloud/engine-state/` and `/var/lib/ea-cloud/validation/CORE_AUTOMATIC_WORKER_RECOVERY_20261206.json`.

Remaining evidence limits: multi-day continuity after these new repairs has not elapsed; actual live execution, every broker end to end, broker-backed partial closure at minimum volume, and large concurrent mentor/client load are not newly certified. A genuinely uncertain financial outcome or changed account identity still requires reconciliation; safe reconnection is not permission to bypass that hold.
