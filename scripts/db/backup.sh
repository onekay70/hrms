#!/usr/bin/env bash
# Sandaran harian PostgreSQL dengan pg_dump.
# Dipanggil oleh launchd (macOS, 02:00) atau cron (Linux, 02:00).
#
# Sandaran disimpan dalam backups/ di akar projek. Folder itu dalam
# .gitignore kerana fail sandaran mengandungi data peribadi pekerja.
# Salinan di luar pelayan belum ditetapkan: buat bila ada pemacu luar,
# NAS atau pelayan lain, kemudian salin fail dari backups/ ke sana.
#
# Pilihan melalui pemboleh ubah persekitaran (laluai dari fail .env):
#   DJANGO_DB_HOST   (laluai: 127.0.0.1)
#   DJANGO_DB_PORT   (laluai: 5432)
#   DJANGO_DB_USER   (laluai: hrms_app)
#   DJANGO_DB_NAME   pangkalan data sumber, contoh: hrms
#   HRMS_BACKUP_DIR  folder sandaran (laluai: backups/ dalam projek)
#   HRMS_BACKUP_RETENTION_DAYS  padam sandaran lebih lama (laluai: 30)
set -euo pipefail
cd "$(dirname "$0")/../.."
PROJECT_DIR="$(pwd)"

# Baca .env jika ada, tanpa menindih nilai persekitaran sedia ada.
# Cara ini selamat untuk nilai yang ada ruang, contoh alamat e-mel.
if [ -f .env ]; then
    while IFS='=' read -r key value; do
        case "$key" in
            ''|'#'*) continue ;;
        esac
        if [ -z "${!key:-}" ]; then
            export "$key=$value"
        fi
    done < .env
fi

HOST="${DJANGO_DB_HOST:-127.0.0.1}"
PORT="${DJANGO_DB_PORT:-5432}"
USER_APP="${DJANGO_DB_USER:-hrms_app}"
SOURCE_DB="${DJANGO_DB_NAME:-}"
BACKUP_DIR="${HRMS_BACKUP_DIR:-$PROJECT_DIR/backups}"
RETENTION_DAYS="${HRMS_BACKUP_RETENTION_DAYS:-30}"
LOG_FILE="$PROJECT_DIR/logs/backup.log"

fail() { echo "[$(date '+%Y-%m-%d %H:%M:%S %Z')] GAGAL: $*" >> "$LOG_FILE"; echo "GAGAL: $*" >&2; exit 1; }

[ -n "$SOURCE_DB" ] || fail "DJANGO_DB_NAME kosong. Tetapkan dalam .env atau persekitaran."
[ -n "${DJANGO_DB_PASSWORD:-}" ] || fail "DJANGO_DB_PASSWORD kosong. Tetapkan dalam .env."
export PGPASSWORD="$DJANGO_DB_PASSWORD"

# launchd dan cron ada PATH yang kecil. Cari pg_dump di laluan biasa.
PG_DUMP=""
if command -v pg_dump >/dev/null 2>&1; then
    PG_DUMP="$(command -v pg_dump)"
else
    for cand in /opt/homebrew/bin/pg_dump /usr/local/bin/pg_dump /Library/PostgreSQL/*/bin/pg_dump; do
        if [ -x "$cand" ]; then
            PG_DUMP="$cand"
            break
        fi
    done
fi
[ -n "$PG_DUMP" ] || fail "pg_dump tidak ditemui. Pasang PostgreSQL client tools."

mkdir -p "$BACKUP_DIR" "$PROJECT_DIR/logs"

STAMP="$(date '+%Y-%m-%d')"
TARGET="$BACKUP_DIR/hrms-$STAMP.dump"
TMP_FILE="$BACKUP_DIR/.hrms-$STAMP.tmp"

echo "[$(date '+%Y-%m-%d %H:%M:%S %Z')] Mula sandaran $SOURCE_DB -> $TARGET" >> "$LOG_FILE"
if ! "$PG_DUMP" -h "$HOST" -p "$PORT" -U "$USER_APP" -Fc "$SOURCE_DB" > "$TMP_FILE" 2>> "$LOG_FILE"; then
    rm -f "$TMP_FILE"
    fail "pg_dump gagal untuk $SOURCE_DB."
fi
[ -s "$TMP_FILE" ] || { rm -f "$TMP_FILE"; fail "Fail sandaran kosong."; }

mv "$TMP_FILE" "$TARGET"
SIZE="$(du -h "$TARGET" | cut -f1)"
echo "[$(date '+%Y-%m-%d %H:%M:%S %Z')] OK: $TARGET ($SIZE)" >> "$LOG_FILE"
echo "Sandaran siap: $TARGET ($SIZE)"

# Padam sandaran lama ikut had tempoh simpanan.
if [ "$RETENTION_DAYS" -gt 0 ] 2>/dev/null; then
    find "$BACKUP_DIR" -name 'hrms-*.dump' -mtime +"$RETENTION_DAYS" -delete 2>/dev/null || true
fi
