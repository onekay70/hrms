"""Ujian import pukal: baca fail, tukar nilai, semak baris, simpan dan paparan."""

import json
from datetime import date
from decimal import Decimal as D

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from core.models import Employee
from . import importer
from .models import ImportJob

CSV_PEKERJA = (
    "emp_no,first_name,last_name,email,job_title,hire_date,basic_salary\n"
    "BULK-1,Siti,Aminah,siti@contoh.my,Kerani,2021-01-01,3000\n"
)


def fail_csv(teks, nama="data.csv"):
    return SimpleUploadedFile(nama, teks.encode("utf-8"), content_type="text/csv")


def medan(nama, model=Employee):
    return model._meta.get_field(nama)


class BacaFailTests(TestCase):
    def test_csv_koma_dibaca(self):
        headers, rows = importer.read_rows(fail_csv(CSV_PEKERJA))
        self.assertEqual(headers[0], "emp_no")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["first_name"], "Siti")

    def test_csv_titik_bertindih_dikesan(self):
        teks = "emp_no;first_name;last_name;email;job_title;hire_date\nBULK-1;Siti;Aminah;s@contoh.my;Kerani;2021-01-01\n"
        headers, rows = importer.read_rows(fail_csv(teks))
        self.assertEqual(headers[0], "emp_no")
        self.assertEqual(rows[0]["last_name"], "Aminah")

    def test_header_diubah_kepada_huruf_kecil_dan_dibuang_ruang(self):
        teks = " Emp_No , First_Name ,Last_Name,email,job_title,hire_date\nBULK-1,Siti,Aminah,s@contoh.my,Kerani,2021-01-01\n"
        headers, rows = importer.read_rows(fail_csv(teks))
        self.assertEqual(headers[0], "emp_no")
        self.assertIn("first_name", rows[0])

    def test_baris_kosong_dibuang(self):
        teks = CSV_PEKERJA + ",,,,,,\n"
        _, rows = importer.read_rows(fail_csv(teks))
        self.assertEqual(len(rows), 1)

    def test_fail_tanpa_baris_data_ditolak(self):
        with self.assertRaises(importer.ImportError_):
            importer.read_rows(fail_csv("emp_no,first_name\n"))

    def test_format_tidak_disokong_ditolak(self):
        fail = SimpleUploadedFile("data.pdf", b"%PDF-1.4", content_type="application/pdf")
        with self.assertRaises(importer.ImportError_):
            importer.read_rows(fail)

    def test_bom_utf8_dibuang(self):
        teks = "\ufeff" + CSV_PEKERJA
        headers, _ = importer.read_rows(fail_csv(teks))
        self.assertEqual(headers[0], "emp_no")


class TukarNilaiTests(TestCase):
    def test_tarikh_format_tempatan(self):
        nilai, skip = importer.convert(medan("hire_date"), "15/03/2022")
        self.assertEqual(nilai, date(2022, 3, 15))
        self.assertFalse(skip)

    def test_tarikh_salah_ditolak(self):
        with self.assertRaises(ValueError):
            importer.convert(medan("hire_date"), "2022-13-40")

    def test_nombor_perpuluhan_dengan_rm_dan_koma(self):
        nilai, _ = importer.convert(medan("basic_salary"), "RM 1,200.50")
        self.assertEqual(nilai, D("1200.50"))

    def test_nombor_perpuluhan_salah_ditolak(self):
        with self.assertRaises(ValueError):
            importer.convert(medan("basic_salary"), "abc")

    def test_ya_dibaca_sebagai_benar(self):
        nilai, _ = importer.convert(medan("is_foreign_worker"), "Ya")
        self.assertTrue(nilai)

    def test_tidak_dibaca_sebagai_palsu(self):
        nilai, _ = importer.convert(medan("is_foreign_worker"), "tidak")
        self.assertFalse(nilai)

    def test_boolean_salah_ditolak(self):
        with self.assertRaises(ValueError):
            importer.convert(medan("is_foreign_worker"), "mungkin")

    def test_pilihan_status_tanpa_beza_huruf_besar(self):
        nilai, _ = importer.convert(medan("status"), "AKTIF")
        self.assertEqual(nilai, "active")

    def test_pilihan_status_salah_ditolak(self):
        with self.assertRaises(ValueError):
            importer.convert(medan("status"), "berehat")

    def test_medan_wajib_kosong_ditolak(self):
        with self.assertRaises(ValueError):
            importer.convert(medan("first_name"), "")

    def test_medan_pilihan_kosong_jadi_teks_kosong(self):
        nilai, skip = importer.convert(medan("phone"), "")
        self.assertEqual(nilai, "")
        self.assertFalse(skip)

    def test_medan_dengan_nilai_lalai_dilangkau(self):
        nilai, skip = importer.convert(medan("basic_salary"), "")
        self.assertTrue(skip)
        self.assertIsNone(nilai)


class SemakBarisTests(TestCase):
    def _semak(self, teks):
        headers, rows = importer.read_rows(fail_csv(teks))
        return importer.validate_rows("employees", rows, headers)

    def test_baris_sah_jadi_pekerja_baharu(self):
        results, unknown, _ = self._semak(CSV_PEKERJA)
        self.assertEqual(unknown, [])
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["errors"], [])
        self.assertTrue(results[0]["created"])
        self.assertEqual(results[0]["instance"].full_name, "Siti Aminah")

    def test_lajur_tidak_dikenali_dilaporkan(self):
        teks = CSV_PEKERJA.replace("basic_salary", "gaji_pokok")
        _, unknown, _ = self._semak(teks)
        self.assertEqual(unknown, ["gaji_pokok"])

    def test_baris_pendua_dalam_fail_ditanda(self):
        teks = CSV_PEKERJA + "BULK-1,Ali,Bakar,ali@contoh.my,Kerani,2021-01-01,3000\n"
        results, _, _ = self._semak(teks)
        self.assertEqual(results[0]["errors"], [])
        self.assertIn("pendua", results[1]["errors"][0])

    def test_emp_no_sedia_ada_jadi_kemas_kini(self):
        Employee.objects.create(emp_no="BULK-1", first_name="Lama", last_name="Nama",
                                email="lama@contoh.my", job_title="Kerani", hire_date=date(2021, 1, 1))
        results, _, _ = self._semak(CSV_PEKERJA)
        self.assertFalse(results[0]["created"])
        self.assertEqual(results[0]["instance"].first_name, "Siti")

    def test_nilai_salah_menghalang_baris(self):
        teks = "emp_no,first_name,last_name,email,job_title,hire_date\nBULK-2,Siti,Aminah,bukan-emel,Kerani,2021-01-01\n"
        results, _, _ = self._semak(teks)
        self.assertTrue(results[0]["errors"])

    def test_tanpa_lajur_kunci_ditolak(self):
        teks = "first_name,last_name\nSiti,Aminah\n"
        results, _, _ = self._semak(teks)
        self.assertIn("Lajur kunci diperlukan", results[0]["errors"][0])

    def test_nombor_pekerja_dicari_dari_lajur_emp_no(self):
        self.assertEqual(importer.employee_id_field(), "emp_no")

    def test_sasaran_tidak_sah_ditolak(self):
        with self.assertRaises(KeyError):
            importer.get_model("tiada")


class SimpanBarisTests(TestCase):
    def test_commit_cipta_dan_kemas_kini(self):
        Employee.objects.create(emp_no="BULK-9", first_name="Lama", last_name="Nama",
                                email="lama@contoh.my", job_title="Kerani", hire_date=date(2021, 1, 1))
        teks = CSV_PEKERJA + "BULK-9,Siti,Aminah,s@contoh.my,Kerani,2021-01-01,3000\n"
        headers, rows = importer.read_rows(fail_csv(teks))
        results, _, _ = importer.validate_rows("employees", rows, headers)
        created, updated = importer.commit(results)
        self.assertEqual((created, updated), (1, 1))
        self.assertEqual(Employee.objects.count(), 2)

    def test_templat_csv_guna_nama_medan(self):
        isi = importer.template_csv("employees")
        self.assertTrue(isi.startswith("emp_no,"))
        self.assertIn("basic_salary", isi)

    def test_senarai_lajur_ada_medan_wajib(self):
        rows = {r["name"]: r for r in importer.column_info(Employee)}
        self.assertTrue(rows["first_name"]["required"])
        self.assertFalse(rows["phone"]["required"])


class PaparanImportTests(TestCase):
    def setUp(self):
        self.hr = User.objects.create_superuser(username="hr", email="hr@contoh.my", password="rahsia123")
        self.biasa = User.objects.create_user(username="biasa", password="rahsia123")

    def test_tanpa_log_masuk_dihantar_ke_login(self):
        response = self.client.get(reverse("bulkimport:index"))
        self.assertEqual(response.status_code, 302)

    def test_bukan_hr_dihantar_ke_portal(self):
        self.client.force_login(self.biasa)
        response = self.client.get(reverse("bulkimport:index"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/ess/")
        response = self.client.get(reverse("bulkimport:guide", args=["employees"]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/ess/")

    def test_hr_boleh_buka_halaman_import(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("bulkimport:index"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Import Pukal")

    def test_panduan_senaraikan_lajur(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("bulkimport:guide", args=["employees"]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["target"], "employees")
        self.assertTrue(response.context["columns"])

    def test_templat_dimuat_turun_sebagai_csv(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("bulkimport:template", args=["employees"]))
        self.assertEqual(response.status_code, 200)
        self.assertIn("templat_employees.csv", response["Content-Disposition"])
        self.assertTrue(response.content.startswith(b"emp_no,"))

    def test_muat_naik_cipta_kerja_pratonton(self):
        self.client.force_login(self.hr)
        response = self.client.post(reverse("bulkimport:upload", args=["employees"]), {"file": fail_csv(CSV_PEKERJA)})
        job = ImportJob.objects.get()
        self.assertRedirects(response, reverse("bulkimport:preview", args=[job.pk]))
        self.assertEqual(job.status, "previewed")
        self.assertEqual(len(json.loads(job.rows_json)), 1)

    def test_pratonton_kira_baris_sah_dan_ralat(self):
        self.client.force_login(self.hr)
        teks = CSV_PEKERJA + "BULK-2,Ali,Bakar,bukan-emel,Kerani,2021-01-01,3000\n"
        self.client.post(reverse("bulkimport:upload", args=["employees"]), {"file": fail_csv(teks)})
        job = ImportJob.objects.get()
        response = self.client.get(reverse("bulkimport:preview", args=[job.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total"], 2)
        self.assertEqual(response.context["error_count"], 1)
        self.assertEqual(response.context["new_count"], 1)

    def _kerja(self, teks):
        headers, rows = importer.read_rows(fail_csv(teks))
        return ImportJob.objects.create(user=self.hr, target="employees", filename="data.csv",
                                        headers_json=json.dumps(headers), rows_json=json.dumps(rows))

    def test_jalankan_import_simpan_pekerja(self):
        self.client.force_login(self.hr)
        job = self._kerja(CSV_PEKERJA)
        response = self.client.post(reverse("bulkimport:run", args=[job.pk]))
        self.assertRedirects(response, reverse("bulkimport:index"))
        job.refresh_from_db()
        self.assertEqual(job.status, "committed")
        self.assertIn("1 baharu", job.summary)
        self.assertTrue(Employee.objects.filter(emp_no="BULK-1").exists())

    def test_import_dibatalkan_bila_ada_ralat(self):
        self.client.force_login(self.hr)
        job = self._kerja("emp_no,first_name,last_name,email,job_title,hire_date\nBULK-3,Siti,Aminah,bukan-emel,Kerani,2021-01-01\n")
        response = self.client.post(reverse("bulkimport:run", args=[job.pk]))
        self.assertRedirects(response, reverse("bulkimport:preview", args=[job.pk]))
        job.refresh_from_db()
        self.assertEqual(job.status, "previewed")
        self.assertEqual(Employee.objects.count(), 0)

    def test_kerja_selesai_tidak_dijalankan_lagi(self):
        self.client.force_login(self.hr)
        job = self._kerja(CSV_PEKERJA)
        self.client.post(reverse("bulkimport:run", args=[job.pk]))
        response = self.client.post(reverse("bulkimport:run", args=[job.pk]))
        self.assertRedirects(response, reverse("bulkimport:preview", args=[job.pk]))
        self.assertEqual(Employee.objects.count(), 1)

    def test_get_tidak_menjalankan_import(self):
        self.client.force_login(self.hr)
        job = self._kerja(CSV_PEKERJA)
        self.client.get(reverse("bulkimport:run", args=[job.pk]))
        self.assertEqual(Employee.objects.count(), 0)

    def test_sasaran_tidak_sah_kembali_ke_senarai(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse("bulkimport:guide", args=["tiada"]))
        self.assertRedirects(response, reverse("bulkimport:index"))
