from decimal import Decimal as D
from unittest import TestCase

from . import builders as b


class BuilderTests(TestCase):
    def test_number_examples_from_lhdn_spec(self):
        self.assertEqual(b.num(D("900.00"), 8), "00090000")
        self.assertEqual(b.num(D("500.50"), 8), "00050050")
        self.assertEqual(b.num(D("8350.00"), 10), "0000835000")
        self.assertEqual(b.num(6, 5, 0), "00006")

    def test_employer_and_tax_ref_examples(self):
        self.assertEqual(b.normalize_employer_no("E 908915-10"), "0090891510")
        self.assertEqual(b.normalize_tax_ref("SG 531367-08"), "0053136708")
        self.assertEqual(b.normalize_tax_ref("OG10544355-08"), "1054435508")
        self.assertEqual(b.normalize_tax_ref(""), "0000000000")

    def test_cp39_lengths_and_positions(self):
        header = b.cp39_header("E 908915-10", "E 908915-10", 2026, 12, D("8350.00"), 6, D("1500.50"), 2)
        self.assertEqual(len(header), 57)
        self.assertEqual(header[0], "H")
        self.assertEqual(header[21:25], "2026")
        self.assertEqual(header[25:27], "12")
        self.assertEqual(header[27:37], "0000835000")
        self.assertEqual(header[37:42], "00006")
        self.assertEqual(header[42:52], "0000150050")
        self.assertEqual(header[52:57], "00002")
        detail = b.cp39_detail("SG 531367-08", "0", "Ali bin Abu", "530706-01-5641", "", "", D("900"), 0, "AB012283")
        self.assertEqual(len(detail), 136)
        self.assertEqual(detail[1:11], "0053136708")
        self.assertEqual(detail[11], "0")
        self.assertEqual(detail[12:72].strip(), "ALI BIN ABU")
        self.assertEqual(detail[84:96], "530706015641")
        self.assertEqual(detail[110:118], "00090000")
        self.assertEqual(detail[126:136].strip(), "AB012283")

    def test_cp39_requires_identity(self):
        with self.assertRaises(b.BuildError):
            b.cp39_detail("", "0", "X", "", "", "", D("10"), 0, "1")

    def test_cp39_filename(self):
        self.assertEqual(b.cp39_filename("E 908915-10", 2026, 8), "009089151008_2026.txt")

    def test_perkeso_line_positions(self):
        line = b.perkeso_line("A1234567890B", "202001000001", "900101015555", "Siti Aminah", 12, 2026, D("3000"),
                              D("51.65"), D("14.75"), D("5.90"), D("5.90"))
        self.assertEqual(len(line), 278)
        self.assertEqual(line[0:12], "A1234567890B")
        self.assertEqual(line[32:44], "900101015555")
        self.assertEqual(line[44:194].strip(), "SITI AMINAH")
        self.assertEqual(line[194:200], "122026")
        self.assertEqual(line[200:214], "00000000300000")
        self.assertEqual(line[214:220], "005165")
        self.assertEqual(line[220:226], "001475")
        self.assertEqual(line[226:232], "000590")
        self.assertEqual(line[232:238], "000590")
        self.assertEqual(line[238:244], " " * 6)

    def test_perkeso_skbbk_amount(self):
        line = b.perkeso_line("A1234567890B", "", "900101015555", "X", 1, 2026, D("1000"), 0, 0, 0, 0, D("7.50"))
        self.assertEqual(line[238:244], "000750")

    def test_epf_csv(self):
        out = b.epf_csv([("123456", "900101015555", "Siti", D("3000"), D("390"), D("330"))])
        self.assertEqual(out.strip(), "123456,900101-01-5555,SITI,3000.00,390,330")
