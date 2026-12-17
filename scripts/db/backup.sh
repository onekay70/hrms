#!/usr/bin/env bash
# Sandaran harian PostgreSQL dengan pg_dump + salinan luar pelayan (pilihan).
# Dipanggil oleh launchd (macOS, 02:00) atau cron (Linux, 02:00).
#
# Sandaran disimpan dalam backups/ di akar projek. Folder itu dalam
# .gitignore kerana fail sandaran mengandungi data peribadi pekerja.
# Jika HRMS_OFFSITE_DEST ditetapkan, fail dalam backups/ disalin ke
# destinasi luar pelayan dan disemak dengan rsync --checksum.
#
# Pilihan melalui pemboleh ubah persekitaran (laluai dari fail .env):
#   DJANGO_DB_HOST   (laluai: 127.0.0.1)
#   DJANGO_DB_PORT   (laluai: 5432)
#   DJANGO_DB_USER   (laluai: hrms_app)
#   DJANGO_DB_NAME   pangkalan data sumber, contoh: hrms
#   HRMS_BACKUP_DIR  folder sandaran (laluai: backups/ dalam projek)
#   HRMS_BACKUP_RETENTION_DAYS  padam sandaran lebih lama (laluai: 30)
#   HRMS_OFFSITE_DEST  destinasi luar pelayan, contoh:
#                      /Volumes/NAMA_PEMACU/hrms-backups
#                      user@pelayan-lain:/backup/hrms
#                      (kosong = tiada salinan luar pelayan)
set -euo pipefail
cd "$(dirname "$0")/../.."
PROJECT_DIR="$(pwd)"

# Baca .env jika ada, tanpa menindih nilai persekitaran sedia ada.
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
OFFSITE_DEST="${HRMS_OFFSITE_DEST:-}"
LOG_FILE="$PROJECT_DIR/logs/backup.log"

fail() { echo "[$(date '+%Y-%m-%d %H:%M:%S %Z')] GAGAL: $*" >> "$LOG_FILE"; echo "GAGAL: $*" >&2; exit 1; }
info() { echo "[$(date '+%Y-%m-%d %H:%M:%S %Z')] $*" >> "$LOG_FILE"; echo "$*"; }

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

info "Mula sandaran $SOURCE_DB -> $TARGET"
if ! "$PG_DUMP" -h "$HOST" -p "$PORT" -U "$USER_APP" -Fc "$SOURCE_DB" > "$TMP_FILE" 2>> "$LOG_FILE"; then
    rm -f "$TMP_FILE"
    fail "pg_dump gagal untuk $SOURCE_DB."
fi
[ -s "$TMP_FILE" ] || { rm -f "$TMP_FILE"; fail "Fail sandaran kosong."; }

mv "$TMP_FILE" "$TARGET"
SIZE="$(du -h "$TARGET" | cut -f1)"
# Tulis checksum SHA-256 bagi fail sandaran untuk semakan salinan.
if command -v sha256sum >/dev/null 2>&1; then
    (cd "$BACKUP_DIR" && sha256sum "$(basename "$TARGET")" > "$(basename "$TARGET").sha256")
elif command -v shasum >/dev/null 2>&1; then
    (cd "$BACKUP_DIR" && shasum -a 256 "$(basename "$TARGET")" > "$(basename "$TARGET").sha256")
fi
info "OK: $TARGET ($SIZE)"

# Padam sandaran lama ikut had tempoh simpanan.
if [ "$RETENTION_DAYS" -gt 0 ] 2>/dev/null; then
    find "$BACKUP_DIR" -name 'hrms-*.dump' -mtime +"$RETENTION_DAYS" -delete 2>/dev/null || true
    find "$BACKUP_DIR" -name 'hrms-*.dump.sha256' -mtime +"$RETENTION_DAYS" -delete 2>/dev/null || true
fi

# Salinan luar pelayan (pilihan): mirror folder backups/ ke destinasi.
if [ -n "$OFFSITE_DEST" ]; then
    if ! command -v rsync >/dev/null 2>&1; then
        fail "rsync tidak ditemui. Pasang rsync untuk salinan luar pelayan."
    fi
    # Destinasi tempatan: cipta folder jika belum ada. Destinasi jauh (ada ':') biar rsync urus.
    case "$OFFSITE_DEST" in
        *:*) ;;
        *) mkdir -p "$OFFSITE_DEST" ;;
    esac
    info "Mula salinan luar pelayan: $BACKUP_DIR/ -> $OFFSITE_DEST/"
    if ! rsync -a --checksum --delete "$BACKUP_DIR/" "$OFFSITE_DEST/" >> "$LOG_FILE" 2>&1; then
        fail "rsync ke destinasi luar pelayan gagal: $OFFSITE_DEST"
    fi
    # Semak semula: dry-run dengan --checksum mesti tiada fail yang perlu dipindah.
    DRY_RUN_OUT="$(mktemp)"
    if ! rsync -a --checksum --dry-run --itemize-changes "$BACKUP_DIR/" "$OFFSITE_DEST/" > "$DRY_RUN_OUT" 2>>"$LOG_FILE"; then
        rm -f "$DRY_RUN_OUT"
        fail "Semakan rsync gagal: $OFFSITE_DEST"
    fi
    # Baris yang bermula dengan '<', '>' atau '*' menandakan perbezaan.
    if grep -E '^[<>*]' "$DRY_RUN_OUT" | grep -q .; then
        cat "$DRY_RUN_OUT" >> "$LOG_FILE"
        rm -f "$DRY_RUN_OUT"
        fail "Semakan salinan luar pelayan menemui perbezaan: $OFFSITE_DEST"
    fi
    rm -f "$DRY_RUN_OUT"
    info "OK: salinan luar pelayan selesai dan disemak: $OFFSITE_DEST"
fi
