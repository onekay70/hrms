#!/usr/bin/env bash
# Pasang cleanup_throttle harian melalui launchd (macOS).
# Guna:
#   scripts/launchd/install.sh            # pasang dan aktifkan
#   scripts/launchd/install.sh status     # semak jadual
#   scripts/launchd/install.sh run        # jalankan sekarang (tanpa tunggu 03:00)
#   scripts/launchd/install.sh remove     # buang job
#
# Cron tidak dipakai: daemon cron tidak berjalan pada macOS moden dan
# `crontab` boleh gagal tanpa sebab jelas.
set -euo pipefail

cd "$(dirname "$0")/../.."
PROJECT_DIR="$(pwd)"
LABEL="com.samara.hrms.cleanup-throttle"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
DOMAIN="gui/$(id -u)"
SCRIPT="$PROJECT_DIR/scripts/cleanup_throttle.sh"
LOG_DIR="$PROJECT_DIR/logs"

if [ ! -x "$SCRIPT" ]; then
    echo "Skrip tidak dijumpai atau tidak boleh dijalankan: $SCRIPT" >&2
    exit 1
fi

cmd="${1:-install}"

case "$cmd" in
    install)
        mkdir -p "$HOME/Library/LaunchAgents" "$LOG_DIR"
        if [ -f "$PLIST" ]; then
            echo "Job sedia ada akan diganti: $PLIST"
        fi
        cat > "$PLIST" <<PLIST_EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>$LABEL</string>
    <key>ProgramArguments</key>
    <array>
        <string>/bin/bash</string>
        <string>$SCRIPT</string>
    </array>
    <key>WorkingDirectory</key>
    <string>$PROJECT_DIR</string>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key>
        <integer>3</integer>
        <key>Minute</key>
        <integer>0</integer>
    </dict>
    <key>RunAtLoad</key>
    <false/>
    <key>StandardOutPath</key>
    <string>$LOG_DIR/cleanup_throttle.launchd.log</string>
    <key>StandardErrorPath</key>
    <string>$LOG_DIR/cleanup_throttle.launchd.log</string>
</dict>
</plist>
PLIST_EOF
        # Muat semula supaya fail baru dipakai.
        launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
        launchctl bootstrap "$DOMAIN" "$PLIST"
        launchctl enable "$DOMAIN/$LABEL"
        echo "Job dipasang: $LABEL"
        echo "Jadual: setiap hari pukul 03:00 waktu tempatan."
        echo "Plist: $PLIST"
        ;;
    status)
        if launchctl print "$DOMAIN/$LABEL" >/dev/null 2>&1; then
            launchctl print "$DOMAIN/$LABEL" | grep -E "state|program|runs|last exit code|path =" || true
            echo "--- jadual ---"
            launchctl print "$DOMAIN/$LABEL" | grep -A6 "com.apple.launchd.calendarinterval" || plutil -p "$PLIST" | grep -A4 StartCalendarInterval
        else
            echo "Job tidak aktif: $LABEL" >&2
            exit 1
        fi
        ;;
    run)
        launchctl kickstart -p "$DOMAIN/$LABEL"
        echo "Job dimulakan. Semak $LOG_DIR/cleanup_throttle.log"
        ;;
    remove)
        launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
        rm -f "$PLIST"
        echo "Job dibuang: $LABEL"
        ;;
    *)
        echo "Guna: install | status | run | remove" >&2
        exit 1
        ;;
esac
