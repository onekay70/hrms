"""Ujian penilaian prestasi: kitaran, kriteria, aliran skor kendiri->manager->HR."""

from datetime import date
from decimal import Decimal as D

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from core.models import Department, Employee
from ess.models import EmployeeProfile
from governance.models import DepartmentManager
from .forms import CycleForm
from .models import Appraisal, AppraisalCriterion, AppraisalCycle, AppraisalScore, rating_for
from .views import parse_score


def buat_pekerja(emp_no="APR-1", nama="Siti", jabatan=None, **ubah):
    data = dict(emp_no=emp_no, first_name=nama, last_name="Aminah",
                email=f"{emp_no.lower()}@contoh.my", job_title="Kerani",
                hire_date=date(2021, 1, 1), basic_salary=D("3000"), department=jabatan)
    data.update(ubah)
    return Employee.objects.create(**data)


def buat_kitaran(nama="2026", **ubah):
    data = dict(name=nama, start_date=date(2026, 1, 1), end_date=date(2026, 12, 31))
    data.update(ubah)
    return AppraisalCycle.objects.create(**data)


def buat_kriteria(nama="Kualiti", berat="50", aktif=True, susunan=1):
    return AppraisalCriterion.objects.create(
        name=nama, category="competency", weight=D(berat), active=aktif, order=susunan)


def buat_penilaian(kitaran, pekerja, status="self_review"):
    return Appraisal.objects.create(cycle=kitaran, employee=pekerja, status=status)


def kosongkan_data_seed():
    # Migrasi cipta 6 kriteria aktif. Padam supaya kiraan ujian tepat.
    AppraisalCriterion.objects.all().delete()


class AsasPenilaianTests(TestCase):
    def setUp(self):
        kosongkan_data_seed()
        self.hr = User.objects.create_superuser(username="hr", email="hr@contoh.my", password="rahsia123")
        self.jabatan = Department.objects.create(name="Operasi")
        self.pekerja = buat_pekerja(jabatan=self.jabatan)
        self.user_pekerja = User.objects.create_user(username="siti", password="rahsia123")
        EmployeeProfile.objects.create(user=self.user_pekerja, employee=self.pekerja)
        self.lain = buat_pekerja(emp_no="APR-2", nama="Ali", jabatan=self.jabatan)
        self.user_lain = User.objects.create_user(username="ali", password="rahsia123")
        EmployeeProfile.objects.create(user=self.user_lain, employee=self.lain)
        self.user_manager = User.objects.create_user(username="manager", password="rahsia123")
        grupo, _ = Group.objects.get_or_create(name="Manager")
        self.user_manager.groups.add(grupo)
        DepartmentManager.objects.create(department=self.jabatan, manager=self.user_manager)
        self.kitaran = buat_kitaran()


class RatingSkorTests(TestCase):
    def test_skor_tertinggi_cemerlang(self):
        self.assertEqual(rating_for(D("4.5")), "Cemerlang")
        self.assertEqual(rating_for(D("5")), "Cemerlang")

    def test_sempadan_melebihi_jangkaan(self):
        self.assertEqual(rating_for(D("3.5")), "Melebihi Jangkaan")
        self.assertEqual(rating_for(D("3.49")), "Memenuhi Jangkaan")

    def test_sempadan_memenuhi_jangkaan(self):
        self.assertEqual(rating_for(D("2.5")), "Memenuhi Jangkaan")
        self.assertEqual(rating_for(D("2.49")), "Perlu Penambahbaikan")

    def test_skor_rendah_tidak_memuaskan(self):
        self.assertEqual(rating_for(D("1.5")), "Perlu Penambahbaikan")
        self.assertEqual(rating_for(D("1.49")), "Tidak Memuaskan")
        self.assertEqual(rating_for(D("0")), "Tidak Memuaskan")

    def test_skor_kosong_tiada_rating(self):
        self.assertEqual(rating_for(None), "")

    def test_parse_skor_hanya_terima_1_hingga_5(self):
        self.assertEqual(parse_score("1"), 1)
        self.assertEqual(parse_score("5"), 5)
        self.assertIsNone(parse_score("0"))
        self.assertIsNone(parse_score("6"))
        self.assertIsNone(parse_score("x"))
        self.assertIsNone(parse_score(""))
        self.assertIsNone(parse_score(None))


class SkorKeseluruhanTests(AsasPenilaianTests):
    def test_skor_dikira_mengikut_berat_kriteria(self):
        penilaian = buat_penilaian(self.kitaran, self.pekerja)
        AppraisalScore.objects.create(appraisal=penilaian, criterion_name="A", weight=D("30"), manager_score=5)
        AppraisalScore.objects.create(appraisal=penilaian, criterion_name="B", weight=D("10"), manager_score=1)
        # (30*5 + 10*1) / 40 = 4.00
        self.assertEqual(penilaian.compute_score(), D("4.00"))

    def test_kriteria_tanpa_skor_manager_diabaikan(self):
        penilaian = buat_penilaian(self.kitaran, self.pekerja)
        AppraisalScore.objects.create(appraisal=penilaian, criterion_name="A", weight=D("10"), manager_score=4)
        AppraisalScore.objects.create(appraisal=penilaian, criterion_name="B", weight=D("10"), self_score=5)
        self.assertEqual(penilaian.compute_score(), D("4.00"))

    def test_tiada_skor_manager_pulang_none(self):
        penilaian = buat_penilaian(self.kitaran, self.pekerja)
        AppraisalScore.objects.create(appraisal=penilaian, criterion_name="A", weight=D("10"), self_score=3)
        self.assertIsNone(penilaian.compute_score())


class BorangKitaranTests(TestCase):
    def test_tarikh_tamat_sebelum_mula_ditolak(self):
        form = CycleForm(data={"name": "Salah", "start_date": "2026-12-31", "end_date": "2026-01-01"})
        self.assertFalse(form.is_valid())
        self.assertIn("Tarikh tamat tidak boleh lebih awal", str(form.errors))

    def test_tarikh_sah_lulus_dan_tamat_sama_hari_dibenarkan(self):
        form = CycleForm(data={"name": "2026", "start_date": "2026-01-01", "end_date": "2026-01-01"})
        self.assertTrue(form.is_valid(), form.errors)


class AksesKitaranTests(AsasPenilaianTests):
    def test_tanpa_log_masuk_dihantar_ke_login(self):
        response = self.client.get(reverse("appraisals:cycle_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])

    def test_bukan_hr_tidak_boleh_lihat_senarai_kitaran(self):
        for user in (self.user_pekerja, self.user_manager):
            self.client.force_login(user)
            response = self.client.get(reverse("appraisals:cycle_list"))
            # Middleware RBAC hantar bukan-HR ke portal; view sendiri balas 403.
            self.assertIn(response.status_code, (302, 403))
            if response.status_code == 302:
                self.assertEqual(response["Location"], "/ess/")

    def test_hr_tambah_kriteria(self):
        self.client.force_login(self.hr)
        response = self.client.post(reverse("appraisals:criteria_list"), {
            "name": "Kerja Berpasukan", "description": "Bekerjasama", "category": "values",
            "weight": "20", "order": "2", "active": "on",
        })
        self.assertRedirects(response, reverse("appraisals:criteria_list"))
        kriteria = AppraisalCriterion.objects.get()
        self.assertEqual(kriteria.name, "Kerja Berpasukan")
        self.assertEqual(kriteria.weight, D("20"))

    def test_hr_padam_kriteria(self):
        kriteria = buat_kriteria()
        self.client.force_login(self.hr)
        self.client.post(reverse("appraisals:criterion_delete", args=[kriteria.pk]))
        self.assertEqual(AppraisalCriterion.objects.count(), 0)

    def test_hr_cipta_kitaran(self):
        self.client.force_login(self.hr)
        response = self.client.post(reverse("appraisals:cycle_list"), {
            "name": "2027", "start_date": "2027-01-01", "end_date": "2027-12-31",
            "self_review_deadline": "", "manager_review_deadline": "", "description": "",
        })
        self.assertRedirects(response, reverse("appraisals:cycle_detail", args=[AppraisalCycle.objects.get(name="2027").pk]))
        self.assertEqual(AppraisalCycle.objects.get(name="2027").status, "draft")

    def test_kitaran_dengan_tarikh_salah_tidak_dicipta(self):
        self.client.force_login(self.hr)
        self.client.post(reverse("appraisals:cycle_list"), {
            "name": "Salah", "start_date": "2027-12-31", "end_date": "2027-01-01",
            "self_review_deadline": "", "manager_review_deadline": "", "description": "",
        })
        self.assertFalse(AppraisalCycle.objects.filter(name="Salah").exists())


class BukaKitaranTests(AsasPenilaianTests):
    def setUp(self):
        super().setUp()
        self.k1 = buat_kriteria("Kualiti", "50", susunan=1)
        self.k2 = buat_kriteria("Kelajuan", "50", susunan=2)

    def test_buka_jana_penilaian_dan_skor_untuk_pekerja_aktif(self):
        buat_pekerja(emp_no="APR-9", nama="StafBaharu", hire_date=date(2027, 6, 1))
        berhenti = buat_pekerja(emp_no="APR-8", nama="SudahBerhenti", status="resigned")
        self.client.force_login(self.hr)
        response = self.client.post(reverse("appraisals:cycle_open", args=[self.kitaran.pk]))
        self.assertRedirects(response, reverse("appraisals:cycle_detail", args=[self.kitaran.pk]))
        self.kitaran.refresh_from_db()
        self.assertEqual(self.kitaran.status, "open")
        self.assertEqual(Appraisal.objects.filter(cycle=self.kitaran).count(), 2)
        self.assertFalse(Appraisal.objects.filter(employee=berhenti).exists())
        penilaian = Appraisal.objects.get(employee=self.pekerja)
        self.assertEqual(penilaian.scores.count(), 2)
        self.assertEqual(penilaian.scores.first().criterion_name, "Kualiti")
        self.assertEqual(penilaian.status, "self_review")

    def test_buka_kali_kedua_tidak_jana_duplikat(self):
        self.client.force_login(self.hr)
        self.client.post(reverse("appraisals:cycle_open", args=[self.kitaran.pk]))
        self.client.post(reverse("appraisals:cycle_open", args=[self.kitaran.pk]))
        self.assertEqual(Appraisal.objects.filter(cycle=self.kitaran).count(), 2)
        self.assertEqual(AppraisalScore.objects.count(), 4)

    def test_buka_tanpa_kriteria_aktif_gagal(self):
        # setUp kelas ini tambah kriteria aktif; padam semua dahulu.
        kosongkan_data_seed()
        buat_kriteria("TidakAktif", "10", aktif=False)
        self.client.force_login(self.hr)
        self.client.post(reverse("appraisals:cycle_open", args=[self.kitaran.pk]))
        self.kitaran.refresh_from_db()
        self.assertEqual(self.kitaran.status, "draft")
        self.assertEqual(Appraisal.objects.count(), 0)

    def test_buka_hanya_untuk_hr(self):
        self.client.force_login(self.user_pekerja)
        self.client.post(reverse("appraisals:cycle_open", args=[self.kitaran.pk]))
        self.kitaran.refresh_from_db()
        self.assertEqual(self.kitaran.status, "draft")

    def test_tutup_kitaran(self):
        self.client.force_login(self.hr)
        self.client.post(reverse("appraisals:cycle_open", args=[self.kitaran.pk]))
        response = self.client.post(reverse("appraisals:cycle_close", args=[self.kitaran.pk]))
        self.assertRedirects(response, reverse("appraisals:cycle_detail", args=[self.kitaran.pk]))
        self.kitaran.refresh_from_db()
        self.assertEqual(self.kitaran.status, "closed")


class AliranPenilaianTests(AsasPenilaianTests):
    def setUp(self):
        super().setUp()
        buat_kriteria("Kualiti", "60", susunan=1)
        buat_kriteria("Kelajuan", "40", susunan=2)
        self.client.force_login(self.hr)
        self.client.post(reverse("appraisals:cycle_open", args=[self.kitaran.pk]))
        self.penilaian = Appraisal.objects.get(employee=self.pekerja)
        self.skor = list(self.penilaian.scores.order_by("order"))

    def _pos(self, user, data):
        self.client.force_login(user)
        return self.client.post(reverse("appraisals:appraisal_open", args=[self.penilaian.pk]), data)

    def test_kendiri_simpan_draf_tidak_tukar_status(self):
        self._pos(self.user_pekerja, {"action": "save", f"self_{self.skor[0].pk}": "4", f"self_{self.skor[1].pk}": "3"})
        self.penilaian.refresh_from_db()
        self.assertEqual(self.penilaian.status, "self_review")
        self.assertIsNone(self.penilaian.self_submitted_at)
        self.skor[0].refresh_from_db()
        self.assertEqual(self.skor[0].self_score, 4)

    def test_kendiri_hantar_semua_skor_tukar_status(self):
        self._pos(self.user_pekerja, {"action": "submit", f"self_{self.skor[0].pk}": "5", f"self_{self.skor[1].pk}": "4"})
        self.penilaian.refresh_from_db()
        self.assertEqual(self.penilaian.status, "manager_review")
        self.assertIsNotNone(self.penilaian.self_submitted_at)

    def test_kendiri_hantar_tidak_lengkap_ditolak_tanpa_simpan(self):
        self._pos(self.user_pekerja, {"action": "submit", f"self_{self.skor[0].pk}": "5"})
        self.penilaian.refresh_from_db()
        self.assertEqual(self.penilaian.status, "self_review")
        self.skor[0].refresh_from_db()
        self.assertIsNone(self.skor[0].self_score)

    def test_skor_luar_julat_1_hingga_5_ditolak(self):
        for skor in ("0", "6"):
            self._pos(self.user_pekerja, {"action": "save", f"self_{self.skor[0].pk}": skor})
        self.skor[0].refresh_from_db()
        self.assertIsNone(self.skor[0].self_score)

    def test_manager_hantar_kira_skor_keseluruhan_dan_rating(self):
        self._pos(self.user_pekerja, {"action": "submit", f"self_{self.skor[0].pk}": "5", f"self_{self.skor[1].pk}": "5"})
        self._pos(self.user_manager, {"action": "submit", f"mgr_{self.skor[0].pk}": "5", f"mgr_{self.skor[1].pk}": "2"})
        self.penilaian.refresh_from_db()
        # (60*5 + 40*2) / 100 = 3.80
        self.assertEqual(self.penilaian.status, "hr_review")
        self.assertEqual(self.penilaian.overall_score, D("3.80"))
        self.assertEqual(self.penilaian.rating, "Melebihi Jangkaan")
        self.assertEqual(self.penilaian.manager_reviewer, self.user_manager)
        self.assertIsNotNone(self.penilaian.manager_submitted_at)

    def test_manager_bukan_jabatan_sendiri_tiada_akses(self):
        self._pos(self.user_pekerja, {"action": "submit", f"self_{self.skor[0].pk}": "5", f"self_{self.skor[1].pk}": "5"})
        jabatan_lain = Department.objects.create(name="Lain")
        user_jabatan_lain = User.objects.create_user(username="bosslain", password="rahsia123")
        DepartmentManager.objects.create(department=jabatan_lain, manager=user_jabatan_lain)
        response = self._pos(user_jabatan_lain, {"action": "submit", f"mgr_{self.skor[0].pk}": "1", f"mgr_{self.skor[1].pk}": "1"})
        self.assertEqual(response.status_code, 403)
        self.penilaian.refresh_from_db()
        self.assertEqual(self.penilaian.status, "manager_review")

    def test_pekerja_lain_tiada_akses_kepada_penilaian(self):
        response = self._pos(self.user_lain, {"action": "save"})
        self.assertEqual(response.status_code, 403)
        response = self.client.get(reverse("appraisals:appraisal_open", args=[self.penilaian.pk]))
        self.assertEqual(response.status_code, 403)

    def test_hr_kembalikan_kepada_manager(self):
        self._pos(self.user_pekerja, {"action": "submit", f"self_{self.skor[0].pk}": "5", f"self_{self.skor[1].pk}": "5"})
        self._pos(self.user_manager, {"action": "submit", f"mgr_{self.skor[0].pk}": "4", f"mgr_{self.skor[1].pk}": "4"})
        self._pos(self.hr, {"action": "return", "hr_comment": "Semak semula"})
        self.penilaian.refresh_from_db()
        self.assertEqual(self.penilaian.status, "manager_review")
        self.assertEqual(self.penilaian.hr_comment, "Semak semula")

    def test_hr_muktamadkan_dengan_cadangan(self):
        self._pos(self.user_pekerja, {"action": "submit", f"self_{self.skor[0].pk}": "5", f"self_{self.skor[1].pk}": "5"})
        self._pos(self.user_manager, {"action": "submit", f"mgr_{self.skor[0].pk}": "5", f"mgr_{self.skor[1].pk}": "5"})
        self._pos(self.hr, {"action": "finalize", "hr_comment": "Bagus", "recommendation": "bonus"})
        self.penilaian.refresh_from_db()
        self.assertEqual(self.penilaian.status, "completed")
        self.assertEqual(self.penilaian.recommendation, "bonus")
        self.assertEqual(self.penilaian.rating, "Cemerlang")
        self.assertIsNotNone(self.penilaian.completed_at)

    def test_hr_cadangan_tidak_sah_jadi_tiada(self):
        self._pos(self.user_pekerja, {"action": "submit", f"self_{self.skor[0].pk}": "5", f"self_{self.skor[1].pk}": "5"})
        self._pos(self.user_manager, {"action": "submit", f"mgr_{self.skor[0].pk}": "4", f"mgr_{self.skor[1].pk}": "4"})
        self._pos(self.hr, {"action": "finalize", "recommendation": "tidakwujud"})
        self.penilaian.refresh_from_db()
        self.assertEqual(self.penilaian.recommendation, "none")

    def test_pekerja_sahkan_penerimaan_selepas_selesai(self):
        self._pos(self.user_pekerja, {"action": "submit", f"self_{self.skor[0].pk}": "5", f"self_{self.skor[1].pk}": "5"})
        self._pos(self.user_manager, {"action": "submit", f"mgr_{self.skor[0].pk}": "5", f"mgr_{self.skor[1].pk}": "5"})
        self._pos(self.hr, {"action": "finalize"})
        self._pos(self.user_pekerja, {"action": "acknowledge"})
        self.penilaian.refresh_from_db()
        self.assertIsNotNone(self.penilaian.acknowledged_at)

    def test_pos_tidak_diterima_apabila_kitaran_ditutup(self):
        self.client.force_login(self.hr)
        self.client.post(reverse("appraisals:cycle_close", args=[self.kitaran.pk]))
        self._pos(self.user_pekerja, {"action": "submit", f"self_{self.skor[0].pk}": "5", f"self_{self.skor[1].pk}": "5"})
        self.penilaian.refresh_from_db()
        self.assertEqual(self.penilaian.status, "self_review")


class PaparanSendiriTests(AsasPenilaianTests):
    def test_my_hanya_tunjuk_penilaian_sendiri_yang_dibuka_atau_ditutup(self):
        self.kitaran.status = "open"
        self.kitaran.save()
        buat_penilaian(self.kitaran, self.pekerja)
        buat_penilaian(self.kitaran, self.lain)
        kitaran_draf = buat_kitaran("Draf2027")
        buat_penilaian(kitaran_draf, self.pekerja)
        self.client.force_login(self.user_pekerja)
        response = self.client.get(reverse("appraisals:my_appraisals"))
        self.assertEqual(response.status_code, 200)
        items = list(response.context["appraisals"])
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].employee, self.pekerja)

    def test_my_tanpa_profil_tunjuk_belum_dipautkan(self):
        user_tiada_profil = User.objects.create_user(username="tiadaprofil", password="rahsia123")
        self.client.force_login(user_tiada_profil)
        response = self.client.get(reverse("appraisals:my_appraisals"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "belum dipautkan")

    def test_team_hanya_tunjuk_jabatan_manager_dalam_kitaran_buka(self):
        self.kitaran.status = "open"
        self.kitaran.save()
        buat_penilaian(self.kitaran, self.pekerja)
        jabatan_lain = Department.objects.create(name="JabatanLain")
        pekerja_lain_jab = buat_pekerja(emp_no="APR-7", nama="Jauh", jabatan=jabatan_lain)
        buat_penilaian(self.kitaran, pekerja_lain_jab)
        draf = buat_kitaran("DrafTeam")
        buat_penilaian(draf, self.pekerja)
        self.client.force_login(self.user_manager)
        response = self.client.get(reverse("appraisals:team_appraisals"))
        self.assertEqual(response.status_code, 200)
        items = list(response.context["appraisals"])
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].employee, self.pekerja)

    def test_team_manager_tiada_penilaian_tunjuk_kosong(self):
        self.kitaran.status = "open"
        self.kitaran.save()
        self.client.force_login(self.user_manager)
        response = self.client.get(reverse("appraisals:team_appraisals"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(list(response.context["appraisals"])), 0)
