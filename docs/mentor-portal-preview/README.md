# Mentor Admin Portal design review

| Page | Desktop | Mobile |
| --- | --- | --- |
| Dashboard | [1440px](dashboard-desktop.png) | [390px](dashboard-mobile.png) |
| EA Manager | [1440px](ea-manager-desktop.png) | [390px](ea-manager-mobile.png) |

The dashboard screenshots use tagged, deterministic records from an isolated PostgreSQL fixture. The deployed dashboard would read the existing authenticated Mentor analytics endpoint. The Running Bots card shows an unavailable value for live status and separately shows the count of stored enabled controls.

The layout follows the supplied reference's compact cards, activity column and chart arrangement. Styling is scoped to the Mentor Portal. The saved robot image remains available in its existing settings and customer-facing flows.
