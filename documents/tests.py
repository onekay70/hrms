"""Ujian dokumen pekerja: muat naik, versi, akses, tandatangan dan pematuhan."""

import hashlib
import shutil
import tempfile
from datetime import date, timedelta
from decimal import Decimal as D

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import Employee
from ess.models import EmployeeProfile
from .models import (DocumentCategory, DocumentSignature, DocumentVersion,
                     EmployeeDocument, JobDocumentRequirement)

MEDIA_UJIAN = tempfile.mkdtemp()
HARI_INI = date.today()


def fail_dokumen(nama="surat.pdf", isi=b"%PDF-1.4 dokumen ujian"):
    return SimpleUploadedFile(nama, isi, content_type="application/pdf")


def buat_pekerja(emp_no="DOK-1", nama="Siti", jawatan="Kerani", **ubah):
    data = dict(emp_no=emp_no, first_name=nama, last_name="Aminah", email=f"{emp_no.lower()}@contoh.my",
                job_title=jawatan, hire_date=date(2021, 1, 1), basic_salary=D("3000"))
    data.update(ubah)
    return Employee.objects.create(**data)


def buat_dokumen(employee, category=None, tajuk="Surat Tawaran", **ubah):
    category = category or DocumentCategory.objects.create(name=f"Kat-{tajuk}")
    data = dict(employee=employee, category=category, title=tajuk, file=fail_dokumen())
    data.update(ubah)
    return EmployeeDocument.objects.create(**data)


@override_settings(MEDIA_ROOT=MEDIA_UJIAN)
class AsasDokumenTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_UJIAN, ignore_errors=True)

    def setUp(self):
        self.hr = User.objects.create_superuser(username="hr", email="hr@contoh.my", password="rahsia123")
        self.pekerja = buat_pekerja()
        self.user_pekerja = User.objects.create_user(username="siti", password="rahsia123")
        EmployeeProfile.objects.create(user=self.user_pekerja, employee=self.pekerja)
        self.lain = buat_pekerja(emp_no="DOK-2", nama="Ali")
        self.user_lain = User.objects.create_user(username="ali", password="rahsia123")
        EmployeeProfile.objects.create(user=self.user_lain, employee=self.lain)


class AksesSenaraiTests(AsasDokumenTests):
    def test_tanpa_log_masuk_dihantar_ke_login(self):
        response = self.client.get(reverse("documents:document_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])

    def test_bukan_hr_dihantar_ke_portal(self):
        self.client.force_login(self.user_pekerja)
        for nama in ("document_list", "compliance_list", "expiring_documents"):
            response = self.client.get(reverse(f"documents:{nama}"))
            self.assertEqual(response.status_code, 302, nama)
            self.assertEqual(response["Location"], "/ess/", nama)

    def test_hr_boleh_buka_senarai(self):
        buat_dokumen(self.pekerja, tajuk="Surat Tawaran")
        self.client.force_login(self.hr)
        response = self.client.get(reverse("documents:document_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Surat Tawaran")

    def test_tapis_carian_mengikut_tajuk(self):
        buat_dokumen(self.pekerja, tajuk="Surat Tawaran")
        buat_dokumen(self.pekerja, tajuk="Pasport")
        self.client.force_login(self.hr)
        response = self.client.get(reverse("documents:document_list") + "?q=pasport")
        tajuk = [d.title for d in response.context["docs"]]
        self.assertEqual(tajuk, ["Pasport"])

    def test_tapis_status_luput(self):
        lama = buat_dokumen(self.pekerja, tajuk="Lama", expiry_date=HARI_INI - timedelta(days=1))
        hampir = buat_dokumen(self.pekerja, tajuk="Hampir", expiry_date=HARI_INI + timedelta(days=10))
        sah = buat_dokumen(self.pekerja, tajuk="Sah", expiry_date=HARI_INI + timedelta(days=200))
        self.client.force_login(self.hr)
        for status, dijangka in (("expired", lama), ("expiring", hampir), ("valid", sah)):
            response = self.client.get(reverse("documents:document_list") + f"?status={status}")
            self.assertEqual([d.pk for d in response.context["docs"]], [dijangka.pk], status)

    def test_halaman_luput_hanya_60_hari(self):
        buat_dokumen(self.pekerja, tajuk="Hampir", expiry_date=HARI_INI + timedelta(days=10))
        buat_dokumen(self.pekerja, tajuk="Jauh", expiry_date=HARI_INI + timedelta(days=200))
        self.client.force_login(self.hr)
        response = self.client.get(reverse("documents:expiring_documents"))
        self.assertEqual([d.title for d in response.context["docs"]], ["Hampir"])


class MuatNaikDokumenTests(AsasDokumenTests):
    def setUp(self):
        super().setUp()
        self.klien = self.client
        self.klien.force_login(self.hr)

    def _borang(self, **ubah):
        kategori = DocumentCategory.objects.create(name="Kontrak")
        data = {"employee": self.pekerja.pk, "category": kategori.pk, "title": "Kontrak Kerja",
                "issue_date": "2026-01-01", "expiry_date": "2027-01-01", "file": fail_dokumen()}
        data.update(ubah)
        return data

    def test_muat_naik_cipta_dokumen_dan_versi_satu(self):
        response = self.klien.post(reverse("documents:document_add"), self._borang())
        self.assertRedirects(response, reverse("documents:document_list"))
        doc = EmployeeDocument.objects.get()
        self.assertEqual(doc.version, 1)
        self.assertEqual(doc.uploaded_by, self.hr)
        self.assertEqual(DocumentVersion.objects.get().version_number, 1)

    def test_kategori_perlu_luput_tanpa_tarikh_ditolak(self):
        kategori = DocumentCategory.objects.create(name="Pasport", requires_expiry=True)
        borang = self._borang(category=kategori.pk)
        del borang["expiry_date"]
        response = self.klien.post(reverse("documents:document_add"), borang)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(EmployeeDocument.objects.exists())
        self.assertIn("expiry_date", response.context["form"].errors)

    def test_luput_lebih_awal_dari_tarikh_keluar_ditolak(self):
        borang = self._borang(issue_date="2026-05-01", expiry_date="2026-01-01")
        response = self.klien.post(reverse("documents:document_add"), borang)
        self.assertEqual(response.status_code, 200)
        self.assertIn("expiry_date", response.context["form"].errors)

    def test_edit_tanpa_fail_baharu_tidak_tambah_versi(self):
        doc = buat_dokumen(self.pekerja, version=1)
        response = self.klien.post(reverse("documents:document_edit", args=[doc.pk]),
                                   {"employee": self.pekerja.pk, "category": doc.category.pk,
                                    "title": "Tajuk Baru"})
        self.assertRedirects(response, reverse("documents:document_list"))
        doc.refresh_from_db()
        self.assertEqual(doc.version, 1)
        self.assertEqual(doc.title, "Tajuk Baru")
        self.assertFalse(DocumentVersion.objects.exists())

    def test_edit_dengan_fail_baharu_tambah_versi(self):
        doc = buat_dokumen(self.pekerja, version=1)
        response = self.klien.post(reverse("documents:document_edit", args=[doc.pk]),
                                   {"employee": self.pekerja.pk, "category": doc.category.pk,
                                    "title": doc.title, "file": fail_dokumen("baru.pdf")})
        self.assertRedirects(response, reverse("documents:document_list"))
        doc.refresh_from_db()
        self.assertEqual(doc.version, 2)
        self.assertEqual([v.version_number for v in doc.versions.all()], [2])

    def test_versi_baharu_kemas_kini_dokumen_induk(self):
        doc = buat_dokumen(self.pekerja, version=1)
        response = self.klien.post(reverse("documents:document_new_version", args=[doc.pk]),
                                   {"file": fail_dokumen("v2.pdf"), "expiry_date": "2028-03-01"})
        self.assertRedirects(response, reverse("documents:document_history", args=[doc.pk]))
        doc.refresh_from_db()
        self.assertEqual(doc.version, 2)
        self.assertEqual(doc.expiry_date, date(2028, 3, 1))
        self.assertEqual(doc.versions.count(), 1)

    def test_padam_dokumen_buang_rekod(self):
        doc = buat_dokumen(self.pekerja)
        response = self.klien.post(reverse("documents:document_delete", args=[doc.pk]))
        self.assertRedirects(response, reverse("documents:document_list"))
        self.assertFalse(EmployeeDocument.objects.exists())


class DokumenSendiriTests(AsasDokumenTests):
    def test_senarai_saya_sembunyi_dokumen_sulit(self):
        buat_dokumen(self.pekerja, tajuk="Biasa")
        buat_dokumen(self.pekerja, tajuk="Sulit", is_confidential=True)
        self.client.force_login(self.user_pekerja)
        response = self.client.get(reverse("documents:my_documents"))
        self.assertEqual([d.title for d in response.context["docs"]], ["Biasa"])

    def test_senarai_saya_tidak_ambil_dokumen_pekerja_lain(self):
        buat_dokumen(self.lain, tajuk="Pekerja Lain")
        self.client.force_login(self.user_pekerja)
        response = self.client.get(reverse("documents:my_documents"))
        self.assertEqual(list(response.context["docs"]), [])

    def test_pengguna_tanpa_pautan_nampak_halaman_khas(self):
        user = User.objects.create_user(username="tiada", password="rahsia123")
        self.client.force_login(user)
        response = self.client.get(reverse("documents:my_documents"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "documents/not_linked.html")

    def test_muat_turun_sendiri_dibenarkan(self):
        doc = buat_dokumen(self.pekerja)
        self.client.force_login(self.user_pekerja)
        response = self.client.get(reverse("documents:document_download", args=[doc.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response["Content-Disposition"])

    def test_muat_turun_pekerja_lain_ditolak(self):
        doc = buat_dokumen(self.lain)
        self.client.force_login(self.user_pekerja)
        response = self.client.get(reverse("documents:document_download", args=[doc.pk]))
        self.assertEqual(response.status_code, 403)

    def test_muat_turun_dokumen_sulit_sendiri_ditolak(self):
        doc = buat_dokumen(self.pekerja, is_confidential=True)
        self.client.force_login(self.user_pekerja)
        response = self.client.get(reverse("documents:document_download", args=[doc.pk]))
        self.assertEqual(response.status_code, 403)

    def test_hr_boleh_muat_turun_dokumen_sesiapa(self):
        doc = buat_dokumen(self.lain, is_confidential=True)
        self.client.force_login(self.hr)
        response = self.client.get(reverse("documents:document_download", args=[doc.pk]))
        self.assertEqual(response.status_code, 200)

    def test_muat_turun_versi_lama_ikut_akses_dokumen(self):
        doc = buat_dokumen(self.lain)
        version = DocumentVersion.objects.create(document=doc, version_number=1, file=fail_dokumen())
        self.client.force_login(self.user_pekerja)
        response = self.client.get(reverse("documents:version_download", args=[version.pk]))
        self.assertEqual(response.status_code, 403)


class TandatanganDokumenTests(AsasDokumenTests):
    def test_dokumen_tanpa_tandatangan_tidak_boleh_ditandatangani(self):
        doc = buat_dokumen(self.pekerja, requires_signature=False)
        self.client.force_login(self.user_pekerja)
        response = self.client.get(reverse("documents:document_sign", args=[doc.pk]))
        self.assertRedirects(response, reverse("documents:my_documents"))

    def test_tandatangan_simpan_hash_fail_dan_versi(self):
        doc = buat_dokumen(self.pekerja, requires_signature=True, version=1)
        self.client.force_login(self.user_pekerja)
        response = self.client.post(reverse("documents:document_sign", args=[doc.pk]),
                                    {"signed_name": "Siti Aminah", "consent": "1"})
        self.assertRedirects(response, reverse("documents:my_documents"))
        sig = DocumentSignature.objects.get()
        self.assertEqual(sig.version_number, 1)
        self.assertEqual(sig.signed_name, "Siti Aminah")
        self.assertEqual(len(sig.file_hash), 64)
        with doc.file.open("rb") as fh:
            self.assertEqual(sig.file_hash, hashlib.sha256(fh.read()).hexdigest())
        self.assertTrue(doc.is_signed)

    def test_tanpa_nama_atau_persetujuan_tidak_simpan(self):
        doc = buat_dokumen(self.pekerja, requires_signature=True)
        self.client.force_login(self.user_pekerja)
        response = self.client.post(reverse("documents:document_sign", args=[doc.pk]), {"signed_name": ""})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(DocumentSignature.objects.exists())

    def test_pekerja_lain_tidak_boleh_tandatangan(self):
        doc = buat_dokumen(self.lain, requires_signature=True)
        self.client.force_login(self.user_pekerja)
        response = self.client.post(reverse("documents:document_sign", args=[doc.pk]),
                                    {"signed_name": "Siti", "consent": "1"})
        self.assertEqual(response.status_code, 403)

    def test_dokumen_sulit_tidak_boleh_ditandatangani_pekerja(self):
        doc = buat_dokumen(self.pekerja, requires_signature=True, is_confidential=True)
        self.client.force_login(self.user_pekerja)
        response = self.client.post(reverse("documents:document_sign", args=[doc.pk]),
                                    {"signed_name": "Siti", "consent": "1"})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(DocumentSignature.objects.exists())

    def test_versi_baharu_perlu_tandatangan_semula(self):
        doc = buat_dokumen(self.pekerja, requires_signature=True, version=1)
        DocumentSignature.objects.create(document=doc, employee=self.pekerja, version_number=1, signed_name="Siti")
        self.assertTrue(doc.is_signed)
        doc.version = 2
        doc.save()
        self.assertFalse(doc.is_signed)


class DokumenWajibDanPematuhanTests(AsasDokumenTests):
    def setUp(self):
        super().setUp()
        self.kategori = DocumentCategory.objects.create(name="Lesen Memandu")
        self.requirement = JobDocumentRequirement.objects.create(job_title="Kerani", category=self.kategori)
        self.client.force_login(self.hr)

    def test_senarai_dokumen_wajib_cipta(self):
        response = self.client.post(reverse("documents:requirement_add"),
                                    {"job_title": "Pemandu", "category": self.kategori.pk, "is_mandatory": "on"})
        self.assertRedirects(response, reverse("documents:requirement_list"))
        self.assertTrue(JobDocumentRequirement.objects.filter(job_title="Pemandu").exists())

    def test_dokumen_wajib_padam(self):
        response = self.client.post(reverse("documents:requirement_delete", args=[self.requirement.pk]))
        self.assertRedirects(response, reverse("documents:requirement_list"))
        self.assertFalse(JobDocumentRequirement.objects.exists())

    def _status_pekerja(self):
        rows = self.client.get(reverse("documents:compliance_list")).context["rows"]
        baris = [r for r in rows if r["employee"] == self.pekerja]
        return [i["status"] for i in baris[0]["items"]]

    def test_pematuhan_status_hilang_luput_dan_sah(self):
        self.assertEqual(self._status_pekerja(), ["missing"])

        buat_dokumen(self.pekerja, category=self.kategori, expiry_date=HARI_INI - timedelta(days=5))
        self.assertEqual(self._status_pekerja(), ["expired"])

        EmployeeDocument.objects.all().delete()
        buat_dokumen(self.pekerja, category=self.kategori, expiry_date=HARI_INI + timedelta(days=30))
        self.assertEqual(self._status_pekerja(), ["valid"])

    def test_pekerja_tiada_dokumen_wajib_tidak_disenaraikan(self):
        Employee.objects.update(job_title="Pemandu")
        pematuhan = self.client.get(reverse("documents:compliance_list")).context["rows"]
        self.assertEqual(pematuhan, [])
