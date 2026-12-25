# EA Host domain transition

Target `https://eahost.co.za` on the existing Cloudflare Pages project `ea-cloud-website`. Keep the old domain serving its existing routes. No redirects, registrar transfers, new services or database updates are required for this change.

## Diagnose before publishing

The owner reported an active zone. Pages attachment and edge certificates have separate lifecycles. DNS_PROBE_POSSIBLE alone cannot identify which step failed. In the preparation workspace, public resolver traffic was refused or timed out, HTTPS requests through the proxy returned CONNECT 403, and even the old control domain failed to resolve. These are inconclusive. No authenticated Cloudflare or Render connection was available.

1. In Cloudflare select the **eahost.co.za** zone → Overview. Verify Active and the assigned nameservers. At Domains.co.za → Domains → Manage → Nameservers verify only `diana.ns.cloudflare.com` and `tate.ns.cloudflare.com` if they match this zone. Do not resave an already correct delegation. Check [public NS](https://dns.google/resolve?name=eahost.co.za&type=NS), [A](https://dns.google/resolve?name=eahost.co.za&type=A) and [AAAA](https://dns.google/resolve?name=eahost.co.za&type=AAAA). Status 0 alone can mean an empty response. Inspect Answer.
2. Cloudflare → Workers & Pages → ea-cloud-website → Custom domains. Confirm the exact apex hostname is attached to this project. If absent, use **Set up a custom domain** here first. If pending, open its verification details. Confirm this project and zone share an account. Do not point the hostname at Render.
3. Zone → DNS → Records. Expect **CNAME**, name **@**, target **ea-cloud-website.pages.dev**, proxied, TTL Auto. Let Pages create it or follow its activation instructions. No protocol or path. If there is a conflicting apex A, AAAA or CNAME, save its details and verify its owner before changing anything. Keep MX, TXT, mail and unrelated records. A flattened or proxied apex normally returns addresses without exposing a CNAME. Check the target inside Cloudflare. Do not trust www until separately attached, provisioned and reviewed.
4. Zone → SSL/TLS → Edge Certificates. Verify Universal SSL is enabled, the apex is covered and status is Active. If pending, check Pages validation details, restrictive CAA records, Access policies, redirect rules and Workers intercepting the validation path. Follow the displayed certificate authority requirements. Do not disable TLS validation.
5. From an unrestricted network use Node 22+ and run `node scripts/check-domain-migration.mjs`. It queries Cloudflare, Google, Quad9 and both assigned servers and checks trusted TLS, homepage, app, health and build revisions across all three hosts. It sends no login, payment or trading requests. Run again after release. For delegation troubleshooting also run `dig +trace eahost.co.za NS`, `dig @1.1.1.1 eahost.co.za DS +dnssec` and `dig @8.8.8.8 eahost.co.za A +dnssec`.

| Observation | Next action |
| --- | --- |
| Parent NS differs from zone NS | Verify delegation at Domains.co.za. Check prior TTL before assuming a delay. |
| Both authoritative servers return no addresses | Inspect the zone apex and Pages attachment. Waiting alone cannot create a record. |
| Both authorities have addresses but some caches lack answers | Compare negative TTLs, then retest across networks. Cloudflare IP sets may differ. |
| SERVFAIL on validating resolvers | Compare the parent DS with Cloudflare DNS → Settings → DNSSEC. Investigate mismatches before touching registrar DNSSEC. |
| DNS works but HTTPS fails | Check certificate coverage, Pages status and hostname routing. |
| HTML works but API fails | Compare build-info.json and /api/healthz. Check Pages bindings, API availability and exact Origin. A 500 also occurring on the old domain needs a separate API investigation. |

## Existing services

- Render → **ea-cloud-api** → Environment. Preserve `PUBLIC_WEBSITE_ORIGIN` exactly. Some execution profiles require `https://eacloudhoster.online`. Never repoint the MT5 gateway, private API origin or Cloudflare tunnel. Leave secrets and startup commands unchanged.
- Both HTTPS apex origins are included in the branch for browser sessions, WebSockets and privacy. If preparing the current API before releasing this branch, append `https://eahost.co.za,https://eacloudhoster.online` to each of `AUTH_ALLOWED_ORIGINS` and `PRIVACY_ALLOWED_ORIGINS` after hostname control is confirmed. Retain existing entries. Use commas without paths or trailing slashes. No wildcard. Review other legitimate direct browser API consumers before release because the branch replaces permissive CORS with explicit origins. Privacy-only origins do not grant login access. Saving environment settings may restart Render.
- After TLS and login are verified, set **CUSTOMER_WEBSITE_ORIGIN** to **https://eahost.co.za** on the existing API for mentor and client email links. Omit it to retain the existing public origin or Pages fallback. Both the old and new customer hosts are accepted. The support mailbox stays unchanged.
- Pages → ea-cloud-website → Settings → Variables and Secrets → Production. Retain the existing HTTPS BACKEND_ORIGIN and proxy bindings, including separate management routing. Frontends use same-origin /api and /api/ws. Do not set the backend to a Pages hostname. Confirm the active backend in the dashboard before making changes. The repository probe uses https://ea-cloud-api.onrender.com as a control.
- No absolute OAuth callback, password-reset URL, payment return URL or CSP hostname tied to the old domain was found in the customer frontend. Check any externally configured OAuth, payment return/cancel, SMTP template and Cloudflare security policies separately. Add exact equivalent paths after validation. Keep existing webhook destinations to prevent duplicate transactions. No payment tests are required.
- PWA start URL, ID and scope remain relative. Host-only cookies, local storage, installed apps, service workers and push permissions stay on their original origin. Users sign in again on the new domain, then install or enable push there if desired. Existing accounts and entitlements remain unchanged. No session tokens should be passed in links.
- The original 45 tracked files mentioning the old hostname covered 28 infrastructure files, four VPS files, four tests, four release/docs files and five API files for execution guards, copier and generated trading packages. Those dependencies remain intact. SEO sharing metadata uses the new host. Check external link previews and Search Console after activation.

## Release and rollback

Only publish with explicit approval and after domain ownership, routing and HTTPS checks pass. Verify API support first, then Pages, then customer email links. On both hosts check /, /register, /admin/login, /superadmin/login, /ea-app/, manifest and icons. Use approved test accounts for live login. Check the Pages proxy forwards Origin and Set-Cookie and that no cross-host redirects occur. Verify a known-good session independently on each domain. Never test live trades.

If verification fails, pause announcements. Restore the previous customer link setting and previously approved builds if necessary. Keep both domain bindings, all original trading URLs and original allowlist entries. Do not delete any accounts, sessions or DNS zones.
