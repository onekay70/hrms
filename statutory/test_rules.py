from types import SimpleNamespace
from unittest import TestCase

from .views import PROBLEMS, is_foreign_info, missing_info, problems


def info(**kw):
    data = dict(ic_no="900303105566", passport_no="", country_code="", is_foreign=False,
                socso_foreign_no="", epf_member_no="1234567", tax_ref_no="IG123", bank_account_no="1122334455")
    data.update(kw)
    return SimpleNamespace(**data)


class RuleTests(TestCase):
    def test_complete_record_has_no_problem(self):
        self.assertEqual(problems(info()), [])
        self.assertEqual(missing_info(info()), [])

    def test_no_record(self):
        self.assertEqual(problems(None), ["no_record"])
        self.assertEqual(missing_info(None), ["maklumat statutori belum diisi"])

    def test_local_ic_must_be_12_digits(self):
        broken = info(ic_no="123")
        self.assertEqual(problems(broken), ["ic_no"])
        self.assertEqual(PROBLEMS["ic_no"]["kinds"], ("perkeso", "cp39"))

    def test_foreign_needs_passport_and_socso(self):
        foreign = info(ic_no="", is_foreign=True)
        self.assertTrue(is_foreign_info(foreign))
        self.assertEqual(problems(foreign), ["passport", "country_code", "socso_foreign"])
        self.assertEqual(PROBLEMS["passport"]["kinds"], ("cp39",))
        self.assertEqual(PROBLEMS["socso_foreign"]["kinds"], ("perkeso",))

    def test_passport_without_ic_is_foreign(self):
        self.assertTrue(is_foreign_info(info(ic_no="", passport_no="E1234567")))

    def test_epf_member_is_a_warning(self):
        broken = info(epf_member_no="")
        self.assertEqual(PROBLEMS["epf_member"]["warning"], True)
        self.assertTrue(PROBLEMS["epf_member"]["message"].endswith("(amaran)."))

    def test_warning_messages_use_the_warning_suffix(self):
        # is_blocking() membaca akhiran "(amaran)." untuk bezakan amaran daripada penyekat.
        for code, meta in PROBLEMS.items():
            if meta["warning"]:
                self.assertTrue(meta["message"].endswith("(amaran)."), code)
            else:
                self.assertFalse(meta["message"].endswith("(amaran)."), code)

    def test_checklist_only_rules_do_not_block_download(self):
        self.assertEqual(PROBLEMS["tax_ref"]["kinds"], ())
        self.assertEqual(PROBLEMS["country_code"]["kinds"], ())

    def test_every_label_and_message_is_labelled(self):
        for code, meta in PROBLEMS.items():
            self.assertTrue(meta["label"], code)
            if meta["kinds"]:
                self.assertTrue(meta["message"], code)
