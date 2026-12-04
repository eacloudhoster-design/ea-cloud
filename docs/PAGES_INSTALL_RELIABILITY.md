# Cloudflare Pages dependency installation

PR188 failed before compilation because registry.npmjs.org downloads timed out during the automatic full-workspace pnpm install. This is separate from MT5 execution. Keep the official project ea-cloud-website, production branch main, existing runtime bindings, Node/pnpm versions, lockfile and dependency integrity checks.

## Automatic installer: immediate protection

The repository .npmrc applies four concurrent network requests, four fetch retries,2x backoff from10 to60 seconds and a120-second request timeout. prefer-offline reuses available cached packages while allowing missing packages to download. verify-store-integrity stays enabled. No alternate registry, insecure TLS, forced install or dependency version change is used. A prolonged registry outage can still fail the build; this is bounded recovery, not a success guarantee.

## Frontend-only installation

Automatic dependency installation happens before a Pages build command. Merely filtering the later build cannot prevent backend downloads. To use the prepared filtered installer, go to Cloudflare **Workers & Pages → ea-cloud-website → Settings**:

1. In **Variables and Secrets**, set the production build variable `SKIP_DEPENDENCY_INSTALL=1`. Set it for preview too only if preview uses this same build command.
2. In **Build → Build configurations**, use build command `node scripts/build-pages-ci.mjs`. Keep root at the repository root and output `artifacts/ea-cloud/dist`.
3. Confirm **Build cache** is enabled on the existing supported build system. Do not clear the cache as a routine timeout fix.
4. Deploy the corrected main commit. Verify its check and `https://eacloudhoster.online/build-info.json`, followed by the actual client assets.

The script installs `@workspace/ea-cloud...`, `@workspace/ea-app...` and `@workspace/api-zod...` with frozen lockfile, build dev dependencies and preferred cache reuse, then invokes the existing combined Pages builder. The explicit schema selection is required because client code imports that workspace directly from source. The selected closure is the two frontends, API client, MT5 UI and shared schema; it excludes API server, database, scanner backend and scripts workspace. Normal pnpm dependency resolution still includes all transitive dependencies required by those frontends. It does not remove backend packages from the repository or rewrite the shared lockfile.

Leave pnpm's default store location so Pages can reuse its supported pnpm caches (`.pnpm-store` and `.local/share/pnpm/store`). The script never prunes or deletes a cache, and does not require an already populated store through offline-only mode. It verifies the lockfile hash before/after installation and refuses to build after an install failure or lockfile change. Existing onlyBuiltDependencies and peer/release-age rules remain unchanged.

The existing automatic-install build command remains compatible if no Dashboard change is made; it gains network tuning but still installs the full workspace. Do not claim frontend-only downloads are active until both Dashboard settings above are applied. This session has no Cloudflare management token and cannot apply those settings itself.

## Verification and rollback

Focused tests: `node --test scripts/tests/pages-install.test.mjs`. Selection: `pnpm --filter '@workspace/ea-cloud...' --filter '@workspace/ea-app...' --filter '@workspace/api-zod...' list --depth -1 --json`. An isolated manifest-only frozen-lockfile check passed without modifying the existing lockfile or production node_modules. A clean registry download and Cloudflare cache hit still require a successful provider build; local selection checks do not prove either.

The lockfile SHA256 before this change was `2a7d1bcbc72b1b790bf72b105ba9de535e3c887cdedb85ac0311622d2ee48243` and remains unchanged. The prior combined application build passed. No engine, application layout, credentials or licence records changed.

Rollback the optional profile by restoring the previous build command `pnpm --filter @workspace/ea-cloud build` and removing SKIP_DEPENDENCY_INSTALL together. Do not remove the skip variable while leaving the filtered command in place, since the explicit guard rejects duplicate automatic installation. Network tuning can remain independently. Neither rollback action authorizes financial execution.

Sources: https://pnpm.io/10.x/settings ; https://developers.cloudflare.com/pages/configuration/build-image/ ; https://developers.cloudflare.com/pages/configuration/build-caching/
