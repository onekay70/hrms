#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

PYTHON="${PYTHON:-venv/bin/python}"
if [ ! -x "$PYTHON" ]; then
    PYTHON="python3"
fi

# Log ke fail berasingan supaya mudah disemak (tambahan pada output cron).
mkdir -p logs
{
    echo "--- $(date '+%Y-%m-%d %H:%M:%S %Z') cleanup_throttle ---"
    "$PYTHON" manage.py cleanup_throttle
} >> logs/cleanup_throttle.log 2>&1
