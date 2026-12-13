"""Ujian notifikasi: perkhidmatan notify(), dedupe, e-mel pilihan, view dan isyarat."""

from datetime import date
from decimal import Decimal as D

from django.contrib.auth.models import Group, User
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import Claim, ClaimType, Department, Employee, LeaveRequest
from ess.models import EmployeeProfile
from governance.models import DepartmentManager
from .models import Notification
from .services import notify


def buat_pengguna(username, email="", aktif=True):
    return User.objects.create_user(
        username=username, password="rahsia123",
        email=email or f"{username}@contoh.my", is_active=aktif)


def buat_pekerja(emp_no="NOT-1", nama="Siti", jabatan=None, **ubah):
    data = dict(emp_no=emp_no, first_name=nama, last_name="Aminah",
                email=f"{emp_no.lower()}@contoh.my", job_title="Kerani",
                hire_date=date(2021, 1, 1), basic_salary=D("3000"), department=jabatan)
    data.update(ubah)
    return Employee.objects.create(**data)


class AsasNotifikasiTests(TestCase):
    def setUp(self):
        self.hr = User.objects.create_superuser(
            username="hr", email="hr@contoh.my", password="rahsia123")
        self.pekerja_user = buat_pengguna("siti")
        self.lain_user = buat_pengguna("ali")


class PerkhidmatanNotifyTests(AsasNotifikasiTests):
    def test_cipta_notifikasi_untuk_pengguna(self):
        created = notify([self.pekerja_user], "Tajuk", "Mesej", url="/ess/", kind="info")
        self.assertEqual(created, 1)
        item = Notification.objects.get()
        self.assertEqual(item.user, self.pekerja_user)
        self.assertEqual(item.title, "Tajuk")
        self.assertFalse(item.is_read)

    def test_duplikat_dalam_senarai_dicipta_sekali(self):
        created = notify([self.pekerja_user, self.pekerja_user], "Sekali")
        self.assertEqual(created, 1)
        self.assertEqual(Notification.objects.count(), 1)

    def test_pengguna_tidak_aktif_dilangkau(self):
        tidak_aktif = buat_pengguna("pasif", aktif=False)
        created = notify([tidak_aktif, self.pekerja_user], "Aktif sahaja")
        self.assertEqual(created, 1)
        self.assertFalse(Notification.objects.filter(user=tidak_aktif).exists())

    def test_none_dilangkau(self):
        created = notify([None, self.pekerja_user], "Ada satu")
        self.assertEqual(created, 1)

    def test_dedupe_kunci_sehindari_duplikat(self):
        self.assertEqual(notify([self.pekerja_user], "Satu", dedupe_key="cuti-1"), 1)
        self.assertEqual(notify([self.pekerja_user], "Dua", dedupe_key="cuti-1"), 0)
        self.assertEqual(Notification.objects.count(), 1)
        self.assertEqual(Notification.objects.get().title, "Satu")

    def test_dedupe_hanya_untuk_pengguna_sama(self):
        notify([self.pekerja_user], "Satu", dedupe_key="kunci")
        created = notify([self.lain_user], "Lain", dedupe_key="kunci")
        self.assertEqual(created, 1)

    def test_tanpa_email_tiada_e_mel_dihantar(self):
        with override_settings(NOTIFICATIONS_EMAIL=False):
            notify([self.pekerja_user], "Tanpa e-mel")
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(NOTIFICATIONS_EMAIL=True, DEFAULT_FROM_EMAIL="hrms@contoh.my")
    def test_dengan_email_e_mel_dihantar(self):
        notify([self.pekerja_user], "Ada e-mel", "Isi mesej")
        self.assertEqual(len(mail.outbox), 1)
        mesej = mail.outbox[0]
        self.assertIn("Ada e-mel", mesej.subject)
        self.assertEqual(mesej.to, [self.pekerja_user.email])

    @override_settings(NOTIFICATIONS_EMAIL=True, DEFAULT_FROM_EMAIL="hrms@contoh.my")
    def test_pengguna_tanpa_alamat_tiada_e_mel(self):
        user = User.objects.create_user(username="tiadaemail", password="rahsia123", email="")
        notify([user], "Tanpa alamat")
        self.assertEqual(Notification.objects.filter(user=user).count(), 1)
        self.assertEqual(len(mail.outbox), 0)

    def test_jenis_dan_url_disimpan(self):
        notify([self.pekerja_user], "Kelulusan", url="/ess/", kind="decision")
        item = Notification.objects.get()
        self.assertEqual(item.kind, "decision")
        self.assertEqual(item.url, "/ess/")


class PaparanNotifikasiTests(AsasNotifikasiTests):
    def setUp(self):
        super().setUp()
        Notification.objects.create(user=self.pekerja_user, title="Notifikasi Saya")
        Notification.objects.create(user=self.pekerja_user, title="Sudah Baca", is_read=True)
        Notification.objects.create(user=self.lain_user, title="Notifikasi Orang Lain")

    def test_tanpa_log_masuk_dihantar_ke_login(self):
        response = self.client.get(reverse("notifications:list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])

    def test_senarai_hanya_tunjuk_notifikasi_sendiri(self):
        self.client.force_login(self.pekerja_user)
        response = self.client.get(reverse("notifications:list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Notifikasi Saya")
        self.assertNotContains(response, "Notifikasi Orang Lain")
        self.assertEqual(len(list(response.context["items"])), 2)

    def test_buka_tanda_dibaca_dan_ikut_url(self):
        item = Notification.objects.create(
            user=self.pekerja_user, title="Ikut Pautan", url="/ess/")
        self.client.force_login(self.pekerja_user)
        response = self.client.get(reverse("notifications:open", args=[item.pk]))
        self.assertRedirects(response, "/ess/", fetch_redirect_response=False)
        item.refresh_from_db()
        self.assertTrue(item.is_read)

    def test_buka_tanpa_url_kembali_ke_senarai(self):
        item = Notification.objects.get(user=self.pekerja_user, title="Notifikasi Saya")
        self.client.force_login(self.pekerja_user)
        response = self.client.get(reverse("notifications:open", args=[item.pk]))
        self.assertRedirects(response, reverse("notifications:list"), fetch_redirect_response=False)

    def test_buka_notifikasi_orang_lain_404(self):
        item = Notification.objects.get(title="Notifikasi Orang Lain")
        self.client.force_login(self.pekerja_user)
        response = self.client.get(reverse("notifications:open", args=[item.pk]))
        self.assertEqual(response.status_code, 404)

    def test_tanda_semua_dibaca_hanya_untuk_sendiri(self):
        self.client.force_login(self.pekerja_user)
        response = self.client.post(reverse("notifications:read_all"))
        self.assertRedirects(response, reverse("notifications:list"))
        self.assertEqual(
            Notification.objects.filter(user=self.pekerja_user, is_read=False).count(), 0)
        self.assertTrue(
            Notification.objects.get(title="Notifikasi Orang Lain").is_read is False)

    def test_tanda_semua_dibaca_get_tidak_ubah(self):
        self.client.force_login(self.pekerja_user)
        self.client.get(reverse("notifications:read_all"))
        self.assertEqual(
            Notification.objects.filter(user=self.pekerja_user, is_read=False).count(), 1)


class IsyaratNotifikasiTests(TestCase):
    def setUp(self):
        self.hr = User.objects.create_superuser(
            username="hr", email="hr@contoh.my", password="rahsia123")
        grupo, _ = Group.objects.get_or_create(name="HR Admin")
        self.hr.groups.add(grupo)
        self.jabatan = Department.objects.create(name="Operasi")
        self.manager = buat_pengguna("manager")
        grupo_manager, _ = Group.objects.get_or_create(name="Manager")
        self.manager.groups.add(grupo_manager)
        DepartmentManager.objects.create(department=self.jabatan, manager=self.manager)
        self.pekerja = buat_pekerja(jabatan=self.jabatan)
        self.user_pekerja = buat_pengguna("siti")
        EmployeeProfile.objects.create(user=self.user_pekerja, employee=self.pekerja)

    def test_cuti__pending_notifikasi_manager_dan_hr(self):
        LeaveRequest.objects.create(
            employee=self.pekerja, leave_type="annual",
            start_date=date(2026, 4, 1), end_date=date(2026, 4, 2),
            reason="Rehat", status="pending")
        # Manager jabatan + HR terima notifikasi kelulusan.
        self.assertTrue(Notification.objects.filter(user=self.manager, kind="approval").exists())
        self.assertTrue(Notification.objects.filter(user=self.hr, kind="approval").exists())
        item = Notification.objects.get(user=self.manager)
        self.assertIn("Siti Aminah", item.title)

    def test_cuti_diluluskan_notifikasi_pekerja(self):
        cuti = LeaveRequest.objects.create(
            employee=self.pekerja, leave_type="annual",
            start_date=date(2026, 4, 1), end_date=date(2026, 4, 2),
            reason="Rehat", status="pending")
        Notification.objects.all().delete()
        cuti.status = "approved"
        cuti.save()
        item = Notification.objects.get(user=self.user_pekerja)
        self.assertEqual(item.kind, "decision")
        self.assertIn("diluluskan", item.title)

    def test_cuti_ditolak_notifikasi_pekerja(self):
        cuti = LeaveRequest.objects.create(
            employee=self.pekerja, leave_type="annual",
            start_date=date(2026, 4, 1), end_date=date(2026, 4, 2),
            reason="Rehat", status="pending")
        Notification.objects.all().delete()
        cuti.status = "rejected"
        cuti.save()
        item = Notification.objects.get(user=self.user_pekerja)
        self.assertIn("ditolak", item.title)

    def test_status_tidak_berubah_tiada_notifikasi_baharu(self):
        cuti = LeaveRequest.objects.create(
            employee=self.pekerja, leave_type="annual",
            start_date=date(2026, 4, 1), end_date=date(2026, 4, 2),
            reason="Rehat", status="pending")
        Notification.objects.all().delete()
        cuti.reason = "Sebab lain"
        cuti.save()
        self.assertEqual(Notification.objects.count(), 0)

    def test_claim_pending_notifikasi_manager_dan_hr(self):
        jenis = ClaimType.objects.create(name="Tambang", requires_receipt=False)
        Claim.objects.create(
            employee=self.pekerja, claim_type=jenis, claim_date=date(2026, 4, 1),
            amount=D("50"), description="Teksi", status="pending")
        self.assertTrue(Notification.objects.filter(kind="approval").exists())

    def test_pekerja_tiada_jabatan_notifikasi_hanya_hr(self):
        pekerja_tiada_jab = buat_pekerja(emp_no="NOT-9", nama="Tiada", jabatan=None)
        LeaveRequest.objects.create(
            employee=pekerja_tiada_jab, leave_type="annual",
            start_date=date(2026, 4, 1), end_date=date(2026, 4, 2),
            reason="Rehat", status="pending")
        self.assertTrue(Notification.objects.filter(user=self.hr, kind="approval").exists())
        self.assertFalse(Notification.objects.filter(user=self.manager, kind="approval").exists())
