#!/usr/bin/env bash
# Pasang sandaran harian melalui launchd (macOS) pukul 02:00.
# Guna:
#   scripts/launchd/backup-install.sh            # pasang dan aktifkan
#   scripts/launchd/backup-install.sh status     # semak job dan jadual
#   scripts/launchd/backup-install.sh run        # jalankan sekarang (tanpa tunggu 02:00)
#   scripts/launchd/backup-install.sh remove     # buang job
#
# Job ini berasingan daripada cleanup_throttle (03:00). Fail .env dibaca
# oleh scripts/db/backup.sh sendiri, jadi plist tidak perlu kata laluan.
set -euo pipefail

cd "$(dirname "$0")/../.."
PROJECT_DIR="$(pwd)"
LABEL="com.samara.hrms.backup"
DOMAIN="gui/$(id -u)"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
SCRIPT="$PROJECT_DIR/scripts/db/backup.sh"

case "${1:-install}" in
    install)
        if [ ! -x "$SCRIPT" ]; then
            echo "Skrip tidak dijumpai atau tidak boleh dijalankan: $SCRIPT" >&2
            exit 1
        fi
        mkdir -p "$HOME/Library/LaunchAgents" "$PROJECT_DIR/backups" "$PROJECT_DIR/logs"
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
        <integer>2</integer>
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
        echo "Job dipasang: $LABEL (setiap hari 02:00)."
        echo "Sandaran: $PROJECT_DIR/backups/"
        echo "Log: $PROJECT_DIR/logs/backup.log"
        ;;
    status)
        if ! launchctl print "$DOMAIN/$LABEL" 2>/dev/null | grep -E "state =|runs =|last exit code|\"Hour\"|\"Minute\""; then
            echo "Job tidak aktif: $LABEL" >&2
            exit 1
        fi
        ;;
    run)
        launchctl kickstart -p "$DOMAIN/$LABEL"
        echo "Job dimulakan. Semak $PROJECT_DIR/logs/backup.log"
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
