#!/bin/bash
set -euo pipefail

log() {
  echo "[$(date --iso-8601=seconds)] $*"
}

cd /app

log "Start update-db"
python -m app.cli update-db

log "Start fetch-incremental"
python -m app.cli fetch-incremental

log "Finish"

