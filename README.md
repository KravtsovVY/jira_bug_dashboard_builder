# bug_service

Minimal ETL project to extract Bug issues from Jira Cloud, persist raw payloads in PostgreSQL,
build a reporting layer for analytics and expose metrics to Grafana.

This repository contains a ready-to-run local stack (Docker Compose) with:
- Postgres (data + init scripts)
- ETL service (Python) that fetches issues from Jira, stores raw JSON and builds a `report.bugs` table
- Grafana with a provisioned PostgreSQL datasource
- Scheduler container that triggers `update-db` and `fetch-incremental` via cron

Goals
- Keep full raw Jira JSON in `raw.jira_issues` for auditability
- Maintain a normalized reporting table `report.bugs` for dashboards
- Support initial and incremental loads from Jira (JQL-based)

Files of interest
- `docker-compose.yml` — stack orchestration
- `Dockerfile.etl` — ETL image
- `docker/cron/start.sh` / `docker/cron/run_etl.sh` — cron setup and ETL commands
- `app/` — python application (config, db, jira client, etl, cli)
- `alembic/` — DB migrations
- `.env.example` — example environment variables
- `quickstart.md` — quick start guide (step-by-step)

Read `quickstart.md` for an opinionated quick-run sequence.

## Scheduler

- The `scheduler` service in `docker-compose.yml` reuses the ETL image and runs cron.
- `ETL_CRON_SCHEDULE` defaults to `0 * * * *` (hourly) and can be overridden in `.env`.
- `ETL_CRON_TZ` controls the cron timezone (default `UTC`).
- Each cron tick runs the commands sequentially:
  1. `python -m app.cli update-db`
  2. `python -m app.cli fetch-incremental`
- Logs are emitted to the container stdout (`docker logs bug_service-scheduler-1`).

