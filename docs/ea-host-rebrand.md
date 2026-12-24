# EA Host rebranding report

Branch `rebrand/ea-host` starts from `72c8f82` on main. No merge or deployment was performed.

## Release status

**Incomplete artwork.** The silver EA Host image was visible in the conversation but the checkout and attachment tools supplied no accessible source bytes. No approximation was generated. The shared asset is still the previously shipped red cloud without lettering. The current site and app icons therefore do not represent the supplied design. The homepage now uses an EA HOST text heading in its existing heading box.

The shared image is `artifacts/ea-cloud/public/ea-cloud-nav-logo.png`. The app links to this file and the website Apple icon. Both Vite builds resolve their own base URL. The packaging script `scripts/branding/generate-website-icons.py` is prepared for a lossless PNG of the approved image at that location. It produces 16, 32, 48, 180, 192 and 512 pixel website icons, ICO and SVG favicons, app icons and a padded 512 pixel Android maskable icon. It adds no text. Regeneration, cache refresh and visual checks with the actual source remain pending. Keep the existing installation ID, scope and start URL.

## What changed

- Website and portals use EA Host in navigation, help, install instructions, dashboard messages, admin pages, signup, login, pending and approved flows, privacy, legal pages and contact links.
- The standalone client uses the new name in the launch experience, login, activation, access restriction, payment copy, account card, scanner, activity and recovery messages, notification and announcement phrases.
- Server changes are message strings only. They cover transactional emails, sender display names, approval and rejection copy, privacy confirmations, push notifications and display defaults. No existing records were updated.
- Replaced the original wide lettering and removed cloud-specific eye lights and outline drawings from login and launch surfaces. The app retains its startup readiness gate and transition timing. Shared logo views use proportional sizing.
- Refreshed Matrix, Regular and S2tone screenshots with local demo data and existing robot imagery. Three screenshots and nine resized WebP variants replace promotional images with the old name embedded. No broker or trading connection was used.
- Updated tab titles, mobile titles, metadata, preview tags, service-worker notification branding, both manifests, app favicon and Apple icon reference. Social previews reference the existing Pages origin. No new official logo asset has been created.

## Verification

| Check | Outcome |
| --- | --- |
| Workspace type check, API build and combined Pages build | Passed. Vite reported source map and chunk size warnings. |
| Pages, notifications, announcement, recovery and web push tests | 36 passed, one failed. The web push integration fixture does not export the database pool required by the bundled server. The other tests in the run passed. |
| Existing public website browser suite | Failed on a pre-existing navigation expectation. It expects /ea-app/ while the existing Get App link goes to /get-app. The route was preserved. |
| Existing installation guidance, first paint and startup recovery browser suites | Passed, including normal and reduced motion and cold and reloaded pages. |
| Local Chromium smoke checks | 30 checks passed across 320, 390 and 1440 pixel widths. Routes were /, /admin/login, /register, /superadmin/login, /app, /app/subscribe, /get-app, /legal/terms, /legal/privacy and /ea-app/. Checked titles, visible text, logo loading and horizontal overflow with simulated unauthenticated API responses. |
| Installation and sharing assets | Decoded 14 image references across the two builds, including manifest assets, favicons, Apple touch icons and local social preview files. Declared dimensions matched. This verifies packaging only. |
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

| File | EA Cloud | EA CLOUD |
| --- | ---: | ---: |
| `artifacts/api-server/src/lib/bot-activation.ts` | 2 | 0 |
| `artifacts/api-server/src/lib/ea-builder/routing.ts` | 1 | 0 |
| `artifacts/api-server/src/lib/email.ts` | 33 | 1 |
| `artifacts/api-server/src/lib/push-notification.ts` | 5 | 0 |
| `artifacts/api-server/src/lib/web-push.ts` | 5 | 0 |
| `artifacts/api-server/src/middlewares/app-session.ts` | 1 | 0 |
| `artifacts/api-server/src/routes/auth.ts` | 1 | 0 |
| `artifacts/api-server/src/routes/client-app.ts` | 2 | 0 |
| `artifacts/api-server/src/routes/privacy.ts` | 2 | 0 |
| `artifacts/ea-app/.replit-artifact/artifact.toml` | 1 | 0 |
| `artifacts/ea-app/index.html` | 6 | 0 |
| `artifacts/ea-app/public/apple-touch-icon.png` | 0 | 0 |
| `artifacts/ea-app/public/ea-cloud-nav-logo.png` | 0 | 0 |
| `artifacts/ea-app/public/favicon.svg` | 0 | 0 |
| `artifacts/ea-app/public/manifest.webmanifest` | 2 | 0 |
| `artifacts/ea-app/public/push-sw.js` | 4 | 0 |
| `artifacts/ea-app/src/App.tsx` | 2 | 0 |
| `artifacts/ea-app/src/components/LumoLayout.tsx` | 1 | 0 |
| `artifacts/ea-app/src/components/StartupConnectionStatus.tsx` | 3 | 0 |
| `artifacts/ea-app/src/components/StartupSplash.css` | 0 | 0 |
| `artifacts/ea-app/src/components/StartupSplash.tsx` | 1 | 0 |
| `artifacts/ea-app/src/components/TradingActivityMonitor.tsx` | 4 | 0 |
| `artifacts/ea-app/src/components/mt5/ConnectedAccountCard.css` | 0 | 0 |
| `artifacts/ea-app/src/components/mt5/ConnectedAccountCard.tsx` | 1 | 1 |
| `artifacts/ea-app/src/context/AppContext.tsx` | 1 | 0 |
| `artifacts/ea-app/src/hooks/use-voice-announcements.ts` | 6 | 0 |
| `artifacts/ea-app/src/lib/branding.ts` | 0 | 0 |
| `artifacts/ea-app/src/lib/connection-recovery.ts` | 1 | 0 |
| `artifacts/ea-app/src/lib/request.ts` | 13 | 0 |
| `artifacts/ea-app/src/lib/startup-diagnostics.ts` | 1 | 0 |
| `artifacts/ea-app/src/pages/AccessScreen.tsx` | 3 | 0 |
| `artifacts/ea-app/src/pages/ActivateScreen.tsx` | 3 | 0 |
| `artifacts/ea-app/src/pages/AppAccessDeactivated.tsx` | 0 | 1 |
| `artifacts/ea-app/src/pages/GetApp.css` | 0 | 0 |
| `artifacts/ea-app/src/pages/HomeTab.tsx` | 3 | 0 |
| `artifacts/ea-app/src/pages/LiveShot.tsx` | 0 | 1 |
| `artifacts/ea-app/src/pages/MetaTraderTab.tsx` | 0 | 1 |
| `artifacts/ea-app/src/pages/PendingScreen.tsx` | 2 | 0 |
| `artifacts/ea-app/src/pages/SettingsTab.tsx` | 0 | 0 |
| `artifacts/ea-cloud/.replit-artifact/artifact.toml` | 1 | 0 |
| `artifacts/ea-cloud/index.html` | 6 | 0 |
| `artifacts/ea-cloud/public/showcase/manifest.json` | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/matrix-360.webp` | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/matrix-540.webp` | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/matrix-739.webp` | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/matrix.png` | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/regular-360.webp` | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/regular-540.webp` | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/regular-739.webp` | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/regular.png` | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/s2tone-360.webp` | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/s2tone-540.webp` | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/s2tone-739.webp` | 0 | 0 |
| `artifacts/ea-cloud/public/showcase/s2tone.png` | 0 | 0 |
| `artifacts/ea-cloud/public/site.webmanifest` | 2 | 0 |
| `artifacts/ea-cloud/src/components/AppInstallation.tsx` | 7 | 1 |
| `artifacts/ea-cloud/src/components/CinematicLogo.tsx` | 1 | 0 |
| `artifacts/ea-cloud/src/components/HeroAppShowcase.tsx` | 2 | 0 |
| `artifacts/ea-cloud/src/components/PortalAnalytics.tsx` | 1 | 0 |
| `artifacts/ea-cloud/src/components/PortalLoading.tsx` | 1 | 0 |
| `artifacts/ea-cloud/src/components/layout/AdminSidebar.tsx` | 1 | 1 |
| `artifacts/ea-cloud/src/components/layout/Footer.tsx` | 3 | 1 |
| `artifacts/ea-cloud/src/components/layout/MobileNavigationMenu.tsx` | 1 | 0 |
| `artifacts/ea-cloud/src/components/layout/MobilePublicPanel.tsx` | 3 | 0 |
| `artifacts/ea-cloud/src/components/layout/Navbar.tsx` | 1 | 0 |
| `artifacts/ea-cloud/src/components/layout/SuperAdminSidebar.tsx` | 1 | 1 |
| `artifacts/ea-cloud/src/lib/branding.ts` | 0 | 0 |
| `artifacts/ea-cloud/src/pages/Landing.css` | 0 | 0 |
| `artifacts/ea-cloud/src/pages/Landing.tsx` | 13 | 1 |
| `artifacts/ea-cloud/src/pages/Legal.tsx` | 13 | 6 |
| `artifacts/ea-cloud/src/pages/MentorAuth.css` | 0 | 0 |
| `artifacts/ea-cloud/src/pages/Register.tsx` | 2 | 0 |
| `artifacts/ea-cloud/src/pages/admin/DesktopCloudArtwork.tsx` | 1 | 0 |
| `artifacts/ea-cloud/src/pages/admin/Login.tsx` | 4 | 0 |
| `artifacts/ea-cloud/src/pages/admin/MobileLoginArtwork.tsx` | 1 | 0 |
| `artifacts/ea-cloud/src/pages/admin/Profile.tsx` | 3 | 0 |
| `artifacts/ea-cloud/src/pages/admin/SetupMethod.tsx` | 3 | 1 |
| `artifacts/ea-cloud/src/pages/app/Activate.tsx` | 1 | 0 |
| `artifacts/ea-cloud/src/pages/app/Dashboard.tsx` | 3 | 2 |
| `artifacts/ea-cloud/src/pages/app/Login.tsx` | 1 | 1 |
| `artifacts/ea-cloud/src/pages/app/Pending.tsx` | 1 | 0 |
| `artifacts/ea-cloud/src/pages/app/Subscribe.tsx` | 2 | 1 |
| `artifacts/ea-cloud/src/pages/superadmin/BrokerServers.tsx` | 1 | 0 |
| `artifacts/ea-cloud/src/pages/superadmin/Login.tsx` | 2 | 0 |
| `artifacts/ea-cloud/src/privacy/PrivacyProvider.tsx` | 1 | 0 |
| `artifacts/ea-cloud/src/privacy/legal-content.ts` | 8 | 0 |
| `lib/api-zod/src/common-voice-phrases.json` | 2 | 0 |
| `scripts/branding/generate-website-icons.py` | 2 | 0 |
| `scripts/build-pages.mjs` | 1 | 0 |
| `scripts/natural-voice-assets.mjs` | 1 | 0 |
| `scripts/tests/auth-neon.browser.mjs` | 1 | 0 |
| `scripts/tests/client-pwa-zoom.browser.mjs` | 0 | 2 |
| `scripts/tests/fullscreen-menu.browser.mjs` | 1 | 0 |
| `scripts/tests/get-app-redesign.browser.mjs` | 3 | 0 |
| `scripts/tests/hero-wordmark.browser.mjs` | 0 | 1 |
| `scripts/tests/instagram-address.browser.mjs` | 5 | 0 |
| `scripts/tests/ios-public-menu.browser.mjs` | 2 | 0 |
| `scripts/tests/matrix-colour.browser.mjs` | 1 | 0 |
| `scripts/tests/mentor-auth.browser.mjs` | 0 | 0 |
| `scripts/tests/mobile-login.browser.mjs` | 1 | 0 |
| `scripts/tests/mobile-public-navigation.browser.mjs` | 2 | 0 |
| `scripts/tests/navigation-logo.browser.mjs` | 0 | 0 |
| `scripts/tests/neural-announcements.test.mjs` | 2 | 0 |
| `scripts/tests/pages.test.mjs` | 2 | 0 |
| `scripts/tests/premium-auth.browser.mjs` | 2 | 0 |
| `scripts/tests/public-installation.browser.mjs` | 3 | 0 |
| `scripts/tests/public-scroll.browser.mjs` | 3 | 0 |
| `scripts/tests/public-website.browser.mjs` | 4 | 0 |
| `scripts/tests/push-format.test.mjs` | 2 | 0 |
| `scripts/tests/regular-header.browser.mjs` | 2 | 0 |
| `scripts/tests/robot-panel.browser.mjs` | 1 | 0 |
| `scripts/tests/robot-window.browser.mjs` | 1 | 0 |
| `scripts/tests/s2tone-header.browser.mjs` | 3 | 0 |
| `scripts/tests/startup-first-paint.browser.mjs` | 0 | 0 |
| `scripts/tests/startup-recovery-presentation.browser.mjs` | 0 | 0 |
| `scripts/tests/startup-recovery.browser.mjs` | 1 | 0 |
| `scripts/tests/status-bar-background.browser.mjs` | 1 | 0 |
| `scripts/tests/typography-refresh.browser.mjs` | 3 | 0 |
| `scripts/tests/web-push.browser.mjs` | 4 | 0 |
| `scripts/tests/web-push.test.mjs` | 1 | 0 |
| `scripts/verify-pages-build.mjs` | 2 | 0 |
| `docs/ea-host-rebrand.md` | 0 | 0 |
