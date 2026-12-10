from decimal import Decimal as D
from unittest import TestCase

from .statutory import epf_contribution, socso_contribution, eis_contribution


class EpfTests(TestCase):
    def test_official_rows(self):
        cases = {
            "10": (0, 0), "15": (3, 3), "100": (13, 11), "1800.01": (237, 201), "3000": (390, 330),
            "3000.01": (393, 333), "5000": (650, 550), "5000.01": (612, 561), "6000": (720, 660),
            "11650": (1404, 1287), "20000": (2400, 2200),
        }
        for wages, (er, ee) in cases.items():
            self.assertEqual(epf_contribution(D(wages)), (D(er), D(ee)), wages)

    def test_above_20000_exact_rate_rounded_up(self):
        self.assertEqual(epf_contribution(D("20000.01")), (D("2401"), D("2201")))

    def test_bonus_pushes_wages_above_5000(self):
        employer, _ = epf_contribution(D("5500"), ordinary_wages=D("4500"))
        self.assertEqual(employer, D("715"))


class SocsoTests(TestCase):
    def test_official_rows(self):
        cases = {
            "30": ("0.40", "0.10"), "150": ("2.95", "0.85"), "300": ("4.35", "1.25"), "550": ("9.65", "2.75"),
            "1500": ("25.35", "7.25"), "1500.01": ("27.15", "7.75"), "5000": ("86.65", "24.75"),
            "5000.01": ("88.35", "25.25"), "6000": ("104.15", "29.75"), "8000": ("104.15", "29.75"),
        }
        for wages, (er, ee) in cases.items():
            self.assertEqual(socso_contribution(D(wages)), (D(er), D(ee)), wages)

    def test_age_60_employer_only(self):
        self.assertEqual(socso_contribution(D("3000"), age_60_or_above=True), (D("36.90"), D("0")))
        self.assertEqual(socso_contribution(D("9000"), age_60_or_above=True), (D("74.40"), D("0")))


class EisTests(TestCase):
    def test_official_rows(self):
        cases = {"30": "0.05", "150": "0.35", "300": "0.50", "1500": "2.90", "5000": "9.90", "6000": "11.90", "6500": "11.90"}
        for wages, amount in cases.items():
            self.assertEqual(eis_contribution(D(wages)), (D(amount), D(amount)), wages)

    def test_age_60_exempt(self):
        self.assertEqual(eis_contribution(D("3000"), age_60_or_above=True), (D("0"), D("0")))
