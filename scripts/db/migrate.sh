#!/usr/bin/env bash
# Padanan ringkas Flyway untuk Django.
#
# Migrasi Django sudah versi dan berurutan seperti Flyway:
#   app/migrations/0001_initial.py, 0002_..., dan seterusnya.
# Django simpan sejarah dalam jadual django_migrations.
#
# Guna:
#   scripts/db/migrate.sh status   # senarai migrasi dan status
#   scripts/db/migrate.sh plan     # tunjuk langkah yang akan dijalankan
#   scripts/db/migrate.sh up       # jalankan migrasi yang belum dipasang
#   scripts/db/migrate.sh check    # gagal jika ada model tanpa migrasi
#   scripts/db/migrate.sh new core # cipta migrasi baru untuk app core

set -euo pipefail
cd "$(dirname "$0")/../.."

PYTHON="${PYTHON:-venv/bin/python}"
if [ ! -x "$PYTHON" ]; then
    PYTHON="python"
fi

cmd="${1:-up}"

case "$cmd" in
    status)
        "$PYTHON" manage.py showmigrations --plan
        ;;
    plan)
        "$PYTHON" manage.py migrate --plan
        ;;
    up)
        "$PYTHON" manage.py migrate --noinput
        "$PYTHON" manage.py showmigrations | grep -c '^\[ \]' >/dev/null 2>&1 && {
            echo "Masih ada migrasi belum dipasang." >&2
            exit 1
        }
        echo "Semua migrasi sudah dipasang."
        ;;
    check)
        "$PYTHON" manage.py makemigrations --check --dry-run
        echo "Tiada model tanpa migrasi."
        ;;
    new)
        shift
        if [ "$#" -eq 0 ]; then
            echo "Guna: scripts/db/migrate.sh new <app>" >&2
            exit 1
        fi
        "$PYTHON" manage.py makemigrations "$@"
        ;;
    *)
        echo "Arahan tidak dikenali: $cmd" >&2
        echo "Guna: status | plan | up | check | new <app>" >&2
        exit 1
        ;;
esac
