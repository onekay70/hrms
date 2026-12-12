"""Ujian baki cuti dan pengiraan hari cuti."""

from datetime import date, timedelta
from decimal import Decimal as D

from django.test import TestCase

from core.models import Employee, LeaveRequest
from .models import CarryForward, LeavePolicy, LeaveRequestPlus
from .services import carry_available, count_days, unpaid_leave_days, validate_request


def buat_pekerja(**kw):
    data = dict(
        emp_no="UJI-CUTI-1",
        first_name="Siti",
        last_name="Aminah",
        email="siti@contoh.my",
        job_title="Eksekutif",
        hire_date=date(2026, 1, 1),
        basic_salary=D("3000"),
    )
    data.update(kw)
    return Employee.objects.create(**data)


def tahun_lalu(n):
    hari_ini = date.today()
    try:
        return hari_ini.replace(year=hari_ini.year - n)
    except ValueError:
        return hari_ini.replace(year=hari_ini.year - n, day=28)


def buat_polisi(**kw):
    data = dict(code="ujian-cuti", name="Cuti Ujian", cap_type="none", paid=True)
    data.update(kw)
    return LeavePolicy.objects.create(**data)


class BakiCutiTahunanTests(TestCase):
    def test_kelayakan_ikut_tempoh_perkhidmatan(self):
        self.assertEqual(buat_pekerja(emp_no="A1", hire_date=tahun_lalu(1)).annual_leave_entitlement, 8)
        self.assertEqual(buat_pekerja(emp_no="A2", hire_date=tahun_lalu(4)).annual_leave_entitlement, 12)
        self.assertEqual(buat_pekerja(emp_no="A3", hire_date=tahun_lalu(6)).annual_leave_entitlement, 16)

    def test_override_menggantikan_kelayakan(self):
        pekerja = buat_pekerja(annual_leave_override=20)
        self.assertEqual(pekerja.annual_leave_entitlement, 20)
        self.assertEqual(pekerja.annual_leave_balance, 20)

    def test_cuti_diluluskan_tolak_baki(self):
        pekerja = buat_pekerja(hire_date=tahun_lalu(4))
        tahun = date.today().year
        LeaveRequest.objects.create(
            employee=pekerja,
            leave_type="annual",
            start_date=date(tahun, 3, 2),
            end_date=date(tahun, 3, 4),
            reason="Ujian",
            status="approved",
        )
        self.assertEqual(pekerja.annual_leave_used, 3)
        self.assertEqual(pekerja.annual_leave_balance, 9)

    def test_permohonan_menunggu_tidak_tolak_baki(self):
        pekerja = buat_pekerja(hire_date=tahun_lalu(4))
        tahun = date.today().year
        LeaveRequest.objects.create(
            employee=pekerja,
            leave_type="annual",
            start_date=date(tahun, 3, 2),
            end_date=date(tahun, 3, 4),
            reason="Ujian",
            status="pending",
        )
        self.assertEqual(pekerja.annual_leave_used, 0)
        self.assertEqual(pekerja.annual_leave_balance, 12)


class BakiCutiSakitTests(TestCase):
    def test_kelayakan_dan_baki(self):
        pekerja = buat_pekerja(hire_date=tahun_lalu(1))
        self.assertEqual(pekerja.sick_leave_entitlement, 14)
        tahun = date.today().year
        LeaveRequest.objects.create(
            employee=pekerja,
            leave_type="medical",
            start_date=date(tahun, 4, 1),
            end_date=date(tahun, 4, 2),
            reason="Demam",
            status="approved",
        )
        self.assertEqual(pekerja.sick_leave_used, 2)
        self.assertEqual(pekerja.sick_leave_balance, 12)

    def test_baki_tidak_boleh_negatif(self):
        pekerja = buat_pekerja(hire_date=tahun_lalu(1))
        tahun = date.today().year
        LeaveRequest.objects.create(
            employee=pekerja,
            leave_type="medical",
            start_date=date(tahun, 4, 1),
            end_date=date(tahun, 4, 20),
            reason="Ujian",
            status="approved",
        )
        self.assertEqual(pekerja.sick_leave_used, 20)
        self.assertEqual(pekerja.sick_leave_balance, 0)


class KiraHariTests(TestCase):
    def test_hari_bekerja_kecualikan_hujung_minggu(self):
        polisi = buat_polisi()
        # 14 Disember 2026 ialah hari Isnin.
        self.assertEqual(count_days(polisi, date(2026, 12, 14), date(2026, 12, 20)), D("5"))

    def test_hari_kalendar_masuk_hujung_minggu(self):
        polisi = buat_polisi(calendar_days=True)
        self.assertEqual(count_days(polisi, date(2026, 12, 14), date(2026, 12, 20)), D("7"))

    def test_tarikh_songsang_pulang_sifar(self):
        polisi = buat_polisi()
        self.assertEqual(count_days(polisi, date(2026, 12, 20), date(2026, 12, 14)), D("0"))


class CutiTanpaGajiTests(TestCase):
    def test_bulan_penuh(self):
        pekerja = buat_pekerja()
        polisi = buat_polisi(code="tanpa-gaji", paid=False)
        LeaveRequestPlus.objects.create(
            employee=pekerja,
            policy=polisi,
            start_date=date(2026, 2, 2),
            end_date=date(2026, 2, 6),
            days=D("5"),
            status="approved",
        )
        self.assertEqual(unpaid_leave_days(pekerja, 2026, 2), D("5"))

    def test_rentas_bulan_dikira_mengikut_bulan(self):
        pekerja = buat_pekerja()
        polisi = buat_polisi(code="tanpa-gaji", paid=False)
        LeaveRequestPlus.objects.create(
            employee=pekerja,
            policy=polisi,
            start_date=date(2026, 1, 30),
            end_date=date(2026, 2, 3),
            days=D("3"),
            status="approved",
        )
        # Feb: Isnin 2 dan Selasa 3. Sabtu 31 Jan dan Ahad 1 Feb dikecualikan.
        self.assertEqual(unpaid_leave_days(pekerja, 2026, 2), D("2"))
        self.assertEqual(unpaid_leave_days(pekerja, 2026, 1), D("1"))

    def test_cuti_berbayar_dan_menunggu_tidak_dikira(self):
        pekerja = buat_pekerja()
        berbayar = buat_polisi(code="berbayar")
        tanpa_gaji = buat_polisi(code="tanpa-gaji", paid=False)
        LeaveRequestPlus.objects.create(
            employee=pekerja, policy=berbayar, start_date=date(2026, 2, 2),
            end_date=date(2026, 2, 3), days=D("2"), status="approved",
        )
        LeaveRequestPlus.objects.create(
            employee=pekerja, policy=tanpa_gaji, start_date=date(2026, 2, 4),
            end_date=date(2026, 2, 5), days=D("2"), status="pending",
        )
        self.assertEqual(unpaid_leave_days(pekerja, 2026, 2), D("0"))


class BakiBawaHadapanTests(TestCase):
    def test_baki_tolak_cuti_yang_digunakan(self):
        pekerja = buat_pekerja()
        polisi = buat_polisi(code="bawa", cap_type="carry")
        CarryForward.objects.create(
            employee=pekerja, from_year=2025, days=D("5"), expires_on=date(2026, 12, 31)
        )
        LeaveRequestPlus.objects.create(
            employee=pekerja, policy=polisi, start_date=date(2026, 3, 2),
            end_date=date(2026, 3, 3), days=D("2"), status="pending",
        )
        self.assertEqual(carry_available(pekerja, date(2026, 6, 30)), D("3"))

    def test_baki_luput_tidak_dikira(self):
        pekerja = buat_pekerja()
        CarryForward.objects.create(
            employee=pekerja, from_year=2024, days=D("10"), expires_on=date(2026, 5, 31)
        )
        CarryForward.objects.create(
            employee=pekerja, from_year=2025, days=D("4"), expires_on=date(2026, 12, 31)
        )
        self.assertEqual(carry_available(pekerja, date(2026, 6, 30)), D("4"))


class SemakanPermohonanTests(TestCase):
    def test_cuti_bawa_hadapan_tidak_mencukupi(self):
        pekerja = buat_pekerja()
        polisi = buat_polisi(code="bawa", cap_type="carry")
        CarryForward.objects.create(
            employee=pekerja, from_year=2025, days=D("2"), expires_on=date(2026, 12, 31)
        )
        _, ralat = validate_request(
            pekerja, polisi, date(2026, 3, 2), date(2026, 3, 5), has_attachment=False
        )
        self.assertTrue(any("baki" in r.lower() for r in ralat))

    def test_jantina_salah_ditolak(self):
        pekerja = buat_pekerja(gender="male")
        polisi = buat_polisi(code="ibu", gender="female")
        _, ralat = validate_request(
            pekerja, polisi, date(2026, 3, 2), date(2026, 3, 3), has_attachment=False
        )
        self.assertEqual(len(ralat), 1)

    def test_dokumen_sokongan_diperlukan(self):
        pekerja = buat_pekerja()
        polisi = buat_polisi(code="sakit", requires_document=True)
        _, ralat = validate_request(
            pekerja, polisi, date(2026, 3, 2), date(2026, 3, 3), has_attachment=False
        )
        _, tiada_ralat = validate_request(
            pekerja, polisi, date(2026, 3, 2), date(2026, 3, 3), has_attachment=True
        )
        self.assertEqual(len(ralat), 1)
        self.assertEqual(tiada_ralat, [])

    def test_had_setiap_permohonan(self):
        pekerja = buat_pekerja()
        polisi = buat_polisi(code="had", cap_type="per_request", entitlement_days=D("2"))
        _, ralat = validate_request(
            pekerja, polisi, date(2026, 3, 2), date(2026, 3, 5), has_attachment=False
        )
        self.assertTrue(any("2" in r for r in ralat))

    def test_tarikh_bertindih_ditolak(self):
        pekerja = buat_pekerja()
        polisi = buat_polisi(code="lain")
        LeaveRequestPlus.objects.create(
            employee=pekerja, policy=polisi, start_date=date(2026, 3, 2),
            end_date=date(2026, 3, 4), days=D("3"), status="approved",
        )
        _, ralat = validate_request(
            pekerja, polisi, date(2026, 3, 4), date(2026, 3, 6), has_attachment=False
        )
        self.assertTrue(any("bertindih" in r for r in ralat))

    def test_tempoh_perkhidmatan_minimum(self):
        pekerja = buat_pekerja(hire_date=date.today())
        polisi = buat_polisi(code="lama", min_service_months=12)
        _, ralat = validate_request(
            pekerja, polisi, date(2026, 3, 2), date(2026, 3, 3), has_attachment=False
        )
        self.assertTrue(any("bulan perkhidmatan" in r for r in ralat))

    def test_permohonan_sah_tiada_ralat(self):
        pekerja = buat_pekerja()
        polisi = buat_polisi(code="biasa")
        hari, ralat = validate_request(
            pekerja, polisi, date(2026, 3, 2), date(2026, 3, 4), has_attachment=False
        )
        self.assertEqual(hari, D("3"))
        self.assertEqual(ralat, [])
