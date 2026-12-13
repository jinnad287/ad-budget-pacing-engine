# AdPulse

[![Build and tests](https://github.com/jinnad287/ad-budget-pacing-engine/actions/workflows/adpulse.yml/badge.svg?branch=main)](https://github.com/jinnad287/ad-budget-pacing-engine/actions/workflows/adpulse.yml)

AdPulse helps advertising teams spot budget overruns, investigate changes in campaign performance and review proposed budget adjustments. It uses Angular and TypeScript for the dashboard, Python and FastAPI for reporting and automation, and PostgreSQL for time-series analysis.

[Quick start](#quick-start) · [Demo walkthrough](#walkthrough) · [Architecture](#architecture) · [Tests](#verification) · [SQL benchmark](#database-benchmark)

![Northstar Retail dashboard showing 120% pacing, a $37,500 forecast and three anomaly alerts](docs/dashboard.png)

## Quick start

With Docker Compose v2 and OpenSSL installed, run these commands in a fresh checkout.

```sh
cp .env.example .env
export JWT_SECRET="$(openssl rand -hex 32)"
docker compose up --build
```

Open [AdPulse](http://127.0.0.1:4200/login), choose **Editor**, and select **Northstar Retail**. The demo uses synthetic data through April 15, 2026. All budget adjustments affect the local ledger. The [native setup](#native-launch) runs the same demo with Python, Node and PostgreSQL.

## Architecture

```mermaid
flowchart LR
    Analyst[Agency team] --> Angular[Angular dashboard]
    Angular --> API[FastAPI]
    API --> DB[(PostgreSQL)]
    API --> Worker[Ingestion and report jobs]
    Worker --> Mock[Mock Ads API]
    Worker --> DB
    API -. Optional OAuth .-> Google[Google Ads and Sheets]
```

The demo includes 8 advertiser accounts, 40 campaigns and 3,600 daily metric records across three organizations. The backend scopes account access by organization and checks Viewer, Editor and Admin permissions before rule and approval actions.

[Run locally](#run-locally) · [Demo users](#demo-users) · [Database benchmark](#database-benchmark)

## Explore the workspace

Sign in as Admin to see all eight sections. The left navigation switches sections and the top row switches pages. The organization portfolio and account dashboard use a fixed April 15 snapshot. Campaign Explorer, Intelligence, Simulation, Report Generator and Sheets accept custom ranges from January 16 to April 15. Comparisons use the immediately preceding period of equal length if it is fully available.

| Section | What to try |
|---|---|
| Overview | Review the account ranking, then open Northstar Retail for the spend curve and forecast. Currencies are displayed separately. |
| Campaigns | Select April 9–15 in Campaign Explorer and compare $9,100 with $8,100 the prior week. Open a campaign for daily results. |
| Intelligence | Investigate a CPA spike using CPC and conversion rate, read suggested actions, then adjust the reallocation limit. |
| Simulation | Change spend, CPC and conversion rate independently. Compare rolling seven-day predictions with actual spend and a last-day baseline. |
| Automation | Choose Create rule, CPA above 60, and a 10% reduction for Spring Prospecting. Review in Approval Queue. Only admins can apply local changes. |
| Reports | Generate a text review, download it or open saved reports. Admins can schedule recurring snapshots. |
| Integrations | Configure Google access separately. Monitor and schedule the synthetic ingestion worker here. |
| Administration | Admins can change other team members’ roles and edit account assumptions. Read notifications and inspect the budget audit log. |

### Interpretation and limitations

- The [analytics service](backend/app/services/intelligence.py) computes conversion rate from conversions divided by clicks. Estimated revenue is conversions times the account’s configurable average order value. Estimated ROAS divides that result by spend. These values are modeled.
- Anomalies use the final day of the selected range against the previous seven days. Driver analysis compares that day with ratios of pooled prior-week totals. It explains arithmetic changes and suggests checks. It cannot establish causation.
- The optimizer sorts campaigns by conversions per unit of spend, then transfers daily budget from the lowest to the highest efficiency subject to symmetric bounds of 1–30%. It preserves the total in cents, skips campaigns below 30 clicks, and assumes constant marginal returns with full budget utilization. It never applies the allocation.
- Forecast backtesting rolls forward one day per trial. Each forecast uses only the seven days before the held-out week. The reported mean absolute error is in account currency and uses overlapping windows.
- Conditions are evaluated at preview and again at approval on the fixed reporting day. CTR thresholds are percentage points. A failed condition leaves a draft. Schedules cover syncs and reports only. Settings changes and syncs invalidate pending previews. The approval queue shows the latest valid preview per draft and refreshes every 15 seconds. Execution History and Audit Logs each show their latest 50 events.
- The [scheduler](backend/app/worker/scheduler.py) polls PostgreSQL every 20 seconds while the backend runs. Jobs are committed per account. Recurring reports use the fixed demo month to date and are stored as text. No messages are sent. Run history shows the most recent 100 account jobs. The one-minute frequency is intended for a brief demonstration. Set SCHEDULER=0 to disable polling.

## Run locally

Choose one launch method. Both use the same ports and separate databases.

### Native launch

Use macOS or Linux with Bash, Python 3.11+ recommended, Node 22.12+ with npm, and PostgreSQL 16+ with initdb and pg_ctl in PATH. From this directory, as a regular user, run

```sh
./start.sh
```

The launcher installs missing dependencies, starts a private PostgreSQL cluster under .pgdata, applies Alembic migrations, seeds the demo and starts both FastAPI processes and Angular. The database accepts local socket connections only. Local settings are in local-env.sh. The launcher generates a new JWT secret per run unless JWT_SECRET is already set. Sign in again after restarting.

Stop the web processes with Ctrl+C. Stop the database separately with `pg_ctl -D .pgdata stop`.

### Docker Compose

With Docker and Compose v2, create a private .env on first setup. The template has a local-only database password. If you change it, also update DATABASE_URL. Generate a signing key before starting.

```sh
cp .env.example .env
export JWT_SECRET="$(openssl rand -hex 32)"
docker compose up --build
```

Keep the signing key in your shell for subsequent Compose commands, or set JWT_SECRET in the untracked .env. Run `docker compose down` to stop. The named pgdata volume preserves the database.

| Service | Address | Responsibility |
|---|---|---|
| Angular | [Sign in](http://127.0.0.1:4200/login) | Routes, role badge, account switcher, chart, alerts and rules |
| Backend | [API docs](http://127.0.0.1:8000/docs) | FastAPI, SQLAlchemy sessions, JWT checks and on-demand ingestion |
| Mock reporting | [Mock docs](http://127.0.0.1:8001/docs) | Deterministic daily metrics, page cursors, batch response and HTTP 429 simulation |
| PostgreSQL | Internal only | Organizations, users, advertisers, campaigns, metrics, rules and audit entries |

## Demo users

Local launchers enable `DEMO_MODE=1`. Select a role or enter credentials. Managed deployments disable all demo users, including accounts left over from a previous installation.

| Role | Email | Demo password | Access |
|---|---|---|---|
| Viewer | analyst@agency-demo.io | ViewerPass123! | Reports, alerts, rules and history |
| Editor | manager@agency-demo.io | EditorPass123! | Viewer access plus draft rules, previews, edits and retirement |
| Admin | admin@agency-demo.io | AdminPass123! | Editor access plus sync and one-time simulated approval |

There are 3 organizations, 9 users, 8 accounts, 40 campaigns and 3,600 daily rows. Agency Demo sees four accounts. Replace the email domain with west.demo or east.demo to see the other two organizations, each with two accounts and the same role passwords.

## Walkthrough

1. Choose Editor and open Northstar Retail. Its $30,000 April plan implies $15,000 through April 15. Actual spend is $18,000, or 120% of plan to date.
2. Open the Spring Prospecting CPA alert. A $350 day with five conversions raised CPA to $70 against a $40 baseline. Review promotion timing and conversion delays before recommending changes.
3. Choose Simulate budget and run a 10% reduction. The draft and audit entry record $400 → $360. Spend forecasts remain unchanged. A $40 budget reduction cannot guarantee $40 in savings.
4. Sign in as Admin. In **Automation → Approval Queue**, review the preview and optionally apply it to the demo ledger. This changes the local campaign budget once. No Google Ads credentials or real spending are involved.
5. Under **Integrations → Sync Monitoring**, choose **Sync now** to refresh the 90-day fixture. An existing draft needs a new preview after a sync. Sign in as Viewer to inspect the history without write permissions.

## Engineering walkthrough

- [Schema](db/schema.sql) and [seed](db/seed.py) define tenant membership, foreign keys, account and campaign indexes, the unique campaign/date key and a trigger blocking updates and deletes on audit entries. Re-running seed fills missing rows and preserves existing budgets and history.
- [Database and access checks](backend/app/database.py) verify bearer tokens and scope account lookups by organization. [Routers](backend/app/routers) live under /api. Use POST /api/login and GET /api/accounts, then /api/accounts/{account_id} for reports, campaigns, pacing, burn-rate, anomalies, rules, audit-logs and sync.
- [Pacing](backend/app/services/pacing.py) divides actual spend by monthly plan × elapsed days / days in month. Below 85% is under pace, 85% to below 90% is watch low, 90–110% is on pace, above 110% through 115% is watch high, and above 115% is over pace. Forecast equals cumulative spend plus the last seven daily totals’ mean × days remaining. The example gives $18,000 + $1,300 × 15 = $37,500. The remaining allowance is $12,000 / 15 = $800/day.
- [Window SQL](backend/app/services/report.sql) computes CPA = cost / conversions, CPC = cost / clicks and CTR = 100 × clicks / impressions. Each score is (today − prior mean) / prior sample standard deviation. [Alert filtering](backend/app/services/anomalies.py) requires seven valid prior calendar days, absolute score above 2.5 and spend of at least $50 or ₹2,500. Undefined ratios and constant baselines are skipped.
- [Rule engine](backend/app/services/rule_engine.py) limits reductions to 1–10%. POST /rules creates a draft, PUT edits, DELETE retires and POST /rules/{id}/dry-run records a preview. PATCH /rules/{id}/status requires an admin, LIVE status and a matching preview_id. Approval locks the account, rule and campaign. Changed versions, refreshed data, a changed budget, a second application or a preview older than 15 minutes cause rejection. LIVE refers only to local simulated execution. Budget values in audit entries are integer micros.
- [Mock API](mock-ads-api/main.py) exposes a paginated Search endpoint with 100-row demo pages and a separate SearchStream-style response containing all batches. It uses a simplified synthetic contract. [Worker](backend/app/worker) fetches up to three accounts concurrently, retries throttling and transient errors with jitter, validates the full set of campaign/date keys and commits upserts per account. POST /api/sync refreshes the signed-in organization. POST /api/accounts/1/sync?throttle=1 simulates one 429 per page before recovery. Scheduled runs use the same ingestion path.
- [Angular routes](frontend/src/app/app.routes.ts) map login, dashboard, campaigns, anomalies and rules. The [core services](frontend/src/app/core) restore the browser session, mark same-origin API requests and manage shared account state. Angular’s development proxy and the container’s Nginx proxy forward /api to FastAPI.

## Authentication and request limits

The [session service](backend/app/access.py) issues signed tokens with a 30-minute lifetime and checks each session against PostgreSQL. Sign-out revokes the current session. A role change revokes all sessions for that user. The API reads the current organization and role on each protected request.

- Angular uses `POST /api/session`, `GET /api/session` and `DELETE /api/session`. The API sets an HttpOnly, SameSite Strict cookie scoped to `/api`. Managed mode requires HTTPS. Browser sign-in and cookie-authenticated writes require `X-AdPulse-Request: 1`.
- API clients can exchange credentials at `POST /api/login` for a bearer token. Use `DELETE /api/session` with that token to sign out.
- PostgreSQL enforces one-minute windows across instances. Sign-in allows 60 requests per source address and 30 per normalized email. Each user gets 240 authenticated requests, including up to 15 combined sync and Google operations. A 429 response includes `Retry-After` in seconds. Behind a proxy, clients may share a source address. Configure forwarding only from trusted infrastructure.
- Set `DEMO_MODE=0` to seed a dedicated administrator with `ADMIN_EMAIL` and a 16–256 character `ADMIN_PASSWORD`. These values bootstrap the first account. Updating the secret alone does not reset an existing password. Use a separate database for managed deployments. Synthetic accounts and campaigns remain available for demonstrations.

## Database upgrades

Back up existing databases before upgrading. Startup runs `python db/seed.py`, which upgrades to the latest revision before seeding. PostgreSQL advisory locks serialize concurrent migrations. With the virtual environment active and `DATABASE_URL` set, inspect or apply migrations directly.

```sh
alembic -c db/alembic.ini current
alembic -c db/alembic.ini upgrade head
```

The [baseline](db/migrations/versions) adopts the original schema and preserves existing rows. Keep `db/schema.sql` frozen and create a new revision for every change. Downgrading to `0001_baseline` removes session and quota data. Test downgrades only on a disposable database. Restore a backup to return to a pre-Alembic installation.

## Verification

From the project root after native setup, run the unit tests and frontend build.

```sh
source .venv/bin/activate
python -m unittest discover -s backend/tests -v
npm --prefix frontend run build
```

For integration tests, keep the local mock API and PostgreSQL running. Use a dedicated database ending in _test because the tests apply simulated changes. Run createdb only once.

```sh
export PGDATABASE=adpulse_test
source ./local-env.sh
createdb adpulse_test
python db/seed.py
RUN_DB_TESTS=1 python -m unittest discover -s backend/tests -v
```

### Playwright

Use the isolated database above. The editor test saves a simulated preview. Start the built app with the same environment, then run the browser suite from another terminal.

```sh
SCHEDULER=0 python -m uvicorn backend.cloud:app --port 8080
```

```sh
cd frontend
npx playwright install chromium
npm run test:e2e
```

Set `E2E_BASE_URL` to override the default loopback URL or `PLAYWRIGHT_CHANNEL=chrome` to use an installed Chrome. The [browser tests](frontend/e2e/workspace.spec.ts) cover session restoration and logout, viewer comparisons, editor previews and approval restrictions, and mobile budget optimization.

## Google integrations

Both connectors are optional. The [server adapter](backend/app/services/google.py) exchanges an operator-provided OAuth refresh token for a short-lived access token. Only an admin with the separate operator key and matching account ID can issue requests. There is no browser OAuth enrollment flow. Never put provider secrets in Angular, source control or a screenshot.

1. Use a Google Cloud project with the relevant APIs enabled. Configure OAuth consent and a client. Obtain an offline refresh token for the approved user and required scopes. See [Google OAuth web server flow](https://developers.google.com/identity/protocols/oauth2/web-server).
2. For native use export environment variables before running start.sh. For Compose set the corresponding keys in the untracked .env. Set GOOGLE_ACCOUNT_ID to the local account number, GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REFRESH_TOKEN and a separate long random GOOGLE_OPERATOR_KEY. Keep the server on loopback or behind authenticated TLS.
3. For Ads, authorize https://www.googleapis.com/auth/adwords and set GOOGLE_ADS_DEVELOPER_TOKEN and GOOGLE_ADS_CUSTOMER_ID. For manager access set GOOGLE_MANAGER_ID. GOOGLE_ADS_VERSION defaults to v26. Google Ads → Fetch campaigns runs a read-only GAQL report for up to 100 campaigns in the last 30 days. Results remain separate from demo metrics and rules. See [Ads REST authentication](https://developers.google.com/google-ads/api/rest/auth) and [Search](https://developers.google.com/google-ads/api/rest/common/search).
4. For Sheets, authorize https://www.googleapis.com/auth/spreadsheets and set GOOGLE_SHEET_ID for a dedicated writable spreadsheet. Select a reporting range and append once. Columns A–H are account, start, end, currency, campaign, spend, conversions and estimated revenue. Appending again creates additional rows. See [Sheets append](https://developers.google.com/workspace/sheets/api/reference/rest/v4/spreadsheets.values/append).
5. Enter the operator key only in the corresponding integration panel. A fresh request is made on each click. No scheduled Google exports or advertiser mutations occur.

### Verify Google access

In **Integrations**, select Google Ads or Google Sheets and choose **Verify read access**. Operators with the server environment can also run `python -m backend.verify_google` to check both. The command exits unsuccessfully if either configuration is incomplete or the returned identity differs from the requested one. It retrieves only the Ads customer ID and [spreadsheet metadata](https://developers.google.com/workspace/sheets/api/reference/rest/v4/spreadsheets/get). To verify write permission, explicitly append one report to a dedicated test sheet and inspect the new rows. CI uses simulated Google responses and requires no provider credentials.

## Database benchmark

After native setup, activate the virtual environment, source local-env.sh and run `python -m backend.benchmark`. The benchmark uses temporary PostgreSQL tables with 1,200 campaigns × 90 days, the real anomaly SQL, five campaigns per query, five warm-up calls and 50 measured calls. It measures query plus fetch time, excluding HTTP. The tables disappear at transaction end.

| Local PostgreSQL 18.6 | Median | p95 |
|---|---:|---:|
| No fixture indexes | 2.734 ms | 2.771 ms |
| Campaign/date and account/id indexes | 0.395 ms | 0.407 ms |

Single-machine demonstration only. Timing depends on hardware, dataset and concurrent load.

## CI and private Cloud Run deployment

[GitHub Actions](.github/workflows/adpulse.yml) runs a migration round trip on PostgreSQL, backend tests, a SQL benchmark, Angular compilation, Compose validation, a container build and Playwright against the running image. Pushes and pull requests run checks only.

1. Create a Google Cloud project with billing, a regional Docker repository in Artifact Registry and a dedicated Cloud SQL PostgreSQL database. Enable the Cloud Run, Artifact Registry, Cloud SQL Admin, Secret Manager and identity APIs. The runtime service account needs Cloud SQL Client access and permission to read only the required secrets.
2. Store four Secret Manager values. Use `adpulse-db` for the SQLAlchemy URL, `adpulse-jwt` for a random signing key of at least 32 bytes, and `adpulse-admin-email` and `adpulse-admin-password` for initial sign-in. A socket URL looks like `postgresql+psycopg://USER:URL_ENCODED_PASSWORD@/DATABASE?host=/cloudsql/PROJECT:REGION:INSTANCE`.
3. Configure [Workload Identity Federation](https://github.com/google-github-actions/auth) restricted to this repository and trusted main branch. The deployer needs access to publish images, deploy private Cloud Run revisions and act as the runtime service account. Protect the GitHub environment `cloud-run` with branch restrictions and reviewer approval.
4. Add environment variables `GCP_PROJECT`, `GCP_REGION`, `CLOUD_SQL_INSTANCE` (full connection name), `ARTIFACT_REPOSITORY` (short repository name), `RUNTIME_ACCOUNT` and `DEPLOYER` (service account emails), and `WIF_PROVIDER` (provider resource name).
5. To enable both Google connectors, set `GOOGLE_INTEGRATIONS=enabled` and provision the uppercase Secret Manager names listed in [ops/deploy.sh](ops/deploy.sh). Set `USE_MANAGER=enabled` only when using a manager account and its extra secret.
6. Run **Actions → AdPulse → Run workflow** on main. After tests pass, the deploy job checks configuration, uploads the tested image and deploys by digest. The [startup probe](https://docs.cloud.google.com/run/docs/configuring/healthchecks) checks `/api/ready` against the migrated database. Confirm the ready revision, then use an authenticated HTTPS connection to check administrator sign-in and the portfolio. If necessary, redirect traffic to the previous compatible revision. Changing traffic does not revert database migrations.

The service runs Angular, FastAPI and the loopback simulator together with demo sign-in disabled. **Cloud SQL and one always-on Cloud Run instance can incur ongoing charges.** The single warm instance keeps the built-in scheduler running. This deployment requires a configured Google project. Local and CI checks do not verify Google permissions or a live deployment.
