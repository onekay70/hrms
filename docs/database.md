# Pangkalan data

Projek guna PostgreSQL dalam produksi dan SQLite hanya untuk pembangunan awal.
Pilihan dibuat oleh `DJANGO_DB_NAME`. Jika pemboleh ubah itu kosong, Django guna `db.sqlite3`.

## Sediakan PostgreSQL

1. Jalankan skrip persediaan sekali. Ia cipta peranan `hrms_app`, jadikan peranan itu pemilik pangkalan data `hrms`, dan cipta skema `hrms`.

```bash
psql -U postgres -d hrms -v ON_ERROR_STOP=1 -f scripts/db/setup.sql \
     -v app_password="$(grep '^DJANGO_DB_PASSWORD=' .env | cut -d= -f2-)"
```

Skrip mesti dijalankan dengan `-d hrms`. Ia cipta peranan `hrms_app` dengan hak `LOGIN` dan `CREATEDB`, tetapkan kata laluannya dari `app_password`, dan cipta skema `hrms`. Peranan itu juga jadi pemilik pangkalan data `hrms` dan pemilik skema `hrms`.

Jika jadual atau jujukan dalam skema `hrms` milik peranan lain, skrip tukar milik setiap satunya kepada `hrms_app`. Skrip tidak panggil `REASSIGN OWNED BY postgres` kerana `postgres` miliki objek sistem. Hanya objek dalam skema `hrms` yang ditukar.

Jika `CREATE DATABASE` gagal kerana tiada pangkalan data `hrms`, cipta dulu dengan `createdb`, kemudian jalankan semula skrip.

2. Semak sambungan:

```bash
set -a; . ./.env; set +a
PGPASSWORD="$DJANGO_DB_PASSWORD" psql -h 127.0.0.1 -U hrms_app -d hrms -c "select current_schema()"
```

3. Cipta jadual:

```bash
scripts/db/migrate.sh up
```

## Pemboleh ubah persekitaran

| Nama | Lalai | Keterangan |
| --- | --- | --- |
| `DJANGO_DB_NAME` | kosong | Nama pangkalan data. Kosong bermaksud SQLite |
| `DJANGO_DB_USER` | `hrms_app` | Peranan PostgreSQL |
| `DJANGO_DB_PASSWORD` | kosong | Kata laluan peranan |
| `DJANGO_DB_HOST` | `127.0.0.1` | Hos |
| `DJANGO_DB_PORT` | `5432` | Port |
| `DJANGO_DB_SCHEMA` | kosong | Skema carian, contoh `hrms` |
| `DJANGO_DB_CONN_MAX_AGE` | `60` | Saat sambungan kekal |

Nilai ini dibaca dari fail `.env` di akar projek. Fail itu tidak masuk git. Salin `.env.example` sebagai titik mula.

Jika `DJANGO_DEBUG=0` dan `DJANGO_DB_NAME` kosong, aplikasi berhenti dengan mesej jelas.

## Migrasi: padanan Flyway

Django sudah ada sistem migrasi berversi. Ia buat kerja yang sama seperti Flyway.

| Flyway | Django |
| --- | --- |
| `V1__init.sql` | `app/migrations/0001_initial.py` |
| `flyway_schema_history` | Jadual `django_migrations` |
| `flyway migrate` | `python manage.py migrate` |
| `flyway info` | `python manage.py showmigrations --plan` |
| `flyway validate` | `python manage.py makemigrations --check` |
| Skrip SQL | Migrasi Python atau `migrations.RunSQL` |

Tidak perlu pasang Flyway. Guna skrip pembalut ini:

```bash
scripts/db/migrate.sh status   # senarai migrasi dan status
scripts/db/migrate.sh plan     # langkah yang akan dijalankan
scripts/db/migrate.sh up       # pasang semua migrasi
scripts/db/migrate.sh check    # gagal jika model tiada migrasi
scripts/db/migrate.sh new core # cipta migrasi baru
```

Peraturan penting, sama seperti Flyway:

- Jangan ubah migrasi yang sudah masuk git. Cipta migrasi baru.
- Semua migrasi mesti masuk git bersama kod.
- Jalankan `migrate.sh check` dalam CI. Ia gagal jika model berubah tanpa migrasi.

### Migrasi data

Untuk ubah data, bukan struktur, cipta migrasi kosong:

```bash
python manage.py makemigrations core --empty --name isi_data_statutori
```

Tulis kod dalam `migrations.RunPython(forwards, backwards)`.

## Ujian

Django cipta pangkalan data `test_hrms` setiap kali ujian berjalan, kemudian buang. Peranan `hrms_app` mesti ada hak `CREATEDB`. Skrip `setup.sql` sudah beri hak itu.

```bash
python manage.py test
```

## Pindah data dari SQLite

Jika mahu bawa data sedia ada (`admin`, `emp001`):

```bash
# 1. Eksport dari SQLite
DJANGO_DB_NAME= python manage.py dumpdata --natural-primary --natural-foreign \
    -e contenttypes -e auth.Permission -e sessions > /tmp/hrms.json

# 2. Muat ke PostgreSQL (fail .env mesti ada)
python manage.py loaddata /tmp/hrms.json
```

Padam `/tmp/hrms.json` selepas selesai kerana ia ada data peribadi.

## Sandaran

```bash
pg_dump -h 127.0.0.1 -U hrms_app -Fc hrms > hrms-$(date +%F).dump
pg_restore -h 127.0.0.1 -U hrms_app -d hrms --clean --if-exists hrms-2026-12-10.dump
```

Letak arahan `pg_dump` dalam cron harian dan simpan salinan di luar mesin ini.

### Sandaran berkala (skrip projek)

Skrip sandaran rasmi ialah `scripts/db/backup.sh`. Ia baca `.env`, cari `pg_dump`, tulis fail `backups/hrms-YYYY-MM-DD.dump` dalam projek, dan log ke `logs/backup.log`. Folder `backups/` masuk gitignore kerana sandaran mengandungi data peribadi pekerja. Sandaran lebih lama daripada 30 hari dipadam; tukar dengan `HRMS_BACKUP_RETENTION_DAYS`.

Pasang jadual ikut sistem operasi:

- macOS: `scripts/launchd/backup-install.sh` pasang job launchd pukul 02:00 (`com.samara.hrms.backup`). Guna `status`, `run` dan `remove` untuk semak, uji sekarang, dan buang.
- Linux: baris `0 2 * * * /path/ke/hrms_django/scripts/db/backup.sh` dalam `scripts/cron/hrms.cron`.

### Salinan luar pelayan (pilihan)

Tetapkan `HRMS_OFFSITE_DEST` dalam `.env` untuk salin folder `backups/` ke pemacu luar, NAS atau pelayan lain setiap kali sandaran berjalan. Skrip `backup.sh` buat salinan dengan `rsync --checksum --delete`, kemudian semak semula supaya tiada perbezaan. Fail checksum `*.sha256` turut disalin.

Contoh dalam `.env`:

```bash
HRMS_OFFSITE_DEST=/Volumes/NAMA_PEMACU/hrms-backups
# atau pelayan lain melalui SSH (mesti ada akses tanpa kata laluan):
# HRMS_OFFSITE_DEST=hrms@pelayan-lain:/backup/hrms
```

Untuk pelayan jauh, sediakan kunci SSH tanpa kata laluan (contoh `ssh-copy-id hrms@pelayan-lain`) sebelum sandaran berjalan. Jika `rsync` gagal, skrip sandaran pulang gagal dan log ke `logs/backup.log`.

Semakan manual:

```bash
HRMS_OFFSITE_DEST=/Volumes/NAMA_PEMACU/hrms-backups scripts/db/backup.sh
rsync -a --checksum --dry-run backups/ /Volumes/NAMA_PEMACU/hrms-backups/
```

Jangan masukkan fail `.dump` ke dalam git. Fail sandaran mengandungi data peribadi pekerja.

Semak satu jalanan:

```bash
ls -lh backups/
tail -5 logs/backup.log
pg_restore -l backups/hrms-$(date +%F).dump | head
```

## Uji sandaran dan pulih

Skrip `scripts/db/test-backup-restore.sh` uji sandaran dan pulih tanpa ganggu pangkalan data sebenar.

```bash
scripts/db/test-backup-restore.sh
```

Skrip buat lima langkah:

1. Rekod kiraan rekod setiap jadual dalam pangkalan data sumber (contoh `hrms`).
2. Buat sandaran baharu dengan `pg_dump`.
3. Pulihkan sandaran itu ke pangkalan data sementara `hrms_restore_test` dengan `pg_restore`.
4. Bandingkan kiraan rekod sumber dan pangkalan data pulih. Skrip gagal jika ada perbezaan.
5. Sahkan kiraan sumber tidak berubah, kemudian padam pangkalan data sementara dan fail ujian.

Pangkalan data sumber hanya dibaca. Tiada pemadaman atau ubah struktur dibuat padanya.

Keperluan:

- Fail `.env` mesti ada dengan `DJANGO_DB_NAME`, `DJANGO_DB_USER` dan `DJANGO_DB_PASSWORD`.
- Peranan aplikasi mesti ada hak `CREATEDB` untuk cipta pangkalan data sementara. Skrip `setup.sql` sudah beri hak itu.
- `pg_dump` dan `pg_restore` mesti dalam `PATH`.

Keutamaan nilai:

- Nilai yang sudah ada dalam persekitaran menang berbanding nilai dalam `.env`.
- Skrip hanya isi nilai dari `.env` jika kunci itu belum tetapkan dalam persekitaran.
- Contoh: `DJANGO_DB_HOST=localhost scripts/db/test-backup-restore.sh` guna `localhost`, bukan nilai hos dalam `.env`.

Semak keutamaan itu:

```bash
# Hos dari persekitaran mesti muncul dalam baris pertama output.
DJANGO_DB_HOST=localhost scripts/db/test-backup-restore.sh | head -1
# Sumber: hrms  DB sementara: hrms_restore_test  Hos: localhost:5432
```

Jika hos persekitaran tidak sah, skrip mesti gagal. Nilai `.env` tidak boleh selamatkannya secara senyap.

Pilihan:

| Pilihan | Keterangan |
| --- | --- |
| `scripts/db/test-backup-restore.sh --keep-temp` | Jangan padam pangkalan data sementara selepas uji. Mesej skrip tunjuk arahan padam manual. |
| `HRMS_TEST_DB=<nama>` | Nama pangkalan data sementara. Mesti bermula dengan `hrms_restore_test`. Jika tidak, skrip berhenti. |

Contoh output berjaya:

```text
Sumber: hrms  DB sementara: hrms_restore_test  Hos: 127.0.0.1:5432
Kiraan sumber direkodkan: 49 jadual.
Sandaran dibuat: 172K (.../hrms-test.dump)
Pulih siap ke hrms_restore_test.
OK: semua kiraan sepadan. Jumlah rekod: 420.
OK: DB sumber hrms tidak berubah.
UJIAN SANDARAN DAN PULIH LULUS.
```

Jalankan skrip ini selepas tukar versi PostgreSQL, tukar cara sandaran, atau sebelum pulih sandaran ke produksi. `pg_restore` dengan `--clean --if-exists` pada pangkalan data sebenar akan padam objek sedia ada. Jangan jalankannya pada DB sumber kecuali memang mahu ganti data.
