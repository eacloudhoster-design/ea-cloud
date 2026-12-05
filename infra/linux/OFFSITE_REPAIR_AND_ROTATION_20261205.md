# Offsite verification repair and exposed-password rotation

## Actual failure

The configured repository and storage credentials worked and snapshot186b5178 already existed. Verification was blocked by repository lock537d518e, created by same-host PID2680157 at02:37:16SAST. That process no longer existed; no other local restic process was running. Both `check` and key removal explicitly returned repository-already-locked. The old helper captured the useful stderr and returned only a generic configuration error. Manual helper execution did not run `ea-offsite.service`, explaining that unit's missing journal entries. The available evidence does not establish why the original process failed to release its lock.

Verified the dead local lock owner and removed only stale locks with standard `restic unlock`, never `--remove-all`. No repository recreation, snapshot deletion, historical trade replay or broker test occurred.

## Rotation performed

Generated a fresh high-entropy0600 password file without printing it, added its repository access key, verified it could access existing snapshots, removed the exposed old key and confirmed the old password now fails authentication while the new key succeeds. Active replacement remains `/etc/ea-cloud/recovery-keys/offsite.password`.

Backblaze object versioning can preserve deleted key objects. Using the EXISTING restricted bucket credential, permanently removed exactly the two upload/hide versions of the exposed old key object under the configured `production/keys/` prefix. Confirmed zero versions remain for that exact old object; no backup pack, index, snapshot or other key was deleted. Current key ID94ccf3c8 is not a password. Private audit: `/var/lib/ea-cloud/validation/OFFSITE_KEY_ROTATION_20261205.json`.

This is a repository access-password rotation, not master-key re-encryption. As [restic's encryption design](https://restic.readthedocs.io/en/stable/070_encryption.html) explains, removing an old access key cannot revoke a copy an attacker already obtained with its password. No evidence of such repository access was established here. Bucket access credentials remain isolated; the repository was deliberately preserved as requested.

## Durable repair and actual recovery evidence

Installed root-owned immutable release `/opt/ea-cloud/releases/production-offsite-repair-20261205`, `ea-offsite-verify.service`, and the scheduled backup override `ea-offsite.service.d/99-serialized-backup.conf`.

- Verification can run as a root service without an interactive terminal; credential entry still requires one.
- It reports repository_access, remote_backup, integrity_check, bundle_restore and complete phases with sanitized actionable errors.
- Service execution survives the operator's SSH disconnect. Start with `sudo systemctl start --no-block ea-offsite-verify.service`; follow `sudo journalctl -fu ea-offsite-verify.service`.
- Verification and daily backup share a nonblocking host operation lock. Both wait briefly for genuine repository locks; they never automatically force-unlock an unknown/active owner.
- Timeouts interrupt restic gracefully before a last-resort kill. The systemd verification unit also uses SIGINT and a90-second stop grace. No software can guarantee lock removal during power loss or remote-storage failure; actionable failure evidence is retained for safe reconciliation.

Created one current consistent local engine-state bundle because the rotated key and newly configured operational credentials were not in the old recovery bundle. This is a post-configuration-change snapshot, not a database migration or repeated trading acceptance.

Actual service journal on5December:

| Phase | SAST |
|---|---|
| Repository access started |02:59:18|
| Remote backup started |02:59:23|
| Integrity check started |02:59:35|
| Recovery bundle restore started |02:59:45|
| SHA256-verified restore completed |02:59:51|

The existing repository was updated successfully, `restic check` passed, and the newly backed-up consistent bundle restored to `/var/lib/ea-cloud/validation/offsite-recovery-aeeubm_r` matched its local SHA256. This verifies actual remote recovery of that bundle; it is not an unperformed full-host restore or full readback of every historical pack. Reports: `/var/lib/ea-cloud/monitor/offsite-recovery-verification.json`, `offsite-status.json`, `offsite-verification-progress.json`. All success fields are true. `ea-offsite.timer` is enabled again after successful verification. The email timer remains enabled.

Seven focused configuration/error/graceful-timeout/noninteractive-service tests pass. Three additional inventory checks verify that an idle normal platform needs no developer trading grant, one tenant's valid grant cannot cover another active worker, and stale root stop-publisher metadata still alarms. The read-only inventory now checks each active worker's grant independently and no longer treats an old acceptance-file's mere existence as authorization. SDK enforcement and signed grants are unchanged. No financial tests repeated.

## Secure replacement-password escrow: owner action

The replacement must be copied outside the VPS; the old saved password is invalid for the current repository. Do not display it in screenshots, send it in chat or email it in plaintext.

On the owner's Windows PC, in a private PowerShell window:

```powershell
$eaCloudSshTarget = Read-Host "VPS SSH target, such as root@your-server"
scp "${eaCloudSshTarget}:/etc/ea-cloud/recovery-keys/offsite.password" "$env:USERPROFILE\ea-cloud-restic-recovery.txt"
```

This uses the existing SSH account and transfers the file without displaying its contents. Import the downloaded file into the owner's secure password manager, then remove the temporary local copy. Preserve the Backblaze account recovery/2FA and restricted storage credentials separately. Confirm only that escrow is complete; never send the password itself. The root audit records escrow pending until the actual owner confirms it.

## Normal production cutover

The project's existing authorization covers normal authenticated demo AND live execution on the existing VPS. No additional launch approval is required. Demo-only acceptance windows, fixed test symbols/lots and developer prompts are not part of the normal profile. Renewable signed worker leases, client settings, licence ownership, mentor isolation, journals, duplicate prevention and all account-specific stops remain mandatory. Mandatory trade comments remain `[Mentor bot name]| EA Cloud`; the working copier and Scanner execution were not modified.

Render's normal authenticated/licence-routing/Scanner flags and explicit live-account status permission were merged without replacing other environment variables; deployment dep-dc9m57e8bjmc73fjrg80 became live. Root execution remains protected by both coordinator gates and maintenance stops until remaining checks and replacement-password escrow are complete. Fresh DB audit showed no pending commands, desired=false runtimes and no journal holds on the four owned accounts. Client bots must not be silently restarted from historical intents.

After the owner's escrow confirmation, recheck resources, current remote/SMTP proofs and account/queue state; install the prepared normal demo-and-live coordinator profile and retire only the reviewed operator-maintenance stop latches. Keep every account-specific risk/emergency latch. Each genuine owner still controls normal Start/Stop/Scanner execution through the application. No live-money test orders are needed or authorized.

Rollback of this operations repair: remove only the new verification unit and scheduled backup override, daemon-reload, and retain the repository, replacement key, proof files, snapshots and credential escrow. NEVER restore the exposed old key or password to roll back code. No trading journal or customer record rollback is involved.
