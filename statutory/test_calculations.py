"""Ujian unit pengiraan KWSP, PERKESO, EIS dan PCB.

Ujian ini fokus pada kes sempadan, pembundaran dan peraturan yang jarang
diuji dalam ujian asas core. Semua fungsi tulen; tiada pangkalan data.
"""

from decimal import Decimal as D
from unittest import TestCase

from core.pcb import annual_tax, estimate_pcb, finalize
from core.statutory import (
    eis_contribution,
    epf_contribution,
    epf_foreign_contribution,
    socso_contribution,
)


class PengiraanEpfTests(TestCase):
    def test_upah_kecil_atau_sifar_tiada_caruman(self):
        for upah in ("0", "-100", "5", "10"):
            self.assertEqual(epf_contribution(D(upah)), (D("0"), D("0")), upah)

    def test_sempadan_bawah_jadual(self):
        # RM10.01 dibundar ke atas ke RM20, kadar majikan 13%.
        self.assertEqual(epf_contribution(D("10.01")), (D("3"), D("3")))
        self.assertEqual(epf_contribution(D("20")), (D("3"), D("3")))
        # RM20.01 dibundar ke atas ke RM40, kadar majikan 13%.
        self.assertEqual(epf_contribution(D("20.01")), (D("6"), D("5")))

    def test_sempadan_rm5000_kadar_majikan_berubah(self):
        # RM4999.99 dibundar ke atas ke RM5000 dalam jadual RM20.
        self.assertEqual(epf_contribution(D("4999.99")), (D("650"), D("550")))
        self.assertEqual(epf_contribution(D("5000")), (D("650"), D("550")))
        # Melebihi RM5000: jadual RM100, kadar majikan turun ke 12%.
        self.assertEqual(epf_contribution(D("5000.01")), (D("612"), D("561")))
        self.assertEqual(epf_contribution(D("5100")), (D("612"), D("561")))

    def test_bonus_yang_melebihi_siling_kekal_kadar_13_peratus(self):
        # Upah biasa RM4500 (<= 5000) tetapi jumlah upah RM5500 (> 5000).
        majikan, pekerja = epf_contribution(D("5500"), ordinary_wages=D("4500"))
        # Majikan kekal 13% atas RM5500; pekerja 11% atas RM5500.
        self.assertEqual(majikan, D("715"))
        self.assertEqual(pekerja, D("605"))

    def test_upah_melebihi_rm20000_guna_kadar_tepat(self):
        self.assertEqual(epf_contribution(D("25000")), (D("3000"), D("2750")))

    def test_pekerja_asing_2_peratus_dibundar_ke_atas(self):
        self.assertEqual(epf_foreign_contribution(D("3000")), (D("60"), D("60")))
        self.assertEqual(epf_foreign_contribution(D("3000.01")), (D("61"), D("61")))
        self.assertEqual(epf_foreign_contribution(D("0")), (D("0"), D("0")))


class PengiraanPerkesoTests(TestCase):
    def test_upah_sifar_atau_negatif(self):
        self.assertEqual(socso_contribution(D("0")), (D("0"), D("0")))
        self.assertEqual(socso_contribution(D("-50")), (D("0"), D("0")))

    def test_sempadan_jadual_kecil(self):
        self.assertEqual(socso_contribution(D("30")), (D("0.40"), D("0.10")))
        self.assertEqual(socso_contribution(D("30.01")), (D("0.70"), D("0.20")))
        self.assertEqual(socso_contribution(D("200")), (D("2.95"), D("0.85")))
        self.assertEqual(socso_contribution(D("200.01")), (D("4.35"), D("1.25")))

    def test_giliran_k_ganjil_dan_genap(self):
        # k=4 (RM400): majikan 6.15, pekerja 1.75.
        self.assertEqual(socso_contribution(D("400")), (D("6.15"), D("1.75")))
        # k=5 (RM500): majikan 4.35 + 3.50 = 7.85, pekerja 2.25.
        self.assertEqual(socso_contribution(D("500")), (D("7.85"), D("2.25")))

    def test_siling_gaji_rm6000(self):
        self.assertEqual(socso_contribution(D("6000")), (D("104.15"), D("29.75")))
        self.assertEqual(socso_contribution(D("9999")), (D("104.15"), D("29.75")))

    def test_umur_60_majikan_sahaja(self):
        self.assertEqual(socso_contribution(D("400"), age_60_or_above=True), (D("4.40"), D("0")))
        self.assertEqual(socso_contribution(D("500"), age_60_or_above=True), (D("5.60"), D("0")))
        self.assertEqual(socso_contribution(D("20"), age_60_or_above=True), (D("0.30"), D("0")))


class PengiraanEisTests(TestCase):
    def test_upah_sifar_atau_negatif(self):
        self.assertEqual(eis_contribution(D("0")), (D("0"), D("0")))
        self.assertEqual(eis_contribution(D("-1")), (D("0"), D("0")))

    def test_sempadan_jadual_kecil(self):
        self.assertEqual(eis_contribution(D("30")), (D("0.05"), D("0.05")))
        self.assertEqual(eis_contribution(D("30.01")), (D("0.10"), D("0.10")))
        self.assertEqual(eis_contribution(D("200")), (D("0.35"), D("0.35")))
        self.assertEqual(eis_contribution(D("200.01")), (D("0.50"), D("0.50")))

    def test_siling_gaji_rm6000(self):
        self.assertEqual(eis_contribution(D("6000")), (D("11.90"), D("11.90")))
        self.assertEqual(eis_contribution(D("15000")), (D("11.90"), D("11.90")))

    def test_umur_60_dikecualikan(self):
        self.assertEqual(eis_contribution(D("3000"), age_60_or_above=True), (D("0"), D("0")))


class PengiraanPcbTests(TestCase):
    def test_kategori_2_kosong_hingga_rm20000(self):
        self.assertEqual(annual_tax(20000, category=2), D("0"))
        self.assertEqual(annual_tax(20000, category=1), D("0"))
        self.assertEqual(annual_tax(20001, category=2), D("0"))

    def test_sempadan_kurungan_cukai(self):
        self.assertEqual(annual_tax(35000), D("200"))
        self.assertAlmostEqual(float(annual_tax(35000.01)), 600.0006, places=3)
        self.assertEqual(annual_tax(400000), D("84400"))
        self.assertEqual(annual_tax(2000000), D("528400"))
        self.assertEqual(annual_tax(3000000), D("828400"))

    def test_finalize_bundar_ke_lima_sen_ke_atas(self):
        self.assertEqual(finalize(D("0")), D("0.00"))
        self.assertEqual(finalize(D("10.00")), D("10.00"))
        self.assertEqual(finalize(D("10.01")), D("10.05"))
        self.assertEqual(finalize(D("0.01")), D("0.05"))
        self.assertEqual(finalize(D("287.02")), D("287.05"))

    def test_bukan_pemastautin_30_peratus_termasuk_bonus(self):
        self.assertEqual(estimate_pcb(D("1000"), D("0"), bonus=D("500"), resident=False), D("450.00"))

    def test_elaun_anak_mengurangkan_pcb(self):
        tiada = estimate_pcb(D("5000"), D("550"), socso_eis_employee=D("34.65"))
        dua = estimate_pcb(D("5000"), D("550"), children=2, socso_eis_employee=D("34.65"))
        self.assertEqual(tiada, D("109.85"))
        self.assertEqual(dua, D("89.85"))
        self.assertEqual(tiada - dua, D("20.00"))

    def test_pcb_bawah_rm10_jadi_sifar(self):
        # Anggaran cukai tahunan RM20 -> PCB bulanan RM1.67, di bawah had RM10.
        self.assertEqual(estimate_pcb(D("3500"), D("385")), D("0.00"))

    def test_januari_rm4000_jumlah_pcb_rm16_70(self):
        self.assertEqual(estimate_pcb(D("4000"), D("440")), D("16.70"))

    def test_bulan_12_guna_ytd_penuh_tanpa_agihan(self):
        self.assertEqual(
            estimate_pcb(D("4000"), D("440"), month=12, ytd_gross=D("44000"), ytd_epf=D("4000")),
            D("200.00"),
        )
        # PCB yang sudah dipotong awal tahun mengurangkan baki bulan Disember.
        self.assertEqual(
            estimate_pcb(D("4000"), D("440"), month=12, ytd_gross=D("44000"), ytd_epf=D("4000"), ytd_pcb=D("200")),
            D("0.00"),
        )

    def test_bonus_dikenakan_pcb_tambahan(self):
        tanpa_bonus = estimate_pcb(D("3000"), D("330"), month=1)
        dengan_bonus = estimate_pcb(D("3000"), D("330"), bonus=D("6000"), bonus_epf=D("660"), month=1)
        self.assertEqual(tanpa_bonus, D("0.00"))
        self.assertEqual(dengan_bonus, D("20.00"))

    def test_pelepasan_kwsp_dihadkan_rm4000(self):
        # Caruman KWSP melebihi had pelepasan tidak boleh menurunkan PCB tanpa had.
        pada_had = estimate_pcb(D("8000"), D("4000"), month=1)
        melebihi = estimate_pcb(D("8000"), D("5000"), month=1)
        self.assertEqual(pada_had, melebihi)
