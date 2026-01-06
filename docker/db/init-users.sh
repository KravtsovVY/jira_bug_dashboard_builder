#!/bin/bash
set -euo pipefail

echo "Running init-users.sh"

: ${POSTGRES_USER:?}

# Create or update DB and users in an idempotent way.
# Note: init scripts under /docker-entrypoint-initdb.d/ run only when the container
# initializes a fresh database cluster (i.e. first time the volume is empty).

DB_NAME="${POSTGRES_DB:-jira_metrics}"
ADMIN_USER="${JIRA_DB_ADMIN_USER:-jira_admin}"
ADMIN_PASS="${JIRA_DB_ADMIN_PASSWORD:-jira_admin_pass}"
RO_USER="${JIRA_DB_RO_USER:-jira_report_ro}"
RO_PASS="${JIRA_DB_RO_PASSWORD:-jira_report_ro_pass}"

echo "Ensuring database '${DB_NAME}' exists and users are configured"

# create database if it does not exist
DB_EXISTS=$(psql -U "$POSTGRES_USER" -tAc "SELECT 1 FROM pg_database WHERE datname='${DB_NAME}'")
if [ "$DB_EXISTS" != "1" ]; then
	echo "Creating database ${DB_NAME}"
	psql -U "$POSTGRES_USER" -c "CREATE DATABASE ${DB_NAME};"
fi


# create or update admin user
# helper to escape single quotes for SQL literals
escape_sql() {
	printf "%s" "$1" | sed "s/'/''/g"
}

ADMIN_PASS_ESCAPED=$(escape_sql "${ADMIN_PASS}")
RO_PASS_ESCAPED=$(escape_sql "${RO_PASS}")

# check and create/alter admin user
ADMIN_EXISTS=$(psql -U "$POSTGRES_USER" -tAc "SELECT 1 FROM pg_roles WHERE rolname='${ADMIN_USER}'")
if [ "$ADMIN_EXISTS" != "1" ]; then
	psql -U "$POSTGRES_USER" -c "CREATE ROLE ${ADMIN_USER} WITH LOGIN PASSWORD '${ADMIN_PASS_ESCAPED}';"
else
	psql -U "$POSTGRES_USER" -c "ALTER ROLE ${ADMIN_USER} WITH PASSWORD '${ADMIN_PASS_ESCAPED}';"
fi

# check and create/alter read-only user
RO_EXISTS=$(psql -U "$POSTGRES_USER" -tAc "SELECT 1 FROM pg_roles WHERE rolname='${RO_USER}'")
if [ "$RO_EXISTS" != "1" ]; then
	psql -U "$POSTGRES_USER" -c "CREATE ROLE ${RO_USER} WITH LOGIN PASSWORD '${RO_PASS_ESCAPED}';"
else
	psql -U "$POSTGRES_USER" -c "ALTER ROLE ${RO_USER} WITH PASSWORD '${RO_PASS_ESCAPED}';"
fi

# Ensure admin user has privileges on the database (idempotent).
# Run after user creation so the role exists and the commands succeed.
psql -U "$POSTGRES_USER" -v ON_ERROR_STOP=1 -c "GRANT ALL PRIVILEGES ON DATABASE ${DB_NAME} TO ${ADMIN_USER};"
psql -U "$POSTGRES_USER" -v ON_ERROR_STOP=1 -c "ALTER DATABASE ${DB_NAME} OWNER TO ${ADMIN_USER};"


# Create schemas and grant privileges inside the application's database
psql -U "$POSTGRES_USER" -d "$DB_NAME" -v ON_ERROR_STOP=1 <<-EOSQL
CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS report;
CREATE SCHEMA IF NOT EXISTS technical;

GRANT USAGE ON SCHEMA raw, report, technical TO ${ADMIN_USER};
GRANT USAGE ON SCHEMA raw, report, technical TO ${RO_USER};
GRANT ALL PRIVILEGES ON SCHEMA raw, report, technical TO ${ADMIN_USER};

-- ensure read-only user can select from existing tables
ALTER DEFAULT PRIVILEGES IN SCHEMA raw, report, technical GRANT SELECT ON TABLES TO ${RO_USER};
GRANT SELECT ON ALL TABLES IN SCHEMA raw, report, technical TO ${RO_USER};
EOSQL

echo "Init users done"
