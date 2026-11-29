# EA Cloud dashboard design review

| Dashboard | Desktop | Mobile |
| --- | --- | --- |
| Mentor Admin Portal | [1440px](mentor-desktop.png) | [390px](mentor-mobile.png) |
| Super Admin Portal | [1440px](superadmin-desktop.png) | [390px](superadmin-mobile.png) |

These screenshots show the actual dashboard components with deterministic records from an isolated PostgreSQL fixture. The dashboard has no built-in sample data. It reads the authenticated analytics API when deployed.

The date range filters registrations, execution history and recent events. Licence, account, and bot configuration counts show the current stored state. Stored MT5 and copying flags do not verify a live broker session or running bot. Unused Mentor licence slots are capacity. Opening volume is the sum of recorded lot sizes on successful opening executions.

The schema does not provide a verified historical series for realised account P/L, equity, balances or live open-position counts. It also lacks verified payment and active subscription totals. Those panels report unavailable data. The platform service indicator reflects the portal analytics API and database response.

The two new analytics endpoints require the API changes in this branch. A frontend-only preview against the production API cannot load the analytics results. This branch is for review before production deployment.
