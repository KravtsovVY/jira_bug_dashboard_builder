#!/bin/bash
set -euo pipefail

SCHEDULE="${ETL_CRON_SCHEDULE:-0 * * * *}"
CRON_TZ_VALUE="${ETL_CRON_TZ:-UTC}"
LOG_FILE="/var/log/etl-cron.log"
CRON_FILE="/etc/cron.d/etl"
LOGROTATE_FILE="/etc/logrotate.d/etl-cron"

{
  echo "SHELL=/bin/bash"
  echo "PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
  echo "CRON_TZ=${CRON_TZ_VALUE}"
  echo "${SCHEDULE} root bash /app/docker/cron/run_etl.sh >> ${LOG_FILE} 2>&1"
} > "${CRON_FILE}"

chmod 0644 "${CRON_FILE}"
touch "${LOG_FILE}"
cp /app/docker/cron/logrotate.conf "${LOGROTATE_FILE}"
chmod 0644 "${LOGROTATE_FILE}"

echo "[scheduler] Cron выражение: '${SCHEDULE}', таймзона: '${CRON_TZ_VALUE}'"
echo "[scheduler] Логи: ${LOG_FILE}"

cron
while true; do
  logrotate /etc/logrotate.conf
  sleep 1800
done

