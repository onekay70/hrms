# HRMS Django

[![CI](https://github.com/onekay70/hrms/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/onekay70/hrms/actions/workflows/ci.yml)

Sistem pengurusan sumber manusia (HRMS) berasaskan Django. Antara muka dalam Bahasa Melayu.

## Keperluan

- Python 3.13 atau lebih baru (`django-unfold` 0.112 mahu 3.13+)
- Django 5.x
- `reportlab` (PDF slip gaji)
- `openpyxl` (import pukal)
- Bootstrap 5.3.9 (UI) — dipasang secara lokal, tiada CDN. Lihat bahagian UI di bawah.
- DataTables 2.3.8 + jQuery 3.7.1 (jadual pekerja, payroll, kelulusan cuti dan claim) — dipasang secara lokal, tiada CDN. Lihat bahagian UI di bawah.

Pasang:

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8000
```

## Struktur

| Folder | Isi |
| --- | --- |
| `hrms/` | Tetapan, URL utama, WSGI |
| `core/` | Model pekerja, jabatan, kehadiran, cuti, claim, bonus, payroll. Dashboard dan halaman utama |
| `ess/` | Portal pekerja (profil, cuti, claim, slip gaji) |
| `leaveplus/` | Polisi cuti, cuti khas, bawa hadapan, kelulusan |
| `payslips/` | Slip gaji PDF dan penghantaran e-mel |
| `statutory/` | Fail KWSP, PERKESO, LHDN (CP39), bank; maklumat statutori syarikat dan pekerja |
| `bulkimport/` | Import data pekerja secara pukal (CSV) |
| `documents/` | Dokumen pekerja, versi, tarikh luput, pematuhan |
| `onboarding/` | Templat dan kes onboarding |
| `offboarding/` | Kes offboarding dan senarai tugas |
| `appraisals/` | Kitaran penilaian prestasi, kriteria, skor |
| `reports/` | Laporan dan eksport data HR |
| `governance/` | Audit log, manager jabatan |
| `rbac/` | Peranan, kebenaran modul, halaman urus peranan |
| `roles/` | Middleware akses, context processor menu, arahan pengurusan |
| `notifications/` | Notifikasi dalam sistem dan e-mel (pilihan) |
| `hrcommon/` | Fungsi kongsi sahaja. Tiada model atau template, tidak didaftar dalam `INSTALLED_APPS` |
| `core/static/bootstrap/` | Bootstrap 5.3.9 lokal: `css/bootstrap.min.css`, `js/bootstrap.bundle.min.js`, `LICENSE` (MIT) |
| `core/static/datatables/` | DataTables 2.3.8 (Bootstrap 5) + jQuery 3.7.1 lokal, dengan `LICENSE.txt` dan `LICENSE-jQuery.txt` (MIT) |

## UI

Antara muka guna Bootstrap 5.3.9 yang dipasang secara lokal dalam projek. Aplikasi tidak bergantung pada CDN, jadi UI berfungsi tanpa internet.

| Fail | Guna |
| --- | --- |
| `core/static/bootstrap/css/bootstrap.min.css` | Gaya Bootstrap. Dimuat oleh `base.html` |
| `core/static/bootstrap/js/bootstrap.bundle.min.js` | JS Bootstrap (termasuk Popper). Dimuat sekali di akhir `base.html` |
| `core/static/bootstrap/LICENSE` | Lesen MIT Bootstrap 5.3.9 |
| `core/static/core/style.css` | Gaya aplikasi di atas Bootstrap: menu sisi, kad statistik, warna badge status |

`base.html` muat fail ini melalui tag `{% asset 'bootstrap/css/bootstrap.min.css' %}` dan `{% asset 'bootstrap/js/bootstrap.bundle.min.js' %}`. Tag itu tambah `?v=<masa ubah fail>`, jadi pelayar ambil versi baru bila fail berubah.

Untuk naik taraf Bootstrap: muat turun fail versi baru, ganti kedua-dua fail dalam `core/static/bootstrap/`, kemas kini `LICENSE`, dan semak semula halaman utama dalam pelayar. Jangan tukar kepada CDN tanpa sebab jelas.

### DataTables (jadual pekerja, payroll, kelulusan cuti dan claim)

Jadual pekerja (`#employeeTable`), payroll (`#payrollTable`), kelulusan cuti (`#leaveTable`) dan claim (`#claimTable`) guna DataTables 2.3.8 dengan integrasi Bootstrap 5, dipasang secara lokal supaya aplikasi tidak bergantung pada CDN. DataTables menambah carian, susunan ikut lajur, pilihan bilangan rekod per halaman dan pembahagian halaman.

| Fail | Guna |
| --- | --- |
| `core/static/datatables/js/jquery-3.7.1.min.js` | jQuery 3.7.1. Keperluan DataTables 2.3.8 (masih guna jQuery) |
| `core/static/datatables/js/dataTables.min.js` | Teras DataTables 2.3.8 |
| `core/static/datatables/js/dataTables.bootstrap5.min.js` | Integrasi Bootstrap 5 untuk DataTables |
| `core/static/datatables/css/dataTables.bootstrap5.min.css` | Gaya DataTables Bootstrap 5 |
| `core/static/datatables/js/ms.json` | Teks Bahasa Melayu untuk carian, halaman dan maklumat rekod |
| `core/static/datatables/LICENSE.txt`, `LICENSE-jQuery.txt` | Lesen MIT DataTables dan jQuery |

Fail DataTables hanya dimuat pada halaman pekerja, payroll, kelulusan cuti dan claim melalui blok `extra_head` dan `extra_scripts` dalam `base.html`. Halaman lain tidak memuat fail ini. Carian dan susunan dikendalikan dalam pelayar; `employee_list` di pelayan tidak lagi menerima carian `?q=` dan menghantar semua pekerja yang boleh dilihat pengguna. Jadual yang dibina di pelayan atau diubah (seperti jadual yang ada borang kelulusan, butang padam dan pautan resit) tetap berfungsi kerana DataTables membaca baris yang sudah ada dalam HTML. Lajur wang payroll dan claim guna nilai `data-order` numerik supaya susunan ikut nilai sebenar dan bukan teks (contoh: RM 900 sebelum RM 1,000 dan RM 10,000). Lajur tarikh cuti dan claim guna nilai `data-order` ISO (`YYYY-MM-DD`) supaya susunan ikut tarikh sebenar.

Tab status cuti dan claim (`?status=`) kekal di halaman; DataTables hanya kendalikan carian dan susunan dalam senarai yang sudah ditapis itu.

Untuk naik taraf DataTables: muat turun fail versi baru, ganti fail dalam `core/static/datatables/`, kemas kini lesen, dan semak semula halaman pekerja, payroll, kelulusan cuti dan claim dalam pelayar.

## Peranan

- **HR Admin**: akses penuh semua modul.
- **Manager**: kelulusan cuti dan claim, penilaian pasukan.
- **Employee**: portal pekerja sahaja.
- **Payroll Officer**, **HR Executive**, **Auditor (Baca Sahaja)**: peranan tambahan dengan kebenaran terhad.

RBAC mengenakan akses mengikut laluan URL. `/admin/` guna kebenaran Django sendiri: pengguna `is_staff` boleh masuk, pengguna lain dihantar ke `/ess/`.

Satu pengguna mempunyai satu peranan portal (`UserRole`). Selepas log masuk, `is_staff` yang ada sekurang-kurangnya satu kebenaran admin dihantar terus ke `/admin/`. Staf tanpa kebenaran admin dan pengguna lain dihantar ke dashboard portal. Staf boleh tukar ruang kerja melalui menu "Ruang kerja" di sidebar portal. Pautan "View site" dalam menu akaun admin membawa kembali ke portal.

Tema portal disimpan pada akaun pengguna (`core.UserPreference`), jadi pilihan tema kekal apabila pengguna log masuk pada peranti lain. Tanpa pilihan pada akaun, tema diambil dari `localStorage` pelayar.

Log masuk disekat sementara selepas 5 cubaan gagal bagi nama pengguna yang sama dari satu IP, atau 20 cubaan gagal dari satu IP dalam 15 minit (`core.LoginFailure`). Pengguna boleh set semula kata laluan melalui `/lupa-kata-laluan/`; pautan dihantar ke e-mel akaun. Dalam pembangunan, e-mel dicetak ke konsol. Di produksi, tetapkan `DJANGO_EMAIL_*` untuk SMTP.

Permintaan set semula kata laluan dihadkan kepada 5 kali bagi satu IP dalam 15 minit (`core.PasswordResetRequest`).

Alamat IP diambil dari `REMOTE_ADDR`. Tetapkan `DJANGO_TRUST_X_FORWARDED_FOR=1` hanya jika pelayan berada di belakang proksi, supaya had dikira ikut IP pelanggan dan bukan IP proksi.

## Laluan utama

`/` dashboard, `/ess/` portal pekerja, `/employees/`, `/leaves/` kelulusan cuti, `/leave/my/` cuti khas, `/leave/approvals/`, `/leave/carry-forward/`, `/payslips/`, `/statutory/`, `/import/`, `/documents/`, `/onboarding/`, `/offboarding/`, `/appraisals/`, `/reports/`, `/governance/managers/`, `/governance/audit/`, `/rbac/`, `/notifications/`, `/admin/`.

## Ujian

```bash
python manage.py test
```

## Tetapan produksi

Panduan pangkalan data penuh ada di [`docs/database.md`](docs/database.md).

Semua nilai di bawah diambil dari pemboleh ubah persekitaran. Nilai lalai hanya untuk pembangunan.

### Pangkalan data

Pembangunan boleh guna SQLite. Produksi mesti guna PostgreSQL.

```bash
DJANGO_DB_NAME=hrms
DJANGO_DB_USER=hrms_app
DJANGO_DB_PASSWORD=<kata laluan peranan>
DJANGO_DB_HOST=127.0.0.1
DJANGO_DB_PORT=5432
DJANGO_DB_SCHEMA=hrms
```

Salin `.env.example` ke `.env` dan isi nilai. Fail `.env` tidak masuk git.

Sediakan peranan dan skema sekali:

```bash
psql -U postgres -d hrms -v ON_ERROR_STOP=1 -f scripts/db/setup.sql \
     -v app_password="$(grep '^DJANGO_DB_PASSWORD=' .env | cut -d= -f2-)"
```

Kemudian cipta jadual:

```bash
scripts/db/migrate.sh up
```

### Asas

```bash
DJANGO_DEBUG=0
DJANGO_SECRET_KEY=<nilai rawak sekurang-kurangnya 50 aksara>
DJANGO_ALLOWED_HOSTS=hrms.domain-anda.com
```

Apabila `DJANGO_DEBUG=0`, aplikasi berhenti dengan mesej jelas jika `DJANGO_SECRET_KEY` tiada atau terlalu pendek.

Lalai `ALLOWED_HOSTS` ialah `localhost` dalam produksi dan `127.0.0.1,localhost` dalam pembangunan. Hos `*` ditolak apabila `DJANGO_DEBUG=0`. Tetapkan domain sebenar dalam `DJANGO_ALLOWED_HOSTS`.

### HTTPS

```bash
DJANGO_SECURE_SSL_REDIRECT=1          # lalai 1
DJANGO_SECURE_HSTS_SECONDS=31536000   # lalai 1 tahun
DJANGO_CSRF_TRUSTED_ORIGINS=https://hrms.domain-anda.com
```

`DJANGO_CSRF_TRUSTED_ORIGINS` ialah senarai origin HTTPS yang dipercayai untuk semakan CSRF di belakang proksi. Asingkan lebih dari satu nilai dengan koma. Jika nilai ini kosong dalam produksi di belakang proksi HTTPS, borang POST mungkin ditolak. Tetapkan origin subdomain penuh, contoh `https://hrms.domain-anda.com`.

Dengan `DJANGO_DEBUG=0`, Django tetapkan HSTS, cookie sesi dan CSRF `Secure`, serta `SECURE_PROXY_SSL_HEADER`. Pastikan proksi (nginx, load balancer) hantar `X-Forwarded-Proto: https`.

Jika belum ada HTTPS, set `DJANGO_SECURE_SSL_REDIRECT=0` dan `DJANGO_SECURE_HSTS_SECONDS=0` semasa ujian awal.

### Fail statik

```bash
python manage.py collectstatic
```

`STATIC_ROOT` ialah `staticfiles/`. Hidangkan folder itu melalui pelayan web. Fail sumber berada dalam `core/static/`, termasuk Bootstrap lokal dalam `core/static/bootstrap/` dan DataTables lokal dalam `core/static/datatables/`.

`base.html` guna tag `{% asset 'core/style.css' %}` dan `{% asset 'bootstrap/css/bootstrap.min.css' %}`. Tag ini tambah `?v=<masa ubah fail>` secara automatik, jadi pelayar ambil versi baru bila fail berubah. Tiada pautan CDN untuk CSS atau JS Bootstrap, DataTables atau jQuery.

### Fail media

`MEDIA_ROOT` ialah `media/`. Django hanya hidangkan media bila `DJANGO_DEBUG=1`. Dalam produksi, hidangkan `/media/` melalui pelayan web. Jangan letak media dalam folder statik.

### E-mel

Pembangunan (`DJANGO_DEBUG=1`) cetak e-mel ke konsol. Produksi guna SMTP.

```bash
DJANGO_EMAIL_HOST=smtp.contoh.com
DJANGO_EMAIL_PORT=587
DJANGO_EMAIL_USER=<nama pengguna SMTP>
DJANGO_EMAIL_PASSWORD=<kata laluan SMTP>
DJANGO_EMAIL_USE_TLS=1
DJANGO_DEFAULT_FROM_EMAIL=hrms@domain-anda.com
DJANGO_NOTIFICATIONS_EMAIL=1          # hantar e-mel untuk notifikasi
```

Untuk ujian tanpa SMTP, set `DJANGO_EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend` atau `...locmem.EmailBackend`.

Di produksi (`DJANGO_DEBUG=0`), backend konsol ditolak dan SMTP mesti lengkap (`DJANGO_EMAIL_HOST`, `DJANGO_EMAIL_USER`, `DJANGO_EMAIL_PASSWORD`, `DJANGO_DEFAULT_FROM_EMAIL` bukan `@localhost`). Aplikasi berhenti pada permulaan dengan mesej jelas jika tetapan ini tiada, supaya e-mel set semula tidak gagal secara senyap di pelayan sebenar. Semak tetapan semasa (tanpa tunjuk kata laluan) dengan arahan di bawah, kemudian hantar e-mel ujian sebenar ke akaun anda:

```bash
DJANGO_SETTINGS_MODULE=hrms.settings python -c "import django; django.setup(); from django.conf import settings; print(settings.EMAIL_BACKEND, settings.EMAIL_HOST, settings.EMAIL_PORT, settings.EMAIL_USE_TLS, bool(settings.EMAIL_HOST_USER), bool(settings.EMAIL_HOST_PASSWORD), settings.DEFAULT_FROM_EMAIL)"
python manage.py shell -c "from django.core.mail import send_mail; print(send_mail('Ujian HRMS', 'E-mel ujian set semula kata laluan.', None, ['trugate.webapps@gmail.com']))"
```

Had cubaan juga dikenakan pada borang kata laluan baharu (`/set-semula/<uidb64>/<token>/`). Rekod lama dibersihkan dengan `python manage.py cleanup_throttle` (jalankan sekali sehari melalui cron).

#### Cron harian cleanup_throttle

Di pelayan sebenar (Linux), pasang cron sekali:

```bash
# 1. Semak laluan projek sebenar dalam fail contoh, kemudian pasang:
#    scripts/cron/hrms.cron mengandungi baris untuk pukul 03:00 setiap hari.
#    Ganti /path/ke/hrms_django dengan laluan projek sebenar.
crontab scripts/cron/hrms.cron
crontab -l   # sahkan baris wujud

# 2. Uji skrip sekali (tulis log ke logs/cleanup_throttle.log):
./scripts/cleanup_throttle.sh
tail -20 logs/cleanup_throttle.log
```

Jika pelayan sudah ada crontab, jangan timpa. Gabung baris cron secara manual.
Skrip guna `venv/bin/python` jika wujud, jika tidak `python3`. Output setiap jalanan ditambah ke `logs/cleanup_throttle.log`.

Pada macOS, jangan guna cron. Daemon cron tidak berjalan dan `crontab` boleh gagal. Guna launchd:

```bash
scripts/launchd/install.sh          # pasang job harian pukul 03:00
scripts/launchd/install.sh status   # semak job aktif dan jadual
scripts/launchd/install.sh run      # jalankan sekarang untuk ujian
scripts/launchd/install.sh remove   # buang job
```

Pemasang menulis `~/Library/LaunchAgents/com.samara.hrms.cleanup-throttle.plist` dan memuatnya dengan `launchctl`. Job berjalan semasa anda log masuk. Jika mesin tidur pada 03:00, job berjalan bila mesin bangun. Skrip sendiri menulis ke `logs/cleanup_throttle.log`, jadi tiada fail log kedua.

### Pelayan aplikasi (gunicorn + systemd)

Jangan guna `runserver` di produksi. Guna gunicorn dengan unit systemd sedia ada.

```bash
# 1. Pasang kebergantungan dalam venv pelayan
cd /srv/hrms
python3 -m venv venv
venv/bin/pip install -r requirements.txt
venv/bin/python manage.py migrate
venv/bin/python manage.py collectstatic --noinput

# 2. Sediakan unit. Sunting dahulu: laluan /srv/hrms dan User/Group.
sudo cp scripts/systemd/hrms.service /etc/systemd/system/hrms.service
sudo systemctl daemon-reload
sudo systemctl enable --now hrms

# 3. Uji ia bermula
systemctl status hrms
journalctl -u hrms -n 30 --no-pager
curl --unix-socket /run/hrms/gunicorn.sock -o /dev/null -w "%{http_code}\n" http://localhost/admin/login/
```

Kod `200` bermaksud gunicorn menjawab permintaan. Jika `502`, semak `journalctl -u hrms`.

Unit itu guna 3 worker dan soket Unix `/run/hrms/gunicorn.sock`. Ia mula semula sendiri selepas 5 saat jika berhenti. `ExecReload` membolehkan `sudo systemctl reload hrms` selepas kod berubah.

Unit tidak menulis apa-apa ke folder home. `ProtectHome=true` menyekat `/home`, dan gunicorn menulis soket kawalannya ke `/run/hrms/gunicorn.ctl` kerana unit tetapkan `XDG_RUNTIME_DIR=/run/hrms`. Folder runtime itu dicipta oleh systemd dan dipadam bila servis berhenti.

`.env` dibaca oleh systemd melalui `EnvironmentFile=/srv/hrms/.env`, bukan oleh shell. Bezanya:

- systemd tidak buang komen di hujung baris. Komen mesti pada baris sendiri (`# ...`).
- systemd tidak kembangkan `$VAR`. Tulis nilai sebenar.
- Tanda petikan di hujung nilai disimpan. Jangan petik nilai melainkan nilai itu perlu.
- Baris `export NAMA=nilai` diabaikan.
- Jika fail `.env` tiada, servis gagal bermula. Semak `journalctl -u hrms`.

Kod tetapan pula guna `os.environ.setdefault`, jadi nilai dari systemd menang. Fail `.env` contoh dalam projek sudah ikut peraturan ini. Jaga kebenaran fail: systemd membacanya sebagai root, jadi `sudo chown root:hrms .env && sudo chmod 640 .env` mencukupi.

Fail `.env` pelayan mesti ada `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, tetapan pangkalan data dan tetapan `DJANGO_EMAIL_*`. Tanpanya aplikasi berhenti dan systemd tunjuk ralat dalam `journalctl`.

Nginx memerlukan blok minimum ini (ganti domain):

```nginx
server {
    listen 443 ssl;
    server_name hrms.domain-anda.com;

    location /static/ { alias /srv/hrms/staticfiles/; }
    location /media/  { alias /srv/hrms/media/; }

    location / {
        proxy_pass http://unix:/run/hrms/gunicorn.sock;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        client_max_body_size 20m;
    }
}
```

Jika nginx menghantar `X-Forwarded-For` dan pelayan hanya boleh dicapai melalui nginx, tetapkan `DJANGO_TRUST_X_FORWARDED_FOR=1` supaya had log masuk dikira ikut IP pelanggan.

### Semakan sebelum naik taraf

```bash
python manage.py check --deploy
```

Dengan `DJANGO_DEBUG=0` dan `DJANGO_SECRET_KEY` yang sah, semakan ini mesti pulang 0 isu.

## Senarai semak go-live

Ikut urutan ini di pelayan Linux. Contoh guna `/srv/hrms` dan pengguna `hrms`. Tukar mengikut pelayan anda.

### 1. Pengguna dan folder

```bash
sudo useradd --system --create-home --shell /usr/sbin/nologin hrms
sudo mkdir -p /srv/hrms && sudo chown -R hrms:hrms /srv/hrms
# Salin projek ke /srv/hrms, contoh dengan git.
```

Semak: `ls -ld /srv/hrms` milik `hrms`.

### 2. Venv dan kebergantungan

```bash
cd /srv/hrms
sudo -u hrms python3 -m venv venv
sudo -u hrms venv/bin/pip install -r requirements.txt
```

Semak: `venv/bin/gunicorn --version` pulang versi 25.1 atau lebih baru.

### 3. Pangkalan data PostgreSQL

```bash
sudo -u postgres psql -d hrms -v ON_ERROR_STOP=1 -f scripts/db/setup.sql \
     -v app_password="<kata laluan peranan>"
```

Butiran penuh ada di [`docs/database.md`](docs/database.md).

Semak: `psql` sebagai `hrms_app` boleh `select current_schema()`.

### 4. Fail `.env` produksi

```bash
sudo -u hrms cp .env.example .env
sudo -u hrms nano .env
sudo chown root:hrms .env && sudo chmod 640 .env
```

Isi nilai ini:

```bash
DJANGO_DEBUG=0
DJANGO_SECRET_KEY=<rawak sekurang-kurangnya 50 aksara>
DJANGO_ALLOWED_HOSTS=hrms.domain-anda.com
DJANGO_CSRF_TRUSTED_ORIGINS=https://hrms.domain-anda.com
DJANGO_TRUST_X_FORWARDED_FOR=1        # hanya jika pelayan di belakang nginx
DJANGO_DB_NAME=hrms
DJANGO_DB_USER=hrms_app
DJANGO_DB_PASSWORD=<kata laluan peranan>
DJANGO_DB_HOST=127.0.0.1
DJANGO_DB_PORT=5432
DJANGO_DB_SCHEMA=hrms
DJANGO_EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
DJANGO_EMAIL_HOST=smtp.gmail.com
DJANGO_EMAIL_PORT=587
DJANGO_EMAIL_USER=<akaun SMTP>
DJANGO_EMAIL_PASSWORD=<kata laluan aplikasi>
DJANGO_EMAIL_USE_TLS=1
DJANGO_DEFAULT_FROM_EMAIL=HRMS <alamat-penghantar@domain-anda.com>
DJANGO_NOTIFICATIONS_EMAIL=1
```

Ikut peraturan systemd: satu nilai setiap baris, tiada komen di hujung baris, tiada `$VAR`.

Semak tanpa tunjuk kata laluan:

```bash
cd /srv/hrms && sudo -u hrms env DJANGO_SETTINGS_MODULE=hrms.settings venv/bin/python -c "import django; django.setup(); from django.conf import settings; print(settings.DEBUG, settings.EMAIL_HOST, bool(settings.EMAIL_HOST_PASSWORD))"
```

Ia mesti cetak `False` di depan. Jika SMTP tidak lengkap, arahan ini gagal dengan mesej jelas.

### 5. Migrate

```bash
cd /srv/hrms
sudo -u hrms venv/bin/python manage.py migrate --noinput
```

Semak: `showmigrations` tiada baris `[ ]`.

### 6. Fail statik dan media

```bash
sudo -u hrms venv/bin/python manage.py collectstatic --noinput
sudo -u hrms mkdir -p media logs
```

Semak: `staticfiles/bootstrap/css/bootstrap.min.css` wujud.

### 7. Servis systemd

```bash
sudo cp scripts/systemd/hrms.service /etc/systemd/system/hrms.service
sudo nano /etc/systemd/system/hrms.service   # sahkan laluan dan User
sudo systemctl daemon-reload
sudo systemctl enable --now hrms
systemctl status hrms --no-pager
sudo -u hrms venv/bin/python manage.py check --deploy
```

Semak gunicorn menjawab:

```bash
curl --unix-socket /run/hrms/gunicorn.sock -o /dev/null -w "%{http_code}\n" http://localhost/admin/login/
```

Kod `200` bermaksud lulus. Jika bukan, baca `journalctl -u hrms -n 50 --no-pager`.

### 8. Nginx dan HTTPS

Pasang blok nginx di bahagian [Pelayan aplikasi](#pelayan-aplikasi-gunicorn--systemd) di atas, kemudian:

```bash
sudo nginx -t && sudo systemctl reload nginx
```

Semak dari luar: `curl -I https://hrms.domain-anda.com/login/` pulang `200` atau `302`.

### 9. Sandaran pg_dump berkala

Jalur sandaran dalam projek ini diuji pada macOS dan Linux. Skrip yang sama dipakai oleh launchd (macOS) dan cron (Linux). Fail sandaran ditulis ke `backups/` dalam projek; folder itu masuk gitignore kerana mengandungi data peribadi pekerja.

#### macOS (launchd, mesin ini)

```bash
scripts/launchd/backup-install.sh          # pasang job harian pukul 02:00
scripts/launchd/backup-install.sh status   # semak job dan jadual
scripts/launchd/backup-install.sh run      # jalankan sekarang untuk ujian
scripts/launchd/backup-install.sh remove   # buang job
```

Pemasang menulis `~/Library/LaunchAgents/com.samara.hrms.backup.plist` dan memuatnya dengan `launchctl`. Skrip sendiri menulis ke `logs/backup.log` dan `backups/hrms-YYYY-MM-DD.dump`. Jika mesin tidur pada 02:00, job berjalan bila mesin bangun.

#### Linux (cron)

Baris cron dalam `scripts/cron/hrms.cron`:

```cron
0 2 * * * /path/ke/hrms_django/scripts/db/backup.sh
```

Ganti `/path/ke/hrms_django` dengan laluan projek sebenar, kemudian pasang:

```bash
crontab scripts/cron/hrms.cron
crontab -l
```

#### Semak selepas satu jalanan

```bash
ls -lh backups/
tail -5 logs/backup.log
pg_restore -l backups/hrms-$(date +%F).dump | head
```

Log mesti tunjuk baris `OK` dan `pg_restore -l` mesti senaraikan isi sandaran. Uji pulih pada pangkalan data sementara:

```bash
./scripts/db/test-backup-restore.sh
```

#### Salinan luar pelayan

Tetapkan `HRMS_OFFSITE_DEST` dalam `.env`. Skrip `backup.sh` akan salin folder `backups/` ke destinasi itu setiap kali sandaran berjalan, dengan `rsync --checksum --delete`, kemudian semak semula supaya tiada perbezaan.

Contoh:

```bash
# Pemacu luar atau NAS yang dipasang:
HRMS_OFFSITE_DEST=/Volumes/NAMA_PEMACU/hrms-backups
# atau pelayan lain melalui SSH (akses tanpa kata laluan mesti sedia):
# HRMS_OFFSITE_DEST=hrms@pelayan-lain:/backup/hrms
```

Semak selepas satu jalanan:

```bash
HRMS_OFFSITE_DEST=/Volumes/NAMA_PEMACU/hrms-backups scripts/db/backup.sh
rsync -a --checksum --dry-run backups/ /Volumes/NAMA_PEMACU/hrms-backups/
```

Baris kedua mesti tiada output fail. Jika `rsync` gagal, skrip sandaran pulang gagal dan log ke `logs/backup.log`.

Jangan masukkan fail `.dump` ke dalam git. Fail sandaran mengandungi data peribadi pekerja.

### 10. Cron cleanup_throttle

```bash
sudo crontab -u hrms -e
```

Tambah:

```cron
# Bersih rekod cubaan lama pukul 03:00
0 3 * * * /srv/hrms/scripts/cleanup_throttle.sh
```

Semak:

```bash
sudo crontab -u hrms -l
tail -3 /srv/hrms/logs/cleanup_throttle.log
```

Skrip ini tulis sendiri ke `logs/cleanup_throttle.log`. Jangan timpa crontab sedia ada; tambah baris sahaja.

Jika pelayan ialah macOS, guna `scripts/launchd/install.sh` dan bukan cron.

### 11. Ujian hujung ke hujung

1. Buka `https://hrms.domain-anda.com/login/`. Log masuk sebagai staf HR.
2. Buat satu permohonan cuti sebagai pekerja. Luluskan sebagai manager.
3. Hantar satu slip gaji ke e-mel pekerja. Sahkan e-mel sampai.
4. Cuba `/lupa-kata-laluan/` dengan akaun sebenar. Sahkan pautan sampai dan boleh tukar kata laluan.
5. Masukkan kata laluan salah 6 kali. Sahkan mesej sekat muncul.

Selepas semua langkah lulus, sistem sedia untuk LIVE.
