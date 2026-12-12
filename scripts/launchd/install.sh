#!/usr/bin/env bash
# Pasang cleanup_throttle harian melalui launchd (macOS).
# Guna:
#   scripts/launchd/install.sh            # pasang dan aktifkan
#   scripts/launchd/install.sh status     # semak job dan jadual
#   scripts/launchd/install.sh run        # jalankan sekarang (tanpa tunggu 03:00)
#   scripts/launchd/install.sh remove     # buang job
#
# Cron tidak dipakai: daemon cron tidak berjalan pada macOS moden dan
# `crontab` boleh gagal tanpa sebab jelas.
set -euo pipefail

cd "$(dirname "$0")/../.."
PROJECT_DIR="$(pwd)"
LABEL="com.samara.hrms.cleanup-throttle"
DOMAIN="gui/$(id -u)"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
SCRIPT="$PROJECT_DIR/scripts/cleanup_throttle.sh"

case "${1:-install}" in
    install)
        if [ ! -x "$SCRIPT" ]; then
            echo "Skrip tidak dijumpai atau tidak boleh dijalankan: $SCRIPT" >&2
            exit 1
        fi
        mkdir -p "$HOME/Library/LaunchAgents"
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
</dict>
</plist>
PLIST_EOF
        # Ganti job lama jika ada, kemudian muat fail baru.
        launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
        launchctl bootstrap "$DOMAIN" "$PLIST"
        echo "Job dipasang: $LABEL (setiap hari 03:00)."
        echo "Log: $PROJECT_DIR/logs/cleanup_throttle.log"
        ;;
    status)
        if ! launchctl print "$DOMAIN/$LABEL" 2>/dev/null | grep -E "state =|runs =|last exit code|\"Hour\"|\"Minute\""; then
            echo "Job tidak aktif: $LABEL" >&2
            exit 1
        fi
        ;;
    run)
        launchctl kickstart -p "$DOMAIN/$LABEL"
        echo "Job dimulakan. Semak $PROJECT_DIR/logs/cleanup_throttle.log"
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
