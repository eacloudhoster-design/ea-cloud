# EA Host rebranding report

Branch `rebrand/ea-host` starts from `72c8f82` on main. No merge or deployment was performed.

## Release status

The original upload `ea-host-logo.png.png` is now the shared 1254 × 1254 PNG at `artifacts/ea-cloud/public/ea-host-logo.png`. The app links to it. Both production builds match the uploaded file byte for byte. SHA-256 is `c1a62f5a9a25f8dfc73f2226f4c0ff75176f52a2eb847079ed27435097b190bb`.

`scripts/branding/generate-website-icons.py` produced 16, 32, 48, 180, 192 and 512 pixel website icons, ICO and SVG favicons, Apple and Android icons and a padded 512 pixel maskable icon. The original lettering is part of the supplied image. No text was added. Icon URLs are versioned while the app manifest URL and installation identity stay stable. Obsolete public artwork was removed and reference images needed by tests moved to test fixtures.

## What changed

- Website and portals use EA Host in navigation, help, install instructions, dashboard messages, admin pages, signup, login, pending and approved flows, privacy, legal pages and contact links.
- The standalone client uses the new name in the launch experience, login, activation, access restriction, payment copy, account card, scanner, activity and recovery messages, notification and announcement phrases.
- Server changes are message strings only. They cover transactional emails, sender display names, approval and rejection copy, privacy confirmations, push notifications and display defaults. No existing records were updated.
- Replaced the original wide lettering and removed cloud-specific eye lights and outline drawings from login and launch surfaces. The app retains its startup readiness gate and transition timing. Shared logo views use proportional sizing.
- Refreshed Matrix, Regular and S2tone screenshots with local demo data and existing robot imagery. Three screenshots and nine resized WebP variants replace promotional images with the old name embedded. No broker or trading connection was used.
- Updated tab titles, mobile titles, metadata, preview tags, service-worker notification branding, both manifests, app favicon and Apple icon reference. Social previews reference the existing Pages origin.

## Verification

| Check | Outcome |
| --- | --- |
| Final logo verification | All 33 Pages, push formatting, announcement and startup recovery tests passed. Both startup browser suites passed again. All 30 responsive checks loaded the 1254 pixel source. |
| Workspace type check, API build and combined Pages build | Passed. Vite reported source map and chunk size warnings. |
| Pages, notifications, announcement, recovery and web push tests | 36 passed, one failed. The web push integration fixture does not export the database pool required by the bundled server. The other tests in the run passed. |
| Existing public website browser suite | Failed on a pre-existing navigation expectation. It expects /ea-app/ while the existing Get App link goes to /get-app. The route was preserved. |
| Existing installation guidance, first paint and startup recovery browser suites | Passed, including normal and reduced motion and cold and reloaded pages. |
| Local Chromium smoke checks | 30 checks passed across 320, 390 and 1440 pixel widths. Routes were /, /admin/login, /register, /superadmin/login, /app, /app/subscribe, /get-app, /legal/terms, /legal/privacy and /ea-app/. Checked titles, visible text, logo loading and horizontal overflow with simulated unauthenticated API responses. |
| Installation and sharing assets | Decoded 14 image references across the two builds, including manifest assets, favicons, Apple touch icons and local social preview files. Declared dimensions matched. |
| Lint | No package lint command or repository lint configuration found. Git whitespace check passed. |
| Production, live trading and real-account tests | Not performed. No trading, broker integration, entitlement, database, credential, domain, API route or payment processing change was made. |

## Remaining references and external work

- The EFT bank account name remains EA Cloud in the pending-payment view and email, pending independent confirmation of a bank account name change. It is the sole remaining literal in built frontend JavaScript.
- Generated trading packages, copier strings, trade comments, terminal integrations and provisioning or infrastructure files retain their original identifiers and labels. These include some operator-facing messages in downloaded tools. They were excluded under the technical restrictions.
- Repository and package paths, cookie and local storage keys, push tags, browser channels, API spec and generated headers, filenames, download compatibility names, email addresses, technical URLs, support channels and handles remain intact. Historical documents, test fixtures, seed records, old artwork retained for compatibility and verification evidence may contain the old name.
- Existing custom mentor names, profile taglines, uploaded graphics and saved account content may still show the former brand. No stored data was rewritten. Existing recorded voice assets were not regenerated. Updated phrases use the normal runtime path.
- Check external social profiles, third-party account and payment-provider display names, bank details, sender profiles, hosted templates, installed shortcuts, platform dashboards and social preview caches separately. Confirm the public site origin for preview crawlers. No external settings were changed.

## File inventory

The table covers every changed file plus this report. Numbers count occurrences on removed source lines, including tests. The split-line name in the setup page and URL-encoded privacy email subject are also updated.

| File | Change | EA Cloud | EA CLOUD |
| --- | --- | ---: | ---: |
| `artifacts/api-server/src/lib/bot-activation.ts` | M | 2 | 0 |
| `artifacts/api-server/src/lib/ea-builder/routing.ts` | M | 1 | 0 |
| `artifacts/api-server/src/lib/email.ts` | M | 33 | 1 |
| `artifacts/api-server/src/lib/push-notification.ts` | M | 5 | 0 |
| `artifacts/api-server/src/lib/web-push.ts` | M | 5 | 0 |
| `artifacts/api-server/src/middlewares/app-session.ts` | M | 1 | 0 |
| `artifacts/api-server/src/routes/auth.ts` | M | 1 | 0 |
| `artifacts/api-server/src/routes/client-app.ts` | M | 2 | 0 |
| `artifacts/api-server/src/routes/privacy.ts` | M | 2 | 0 |
| `artifacts/ea-app/.replit-artifact/artifact.toml` | M | 1 | 0 |
| `artifacts/ea-app/index.html` | M | 6 | 0 |
| `artifacts/ea-app/public/apple-touch-icon.jpeg` | D | 0 | 0 |
| `artifacts/ea-app/public/apple-touch-icon.png` | A | 0 | 0 |
| `artifacts/ea-app/public/ea-cloud-logo.jpeg` | D | 0 | 0 |
| `artifacts/ea-app/public/ea-host-logo.png` | A | 0 | 0 |
| `artifacts/ea-app/public/favicon.svg` | M | 0 | 0 |
| `artifacts/ea-app/public/icons/android-cloud-192.png` | M | 0 | 0 |
| `artifacts/ea-app/public/icons/android-cloud-512.png` | M | 0 | 0 |
| `artifacts/ea-app/public/icons/android-cloud-maskable-512.png` | M | 0 | 0 |
| `artifacts/ea-app/public/manifest.webmanifest` | M | 2 | 0 |
| `artifacts/ea-app/public/opengraph.jpg` | D | 0 | 0 |
| `artifacts/ea-app/public/push-sw.js` | M | 4 | 0 |
| `artifacts/ea-app/src/App.tsx` | M | 2 | 0 |
| `artifacts/ea-app/src/components/LumoLayout.tsx` | M | 1 | 0 |
| `artifacts/ea-app/src/components/StartupConnectionStatus.tsx` | M | 3 | 0 |
| `artifacts/ea-app/src/components/StartupSplash.css` | M | 0 | 0 |
| `artifacts/ea-app/src/components/StartupSplash.tsx` | M | 1 | 0 |
| `artifacts/ea-app/src/components/TradingActivityMonitor.tsx` | M | 4 | 0 |
| `artifacts/ea-app/src/components/mt5/ConnectedAccountCard.css` | M | 0 | 0 |
| `artifacts/ea-app/src/components/mt5/ConnectedAccountCard.tsx` | M | 1 | 1 |
| `artifacts/ea-app/src/context/AppContext.tsx` | M | 1 | 0 |
| `artifacts/ea-app/src/hooks/use-voice-announcements.ts` | M | 6 | 0 |
| `artifacts/ea-app/src/lib/branding.ts` | M | 0 | 0 |
| `artifacts/ea-app/src/lib/connection-recovery.ts` | M | 1 | 0 |
| `artifacts/ea-app/src/lib/request.ts` | M | 13 | 0 |
| `artifacts/ea-app/src/lib/startup-diagnostics.ts` | M | 1 | 0 |
| `artifacts/ea-app/src/pages/AccessScreen.tsx` | M | 3 | 0 |
| `artifacts/ea-app/src/pages/ActivateScreen.tsx` | M | 3 | 0 |
| `artifacts/ea-app/src/pages/AppAccessDeactivated.tsx` | M | 0 | 1 |
| `artifacts/ea-app/src/pages/GetApp.css` | M | 0 | 0 |
| `artifacts/ea-app/src/pages/HomeTab.tsx` | M | 3 | 0 |
| `artifacts/ea-app/src/pages/LiveShot.tsx` | M | 0 | 1 |
| `artifacts/ea-app/src/pages/MetaTraderTab.tsx` | M | 0 | 1 |
| `artifacts/ea-app/src/pages/PendingScreen.tsx` | M | 2 | 0 |
| `artifacts/ea-app/src/pages/SettingsTab.tsx` | M | 0 | 0 |
| `artifacts/ea-cloud/.replit-artifact/artifact.toml` | M | 1 | 0 |
| `artifacts/ea-cloud/index.html` | M | 6 | 0 |
| `artifacts/ea-cloud/public/apple-touch-icon.png` | M | 0 | 0 |
| `artifacts/ea-cloud/public/ea-cloud-icon-16.png` | M | 0 | 0 |
| `artifacts/ea-cloud/public/ea-cloud-icon-180.png` | M | 0 | 0 |
| `artifacts/ea-cloud/public/ea-cloud-icon-192.png` | M | 0 | 0 |
| `artifacts/ea-cloud/public/ea-cloud-icon-32.png` | M | 0 | 0 |
| `artifacts/ea-cloud/public/ea-cloud-icon-48.png` | M | 0 | 0 |
| `artifacts/ea-cloud/public/ea-cloud-icon-512.png` | M | 0 | 0 |
| `artifacts/ea-cloud/public/ea-cloud-logo.jpeg` | D | 0 | 0 |
| `artifacts/ea-cloud/public/ea-cloud-mobile-cloud.png` | D | 0 | 0 |
| `artifacts/ea-cloud/public/ea-cloud-nav-logo.png` | D | 0 | 0 |
| `artifacts/ea-cloud/public/ea-cloud-wordmark.png` | D | 0 | 0 |
| `artifacts/ea-cloud/public/ea-host-logo.png` | A | 0 | 0 |
| `artifacts/ea-cloud/public/favicon.ico` | M | 0 | 0 |
| `artifacts/ea-cloud/public/favicon.svg` | M | 0 | 0 |
| `artifacts/ea-cloud/public/opengraph.jpg` | D | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/manifest.json` | M | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/matrix-360.webp` | M | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/matrix-540.webp` | M | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/matrix-739.webp` | M | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/matrix.png` | M | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/regular-360.webp` | M | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/regular-540.webp` | M | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/regular-739.webp` | M | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/regular.png` | M | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/s2tone-360.webp` | M | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/s2tone-540.webp` | M | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/s2tone-739.webp` | M | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/s2tone.png` | M | 0 | 0 |
| `artifacts/ea-cloud/public/site.webmanifest` | M | 2 | 0 |
| `artifacts/ea-cloud/src/components/AppInstallation.tsx` | M | 7 | 1 |
| `artifacts/ea-cloud/src/components/CinematicLogo.tsx` | M | 1 | 0 |
| `artifacts/ea-cloud/src/components/HeroAppShowcase.tsx` | M | 2 | 0 |
| `artifacts/ea-cloud/src/components/PortalAnalytics.tsx` | M | 1 | 0 |
| `artifacts/ea-cloud/src/components/PortalLoading.tsx` | M | 1 | 0 |
| `artifacts/ea-cloud/src/components/layout/AdminSidebar.tsx` | M | 1 | 1 |
| `artifacts/ea-cloud/src/components/layout/Footer.tsx` | M | 3 | 1 |
| `artifacts/ea-cloud/src/components/layout/MobileNavigationMenu.tsx` | M | 1 | 0 |
| `artifacts/ea-cloud/src/components/layout/MobilePublicPanel.tsx` | M | 3 | 0 |
| `artifacts/ea-cloud/src/components/layout/Navbar.tsx` | M | 1 | 0 |
| `artifacts/ea-cloud/src/components/layout/SuperAdminSidebar.tsx` | M | 1 | 1 |
| `artifacts/ea-cloud/src/lib/branding.ts` | M | 0 | 0 |
| `artifacts/ea-cloud/src/pages/Landing.css` | M | 0 | 0 |
| `artifacts/ea-cloud/src/pages/Landing.tsx` | M | 13 | 1 |
| `artifacts/ea-cloud/src/pages/Legal.tsx` | M | 13 | 6 |
| `artifacts/ea-cloud/src/pages/MentorAuth.css` | M | 0 | 0 |
| `artifacts/ea-cloud/src/pages/Register.tsx` | M | 2 | 0 |
| `artifacts/ea-cloud/src/pages/admin/DesktopCloudArtwork.tsx` | M | 1 | 0 |
| `artifacts/ea-cloud/src/pages/admin/Login.tsx` | M | 4 | 0 |
| `artifacts/ea-cloud/src/pages/admin/MobileLoginArtwork.tsx` | M | 1 | 0 |
| `artifacts/ea-cloud/src/pages/admin/Profile.tsx` | M | 3 | 0 |
| `artifacts/ea-cloud/src/pages/admin/SetupMethod.tsx` | M | 3 | 1 |
| `artifacts/ea-cloud/src/pages/app/Activate.tsx` | M | 1 | 0 |
| `artifacts/ea-cloud/src/pages/app/Dashboard.tsx` | M | 3 | 2 |
| `artifacts/ea-cloud/src/pages/app/Login.tsx` | M | 1 | 1 |
| `artifacts/ea-cloud/src/pages/app/Pending.tsx` | M | 1 | 0 |
| `artifacts/ea-cloud/src/pages/app/Subscribe.tsx` | M | 2 | 1 |
| `artifacts/ea-cloud/src/pages/superadmin/BrokerServers.tsx` | M | 1 | 0 |
| `artifacts/ea-cloud/src/pages/superadmin/Login.tsx` | M | 2 | 0 |
| `artifacts/ea-cloud/src/privacy/PrivacyProvider.tsx` | M | 1 | 0 |
| `artifacts/ea-cloud/src/privacy/legal-content.ts` | M | 8 | 0 |
| `docs/ea-host-rebrand.md` | A | 0 | 0 |
| `lib/api-zod/src/common-voice-phrases.json` | M | 2 | 0 |
| `scripts/branding/generate-website-icons.py` | M | 2 | 0 |
| `scripts/build-pages.mjs` | M | 1 | 0 |
| `scripts/natural-voice-assets.mjs` | M | 1 | 0 |
| `scripts/tests/auth-neon.browser.mjs` | M | 1 | 0 |
| `scripts/tests/client-pwa-zoom.browser.mjs` | M | 0 | 2 |
| `scripts/tests/fixtures/legacy-brand/apple-touch-icon.jpeg` | A | 0 | 0 |
| `scripts/tests/fixtures/legacy-brand/ea-cloud-logo.jpeg` | A | 0 | 0 |
| `scripts/tests/fixtures/legacy-brand/opengraph.jpg` | A | 0 | 0 |
| `scripts/tests/fullscreen-menu.browser.mjs` | M | 1 | 0 |
| `scripts/tests/get-app-redesign.browser.mjs` | M | 3 | 0 |
| `scripts/tests/helpers/ea-mode-browser.mjs` | M | 0 | 0 |
| `scripts/tests/hero-wordmark.browser.mjs` | M | 0 | 1 |
| `scripts/tests/instagram-address.browser.mjs` | M | 5 | 0 |
| `scripts/tests/ios-public-menu.browser.mjs` | M | 2 | 0 |
| `scripts/tests/matrix-colour.browser.mjs` | M | 1 | 0 |
| `scripts/tests/mentor-auth.browser.mjs` | M | 0 | 0 |
| `scripts/tests/mobile-login.browser.mjs` | M | 1 | 0 |
| `scripts/tests/mobile-public-navigation.browser.mjs` | M | 2 | 0 |
| `scripts/tests/navigation-logo.browser.mjs` | M | 0 | 0 |
| `scripts/tests/neural-announcements.test.mjs` | M | 2 | 0 |
| `scripts/tests/pages.test.mjs` | M | 2 | 0 |
| `scripts/tests/premium-auth.browser.mjs` | M | 2 | 0 |
| `scripts/tests/public-installation.browser.mjs` | M | 3 | 0 |
| `scripts/tests/public-scroll.browser.mjs` | M | 3 | 0 |
| `scripts/tests/public-website.browser.mjs` | M | 4 | 0 |
| `scripts/tests/push-format.test.mjs` | M | 2 | 0 |
| `scripts/tests/regular-header.browser.mjs` | M | 2 | 0 |
| `scripts/tests/robot-panel.browser.mjs` | M | 1 | 0 |
| `scripts/tests/robot-window.browser.mjs` | M | 1 | 0 |
| `scripts/tests/s2tone-header.browser.mjs` | M | 3 | 0 |
| `scripts/tests/startup-first-paint.browser.mjs` | M | 0 | 0 |
| `scripts/tests/startup-recovery-presentation.browser.mjs` | M | 0 | 0 |
| `scripts/tests/startup-recovery.browser.mjs` | M | 1 | 0 |
| `scripts/tests/status-bar-background.browser.mjs` | M | 1 | 0 |
| `scripts/tests/typography-refresh.browser.mjs` | M | 3 | 0 |
| `scripts/tests/web-push.browser.mjs` | M | 4 | 0 |
| `scripts/tests/web-push.test.mjs` | M | 1 | 0 |
| `scripts/verify-pages-build.mjs` | M | 2 | 0 |
