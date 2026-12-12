#!/usr/bin/env bash
# Jalankan cleanup_throttle dan tulis output ke logs/cleanup_throttle.log.
# Dipanggil oleh launchd (macOS) atau cron (Linux).
set -euo pipefail
cd "$(dirname "$0")/.."

PYTHON="${PYTHON:-venv/bin/python}"
if [ ! -x "$PYTHON" ]; then
    PYTHON="python3"
fi

mkdir -p logs
exec >> logs/cleanup_throttle.log 2>&1
echo "--- $(date '+%Y-%m-%d %H:%M:%S %Z') cleanup_throttle ---"
exec "$PYTHON" manage.py cleanup_throttle
