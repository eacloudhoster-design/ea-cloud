# EA Host visual review

Local Chromium captures at 1440 and 390 CSS pixels, scaled for review. Authentication checks used isolated responses. No live account or trading activity was involved.

![Homepage](home.png)

![Mentor sign-in](sign-in.png)

![Super Admin sign-in](super-admin.png)

| Mobile homepage | Mentor sign-in | App registration |
| --- | --- | --- |
| ![Home](home-mobile.png) | ![Sign in](sign-in-mobile.png) | ![App](app.png) |

## Orbital highlight

![Detail of the moving highlight](highlight.png)

The original full PNG supplies the metal surfaces. A hand-aligned SVG mask isolates the monogram and ring. The highlight follows a four-second path clipped to the two visible arcs. Reduced motion disables it. Navigation, favicons and installation icons use the static compact variant.

To regenerate the assets from the repository root, run `node scripts/branding/render-monogram.mjs` with Playwright and Chromium, followed by `python scripts/branding/generate-website-icons.py` with Pillow. The browser script accepts PLAYWRIGHT_MODULE and CHROMIUM_PATH.

Saved colour preferences and customer graphics remain intact. Error, loss, live-account warning and destructive states retain their functional colours. The EFT account name remains EA Cloud pending confirmation of the registered bank details.
