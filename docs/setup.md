# Local setup

Use PowerShell from the project root. The verified environment used Python 3.12.9, uv 0.11.26, Node 24.11.0, npm 11.6.1 and Docker Compose 5.3.1 with Docker Desktop running Linux containers. The browser check uses Microsoft Edge.

## First installation

Check existing ports, containers and volumes before startup. Confirm the ports below are free and any existing PlacePilot resources belong to this workspace. If a database port conflicts, change its value in the root `.env` before starting Compose.

```powershell
docker ps -a --format '{{.Names}} {{.Ports}}'
docker volume ls --filter name=placepilot
netstat -ano -p tcp | Select-String ':(55434|55435|8000|5173)\s'
python scripts/init-env.py
uv sync --project apps/api --locked --python 3.12
npm.cmd --prefix apps/web ci
```

Run the initializer once. It creates an ignored `.env` with independent random passwords and refuses to overwrite it. Keep it with the local volumes. PostgreSQL initializes credentials on first use. The web app uses the relative `/health/ready` path. To change the API port, set `VITE_API_ORIGIN` in `apps/web/.env.local` to the corresponding loopback HTTP origin and restart Vite. Keep database settings in the root file.

## Start

In the first terminal, start PostgreSQL, apply the migration explicitly and run the API.

```powershell
docker compose up -d --wait db
Set-Location apps/api
.\.venv\Scripts\python.exe -m alembic upgrade head
# First installation only, after checking the reviewed release
.\.venv\Scripts\python.exe -m app.publication publish
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal at the root, start the web shell.

```powershell
npm.cmd --prefix apps/web run dev
```

Open [PlacePilot AI](http://127.0.0.1:5173). Use this exact origin for account requests. The [status page](http://127.0.0.1:5173/status) reflects the latest check. Use **Check again** after restoring a service. All exposed ports bind to loopback.

| Service | Port | Storage |
| --- | --- | --- |
| Development PostgreSQL | 55434 | `placepilot` in `placepilot-ai_data` |
| Test PostgreSQL | 55435 | `placepilot_test` in `placepilot-ai_test-data` |
| FastAPI | 8000 | Development database |
| Vite | 5173 | Same-origin health proxy |

## Verification

From the root, with both servers running, run the browser check and frontend checks. The browser script checks direct API status, the proxied response and the rendered label at desktop and mobile widths.

```powershell
node scripts/check-web.mjs
npm.cmd --prefix apps/web test
npm.cmd --prefix apps/web run lint
npm.cmd --prefix apps/web run typecheck
npm.cmd --prefix apps/web run build
docker compose up -d --wait test-db
Set-Location apps/api
.\.venv\Scripts\python.exe -m alembic current --check-heads
.\.venv\Scripts\python.exe -m alembic -x target=test upgrade head
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m tests.browser_flow
```

The integration suite uses the isolated test database. The migration test checks that it contains no users, companies, assessment attempts or bank sources and families, downgrades from `0010_mentor` to `0001_baseline` and upgrades again. Use a disposable test environment. Run the browser test after pytest and the web build. It checks the PostgreSQL identity, starts a dedicated API on 8012 and Vite preview on 5175, exercises Edge, writes local captures to `.artifacts/` and removes the temporary principal and test catalogue. Keep these two ports free. Restart the API after changing revisions so it loads the expected heads. A missing revision returns `migration_mismatch`. A failed database connection returns `database_unavailable`. Both use HTTP 503 and a request ID.

After the standard browser regression, run `python -m tests.assessment_browser` from `apps/api`. The separate assessment check requires a [verified local Python runner](evaluation.md#isolation-and-verification). It uses the same loopback ports, creates a disposable schema on the verified test service and removes it on exit. Only the test processes substitute the policy gate and use a five-second second section. The worker grades technical markers through the existing runner. Screenshots named `technical-*` in `.artifacts/` show isolated test activity. Use `--pilot --mentor` to verify the [mentor](mentor.md) with an isolated provider double. Run without these flags to check the missing-key experience.

For Phase 2A, see the [account API](accounts.md) for cookie and origin settings. Existing local environments use the new defaults automatically. Run `uv sync --project apps/api --locked --python 3.12` from the root before starting the API, then run the explicit migration for each database as shown above.

To reproduce the outage check from the root during local development, temporarily stop the PlacePilot development database and then restore it.

```powershell
docker compose stop db
node scripts/check-web.mjs unavailable
docker compose up -d --wait db
node scripts/check-web.mjs
```

## Local developer pilot

Use PowerShell 7 with Docker Desktop running Linux containers, the API virtual environment and the installed web dependencies. The private `.private/4a/*.jsonl` batches must be present locally. The launcher checks the pilot ports, refuses production configuration, generates a separate password once and applies the pilot migrations. It validates and imports both forms transactionally, verifies the restricted runner and all four references, builds the web app and starts the API, worker and web preview in background processes.

```powershell
Set-Location -LiteralPath 'C:\Projects\PlacePilot AI'
pwsh -NoProfile -File .\scripts\start-pilot.ps1 -DeveloperPilot
```

| Service | Loopback address | Storage |
| --- | --- | --- |
| Pilot web | [127.0.0.1:5176](http://127.0.0.1:5176/register) | Separate owner cookie |
| Pilot API | [127.0.0.1:8010](http://127.0.0.1:8010/health/ready) | Pilot account, attempts and results |
| PostgreSQL | 127.0.0.1:55436 | `placepilot_pilot` in `placepilot-developer-pilot_pilot-data` |

Register the first owner account or sign in with the pilot credentials. Complete the profile, select Ninja, Digital or Prime and open **My drive**. The server requires 124 eligible original submitted families, two matching forms, a verified runner and a current grading heartbeat. The 62-question clock starts on **Start assessment**. Each section locks on completion or expiry. The full allowance is 190 minutes. Submissions use the existing deterministic 100-mark policy. Review and publication remain pending. The pilot grants no TCS endorsement or hiring eligibility.

The launcher uses process-local `PLACEPILOT_PILOT=1` and `PLACEPILOT_WEB_ORIGIN=http://127.0.0.1:5176`. Keep these out of the shared application configuration. The private `.private/pilot/` directory holds the dedicated credential, runner proof, process IDs and logs. Reuse the existing volume and credential on restart. If the services are already running, open the web address directly. Check readiness in a separate PowerShell session.

```powershell
Set-Location -LiteralPath 'C:\Projects\PlacePilot AI\apps\api'
$env:PLACEPILOT_PILOT = '1'
$env:PLACEPILOT_WEB_ORIGIN = 'http://127.0.0.1:5176'
.\.venv\Scripts\python.exe -m app.pilot status
```

The existing pilot already has the 44 learning drafts. On a new isolated pilot only, after runner verification, use the same PowerShell environment and run `.\.venv\Scripts\python.exe -m app.pilot learning` with the private `.private/6b/learning.jsonl` batch. The command checks two exercises per skill, verifies the coding references and validates the stored batch. Learning availability is separate from the assessment gate. See [preparation](preparation-api.md).

To stop the pilot after a session, verify the service process IDs against `.private/pilot/services.pid` and stop those three processes. From the repository root, stop its database with `docker compose --env-file .private/pilot/db.env -f compose.pilot.yaml stop pilot-db`. The volume retains the account and history. To check the journey using disposable technical markers, run `python -m tests.assessment_browser --pilot` from `apps/api` in a standard test environment with the verified runner and production web build. Keep pilot mode disabled in that terminal.

## Phase 1 results

The initial installation used `uv sync --project apps/api --python 3.12` and `npm.cmd --prefix apps/web install` to create locks. The subsequent locked uv check passed. Three backend tests and three frontend tests passed. ESLint and the production build, including TypeScript, passed. Both databases returned `0001_baseline` and only the `alembic_version` table. Edge rendered the correct status at 1280 and 360 pixels. Liveness returned 200 throughout the outage. Readiness and the proxy returned 200, 503 and 200 across startup, outage and recovery.

## Shutdown and troubleshooting

Stop the two servers with Ctrl+C. From the root, `docker compose --profile test stop` stops both databases and preserves their volumes. If Docker is unavailable, start Docker Desktop and check `docker compose ps`. If readiness fails, confirm the database is healthy and run `alembic current --check-heads` using the API virtual environment. If Vite cannot connect, verify the API port and the web origin setting. A port conflict stops Vite so it cannot silently move to another address.
