#!/usr/bin/env bash
# Uji sandaran dan pulih PostgreSQL tanpa ganggu pangkalan data sebenar.
#
# Skrip buat sandaran baharu dari pangkalan data sumber, pulihkannya ke
# pangkalan data sementara, bandingkan kiraan rekod semua jadual, semak
# pangkalan data sumber tidak berubah, kemudian padam pangkalan data
# sementara dan fail ujian.
#
# Guna:
#   scripts/db/test-backup-restore.sh
#   scripts/db/test-backup-restore.sh --keep-temp   # jangan padam DB sementara
#
# Pilihan melalui pemboleh ubah persekitaran (laluai dari fail .env):
#   DJANGO_DB_HOST   (laluai: 127.0.0.1)
#   DJANGO_DB_PORT   (laluai: 5432)
#   DJANGO_DB_USER   (laluai: hrms_app)
#   DJANGO_DB_NAME   pangkalan data sumber, contoh: hrms
#   HRMS_TEST_DB     nama DB sementara (laluai: hrms_restore_test)
#
# Keselamatan:
#   - Nama DB sementara mesti bermula dengan "hrms_restore_test".
#   - Nama DB sementara tidak boleh sama dengan DB sumber.
#   - DB sumber hanya dibaca (pg_dump dan SELECT). Tiada DROP/ALTER padanya.

set -euo pipefail
cd "$(dirname "$0")/../.."

KEEP_TEMP=0
for arg in "$@"; do
    case "$arg" in
        --keep-temp) KEEP_TEMP=1 ;;
        *) echo "Pilihan tidak dikenali: $arg" >&2; exit 1 ;;
    esac
done

# Baca .env jika ada, tanpa menindih nilai persekitaran sedia ada.
# Nilai persekitaran mesti menang berbanding nilai dalam .env.
# Tanpa keutamaan ini, skrip akan senyap guna tetapan .env walaupun
# pengguna sudah tetapkan nilai lain dalam persekitaran.
if [ -f .env ]; then
    while IFS='=' read -r key value; do
        case "$key" in
            ''|'#'*) continue ;;
        esac
        # Hanya tetapkan kunci yang belum ada dalam persekitaran.
        if [ -z "${!key:-}" ]; then
            export "$key=$value"
        fi
    done < .env
fi

HOST="${DJANGO_DB_HOST:-127.0.0.1}"
PORT="${DJANGO_DB_PORT:-5432}"
USER_APP="${DJANGO_DB_USER:-hrms_app}"
SOURCE_DB="${DJANGO_DB_NAME:-}"
TMP_DB="${HRMS_TEST_DB:-hrms_restore_test}"

fail() { echo "GAGAL: $*" >&2; exit 1; }

[ -n "$SOURCE_DB" ] || fail "DJANGO_DB_NAME kosong. Tetapkan dalam .env atau persekitaran."
[ -n "${DJANGO_DB_PASSWORD:-}" ] || fail "DJANGO_DB_PASSWORD kosong. Tetapkan dalam .env."
export PGPASSWORD="$DJANGO_DB_PASSWORD"

case "$TMP_DB" in
    hrms_restore_test|hrms_restore_test_*) ;;
    *) fail "Nama DB sementara mesti bermula dengan hrms_restore_test: $TMP_DB" ;;
esac
[ "$TMP_DB" != "$SOURCE_DB" ] || fail "DB sementara tidak boleh sama dengan DB sumber ($SOURCE_DB)."
[ "$TMP_DB" != "postgres" ] || fail "DB sementara tidak boleh postgres."

WORK="$(mktemp -d)"
DUMP="$WORK/hrms-test.dump"

cleanup() {
    if [ "$KEEP_TEMP" -ne 1 ]; then
        psql -h "$HOST" -p "$PORT" -U "$USER_APP" -d "$SOURCE_DB" -X -q \
            -c "DROP DATABASE IF EXISTS \"$TMP_DB\"" >/dev/null 2>&1 || true
    fi
    rm -rf "$WORK"
}
trap cleanup EXIT

count_all_tables() {
    # $1 = nama pangkalan data. Output: "skema.jadual|kira" untuk setiap jadual.
    local db="$1"
    local tables
    tables="$(psql -h "$HOST" -p "$PORT" -U "$USER_APP" -d "$db" -At -c \
        "SELECT schemaname || '.' || tablename FROM pg_tables \
         WHERE schemaname NOT IN ('pg_catalog','information_schema') ORDER BY 1")"
    [ -n "$tables" ] || fail "Tiada jadual ditemui dalam $db."
    while IFS= read -r t; do
        [ -n "$t" ] || continue
        local sch tbl n
        sch="${t%%.*}"; tbl="${t#*.}"
        n="$(psql -h "$HOST" -p "$PORT" -U "$USER_APP" -d "$db" -At -c \
            "SELECT count(*) FROM \"$sch\".\"$tbl\"")"
        printf '%s|%s\n' "$t" "$n"
    done <<< "$tables"
}

echo "Sumber: $SOURCE_DB  DB sementara: $TMP_DB  Hos: $HOST:$PORT"

# 1. Kiraan rekod pangkalan data sumber (hanya baca).
count_all_tables "$SOURCE_DB" | sort > "$WORK/prod-before.txt"
echo "Kiraan sumber direkodkan: $(wc -l < "$WORK/prod-before.txt" | tr -d ' ') jadual."

# 2. Buat sandaran baharu dari DB sumber.
pg_dump -h "$HOST" -p "$PORT" -U "$USER_APP" -Fc "$SOURCE_DB" > "$DUMP" \
    || fail "pg_dump gagal."
[ -s "$DUMP" ] || fail "Fail sandaran kosong."
echo "Sandaran dibuat: $(du -h "$DUMP" | cut -f1) ($DUMP)"

# 3. Cipta DB sementara, pulihkan sandaran padanya.
psql -h "$HOST" -p "$PORT" -U "$USER_APP" -d "$SOURCE_DB" -X -q \
    -c "DROP DATABASE IF EXISTS \"$TMP_DB\"" >/dev/null
createdb -h "$HOST" -p "$PORT" -U "$USER_APP" -O "$USER_APP" "$TMP_DB" \
    || fail "createdb gagal untuk $TMP_DB."
if ! pg_restore -h "$HOST" -p "$PORT" -U "$USER_APP" -d "$TMP_DB" \
        --no-owner --clean --if-exists "$DUMP" > "$WORK/restore.log" 2>&1; then
    cat "$WORK/restore.log" >&2
    fail "pg_restore gagal."
fi
[ ! -s "$WORK/restore.log" ] || { echo "Log pg_restore:"; cat "$WORK/restore.log"; }
echo "Pulih siap ke $TMP_DB."

# 4. Bandingkan kiraan rekod.
count_all_tables "$TMP_DB" | sort > "$WORK/restored.txt"
if ! diff -u "$WORK/prod-before.txt" "$WORK/restored.txt" > "$WORK/diff.txt"; then
    cat "$WORK/diff.txt" >&2
    fail "Kiraan rekod tidak sepadan antara sumber dan DB pulih."
fi
prod_total="$(awk -F'|' '{s+=$2} END{print s}' "$WORK/prod-before.txt")"
echo "OK: semua kiraan sepadan. Jumlah rekod: $prod_total."

# 5. Sahkan DB sumber tidak berubah.
count_all_tables "$SOURCE_DB" | sort > "$WORK/prod-after.txt"
diff -q "$WORK/prod-before.txt" "$WORK/prod-after.txt" >/dev/null \
    || fail "Kiraan DB sumber berubah semasa ujian. Jangan teruskan."
echo "OK: DB sumber $SOURCE_DB tidak berubah."

if [ "$KEEP_TEMP" -eq 1 ]; then
    echo "DB sementara dikekalkan (--keep-temp): $TMP_DB"
    echo "Padam manual: psql -d $SOURCE_DB -c 'DROP DATABASE $TMP_DB'"
else
    echo "DB sementara dan fail ujian akan dipadam."
fi
echo "UJIAN SANDARAN DAN PULIH LULUS."
