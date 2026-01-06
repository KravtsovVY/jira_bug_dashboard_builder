
# Quickstart — step-by-step deployment (Windows PowerShell)

This guide shows how to prepare your machine, build and run the stack locally using Docker Compose,
apply migrations, execute the initial load from Jira and open Grafana.

Prerequisites / Preparation
- A machine with Docker Desktop installed and running (includes Docker Engine + Compose). Download:
  - Docker Desktop: https://www.docker.com/get-started
- (Optional) If you want to run Alembic locally instead of in the ETL container: Python 3.11+, pip and a virtualenv.
- Network access to Jira Cloud (the machine must be able to reach your `JIRA_BASE_URL`).

1) Clone repository and prepare environment

Open PowerShell and run:

```powershell
git clone <repo-url> bug_service
cd bug_service
cp .env.example .env
# Edit .env with your Jira credentials (JIRA_BASE_URL, JIRA_EMAIL, JIRA_API_TOKEN), project key and DB passwords
notepad .env
```

Important `.env` values to set:
- `JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN`, `JIRA_PROJECT_KEY`, `BUG_SINCE_DATE`
- DB users and passwords (`POSTGRES_*`, `JIRA_DB_ADMIN_*`, `JIRA_DB_RO_*`)
- Grafana admin (`GRAFANA_ADMIN_USER`, `GRAFANA_ADMIN_PASSWORD`)

2) Build and start services

Start Docker Desktop, then run:

```powershell
docker compose up -d --build
```

This will:
- pull `postgres` and `grafana` images
- build the `etl` image (`Dockerfile.etl`) — now reused both for manual CLI runs and the scheduler
- start containers. The DB init script `docker/db/init-users.sh` will create DB users and schemas on first start. The `scheduler` service will also start and wait for its cron schedule.

3) Apply Alembic migrations (create tables)

Run migrations inside the ETL container (recommended):

```powershell
docker compose run --rm etl alembic upgrade head
```

Alternatively, if you have Python and dependencies installed locally (not required):

```powershell
python -m pip install -r requirements.txt
alembic upgrade head
```

4) Initial fetch from Jira and build report

Run initial load (fetch all Bugs created since `BUG_SINCE_DATE`) and build reporting table:

```powershell
docker compose run --rm etl python -m app.cli fetch-initial
docker compose run --rm etl python -m app.cli build-report
```

Notes:
- `fetch-initial` will set `technical.sync_state.last_sync_ts` to the maximum `updated` value observed.
- `build-report` reads `raw.jira_issues` and upserts into `report.bugs`.

5) Verify Grafana

Open Grafana in a browser:

http://localhost:3000

Login with credentials from `.env` (`GRAFANA_ADMIN_USER`/`GRAFANA_ADMIN_PASSWORD`).

If provisioning succeeded, a PostgreSQL datasource named `PostgreSQL` (or the default) will be available. If not, add it manually:

- Type: `PostgreSQL`
- Host: `db:5432` (or `localhost:5432` if you expose port locally)
- Database: value of `DB_NAME` (default `jira_metrics`)
- User: `jira_report_ro` (or `JIRA_DB_RO_USER`)
- Password: `JIRA_DB_RO_PASSWORD`

Grafana example queries (use `${product}` variable or filter by `project_key`):

- Total bugs:
```sql
SELECT count(*) FROM report.bugs WHERE project_key = '$project'
```
- Open bugs:
```sql
SELECT count(*) FROM report.bugs WHERE project_key = '$project' AND is_open = true
```
- % Reopened:
```sql
SELECT 100.0 * sum(CASE WHEN is_reopened THEN 1 ELSE 0 END) / NULLIF(count(*),0) FROM report.bugs WHERE project_key = '$project'
```
- Median resolution time (hours):
```sql
SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY resolution_time_hours) FROM report.bugs WHERE project_key = '$project' AND resolved_at IS NOT NULL
```

6) Incremental runs (scheduler container)

- The `scheduler` service in `docker-compose.yml` uses cron to run ETL commands without host-level cron.
- `ETL_CRON_SCHEDULE` defaults to `0 * * * *` (hourly). Override it in `.env` if you need another cadence (e.g., `30 2 * * *` for 02:30 UTC).
- `ETL_CRON_TZ` controls the cron timezone (defaults to `UTC`).
- Each tick runs:
  1. `python -m app.cli update-db`
  2. `python -m app.cli fetch-incremental`
- View logs with `docker compose logs -f scheduler`.

> Need an external scheduler instead? Stop the service (`docker compose stop scheduler`) and run the commands manually or via host cron/CI.

7) Backups

Simple `pg_dump` example (run on host, requires `pg_dump` or use `docker exec` into DB container):

```powershell
# using docker exec
docker exec -i $(docker ps -qf "name=db") pg_dump -U ${JIRA_DB_ADMIN_USER} ${DB_NAME} > backups/jira_metrics_$(Get-Date -Format yyyy-MM-dd).sql

# or, if pg_dump available locally
pg_dump -h localhost -U jira_admin jira_metrics > backups/jira_metrics_$(Get-Date -Format yyyy-MM-dd).sql
```

Troubleshooting & tips
- If the ETL container cannot connect to Jira: verify `JIRA_BASE_URL`, network access and `JIRA_API_TOKEN`.
- If Alembic fails to connect: check `.env` DB settings and that Postgres container is healthy.
- To inspect raw rows:

```powershell
docker compose run --rm etl psql "postgresql://${DB_USER}:${DB_PASSWORD}@${DB_HOST}:${DB_PORT}/${DB_NAME}" -c "SELECT count(*) FROM raw.jira_issues;"
```

Extensibility
- The code has an obvious hook to add Slack notifications when jobs fail — see `app/cli.py` and add try/except wrappers to call a notifier.
- For performance consider converting `build-report` to use bulk/batched upserts instead of row-by-row inserts.

