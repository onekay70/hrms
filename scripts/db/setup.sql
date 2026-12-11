-- Sediakan peranan dan skema PostgreSQL untuk HRMS.
-- Jalankan sekali sebagai superuser, contoh:
--   psql -U postgres -d postgres -v ON_ERROR_STOP=1 \
--        -v app_password="$(grep '^DJANGO_DB_PASSWORD=' .env | cut -d= -f2-)" \
--        -f scripts/db/setup.sql
--
-- Skrip ini selamat dijalankan berulang kali.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'hrms_app') THEN
        CREATE ROLE hrms_app LOGIN CREATEDB;
    END IF;
END
$$;

ALTER ROLE hrms_app WITH LOGIN CREATEDB PASSWORD :'app_password';

-- Skema khas aplikasi. Jadual Django akan dicipta di sini.
CREATE SCHEMA IF NOT EXISTS hrms AUTHORIZATION hrms_app;
GRANT ALL ON SCHEMA hrms TO hrms_app;

-- Beri hak pangkalan data. Langkah pemilik diletak akhir kerana ia gagal jika ada sambungan aktif.
GRANT ALL PRIVILEGES ON DATABASE hrms TO hrms_app;
ALTER ROLE hrms_app SET search_path TO hrms, public;

-- Tukar milik jadual dan jujukan dalam skema hrms kepada hrms_app.
-- REASSIGN OWNED BY postgres gagal kerana postgres miliki objek sistem,
-- jadi hanya objek dalam skema hrms yang ditukar.
DO $$
DECLARE r record;
BEGIN
    FOR r IN SELECT tablename FROM pg_tables WHERE schemaname = 'hrms' LOOP
        EXECUTE 'ALTER TABLE hrms.' || quote_ident(r.tablename) || ' OWNER TO hrms_app';
    END LOOP;
    FOR r IN SELECT sequencename FROM pg_sequences WHERE schemaname = 'hrms' LOOP
        EXECUTE 'ALTER SEQUENCE hrms.' || quote_ident(r.sequencename) || ' OWNER TO hrms_app';
    END LOOP;
END
$$;
ALTER SCHEMA hrms OWNER TO hrms_app;

-- Django ujian cipta pangkalan data test_hrms, jadi peranan mesti boleh CREATEDB.
-- Langkah ini gagal jika ada sambungan aktif. Tutup aplikasi sebelum jalankan.
ALTER DATABASE hrms OWNER TO hrms_app;
