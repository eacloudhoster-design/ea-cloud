# Client owner authentication repair

The existing mentor session remains valid and its protected file is unchanged. The selected client is approved, its original ownership matches follower588 and its existing licence points to master794's owner. The successful browser login was independently matched to that same original client identity using read-only session/account metadata. No password or password hash was read.

Production logs show the three failed helper POSTs to `/api/app/login` returned401 (requests38059,38107,38279), while browser login38143 returned200. Failures occurred at login before session-cookie, approval/licence or helper owner checks. The old helper discarded all error bodies and collapsed multiple401/403 causes into a generic sign-in error, so their original response bodies and exact hidden-input byte differences cannot be recovered. Do not claim to have recovered past passwords or conclusively identified an unlogged character.

Repair:

- Match client-app request contract: official HTTPS `/api/app/login`, normalized lowercase/trimmed email, JSON body, unchanged password bytes, existing Origin and verified TLS. No Cloudflare rule or authentication gate was changed.
- Preselect the existing follower owner's application email from a read-only original-account lookup stored only in the root0600 pending input. Do not change customer records or let a typed mentor/broker identifier replace the client's identity.
- Disable terminal bracketed-paste framing, reject control characters before any request and require two matching hidden client-password entries. Preserve all legitimate password spaces, Unicode and punctuation; never silently trim or rewrite the password.
- Parse only a closed list of known API errors and report endpoint/method, HTTP status and safe phase/code. Distinguish invalid credentials, API origin authentication, Cloudflare edge rejection, rate limits, session-cookie rejection, account approval, setup-only access, licence state and original-owner mismatch. Never reflect arbitrary response bodies or credentials.
- Preserve the successful mentor session. Client retry does not sign the mentor in again, overwrite its file or call mentor logout. If a newly created client session fails ownership checks, revoke only that new client session.

Verification:13 focused Python checks and an integration test using the real Express client login/profile/logout handlers, PGlite fixture and real Python CookieJar passed. The fixture includes Unicode, punctuation and leading/trailing password spaces, secure client/push cookies, wrong-password rejection and cross-owner refusal. No production client credentials were used. A safe empty-body production client request returns400/MISSING_CREDENTIALS with the new exact diagnostic. Actual client authentication remains pending the owner's secure retry.

Run in the owner's trusted interactive SSH/provider terminal:

```
sudo /usr/local/sbin/ea-cloud-owner-auth --role client
```

Only the client application password is requested, twice, hidden. Do not use the MT5 broker password and do not paste secrets into chat. After success:

```
sudo /usr/local/sbin/ea-cloud-owner-auth --role both --verify
```

A rejection now reports a precise safe code; optional private diagnostics are `/root/ea-demo-sessions/owner-auth-last-error.json`. Do not repeatedly retry on rate limits or change passwords/licences to hide a request defect. Authentication does not approve trading, clear stops or issue execution permits.
