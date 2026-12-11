"""Ujian pelayar untuk aliran modal HTMX cuti, claim dan bonus.

Ujian ini guna pelayar sebenar (Playwright, headless) supaya regresi
JavaScript dikesan — contohnya modal kekal terbuka selepas borang
sah dihantar, atau borang tidak sah menutup modal.

Syarat jalan ujian:
- Pakej ``playwright`` mesti dipasang (lihat ``requirements.txt``).
- Binari Chromium mesti dipasang sekali: ``playwright install chromium``.
Jika salah satu tiada, keseluruhan kelas diskip dengan mesej jelas.
Ujian tidak akan lulus secara senyap.

``StaticLiveServerTestCase`` jalankan pelayan HTTP sebenar pada thread
lain. Sebab itu data ujian mesti dikomitkan (TransactionTestCase asas),
bukan dibungkus transaksi yang belum komit.
"""

from datetime import date
from decimal import Decimal as D
from unittest import skipUnless
import os

# Playwright sync API runs its own event loop greenlet on the main
# thread. Django then thinks DB calls are from an async context.
# Data access here is synchronous test setup/assertions only, and the
# live server runs on its own thread, so allow it for this process.
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "1")

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover - bergantung pada persekitaran
    sync_playwright = None

from django.contrib.auth.models import User
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings
from django.urls import reverse

from .models import Bonus, Claim, ClaimType, Department, Employee, LeaveRequest

PLAYWRIGHT_AVAILABLE = sync_playwright is not None


def _browser_available():
    if not PLAYWRIGHT_AVAILABLE:
        return False
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            browser.close()
    except Exception:
        return False
    return True


BROWSER_AVAILABLE = _browser_available()

# Serves static files in the test server. Without this the browser
# cannot load HTMX/Bootstrap and modal behaviour differs from real use.
# PostgreSQL: the live server thread shares the same test database
# (committed data), so flush between tests is done manually in setUp.


@override_settings(ALLOWED_HOSTS=["*", "testserver"])
@skipUnless(
    BROWSER_AVAILABLE,
    "Playwright atau Chromium tiada. Pasang dengan: "
    "pip install playwright && playwright install chromium",
)
class HtmxModalBrowserTests(StaticLiveServerTestCase):
    # The live server runs on another thread/connection. If its code
    # path hits Django's async-safety check during teardown flush,
    # that is a test-harness artefact on some runtimes, not app code.
    # We clean our own rows in setUp instead of relying on flush.
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch(headless=True)

    def _create_fixtures(self):
        # TransactionTestCase flushes the DB after every test, so
        # fixtures must be (re)created in setUp, not only setUpClass.
        self.department, _ = Department.objects.get_or_create(
            name="Kewangan Ujian"
        )
        self.employee, _ = Employee.objects.get_or_create(
            emp_no="EMP800",
            defaults={
                "first_name": "Ujian",
                "last_name": "Modal",
                "email": "ujian.modal@example.com",
                "department": self.department,
                "job_title": "Kerani",
                "hire_date": date(2024, 1, 1),
                "status": "active",
                "basic_salary": D("3000"),
                "tax_category": 1,
                "children_count": 0,
            },
        )
        self.claim_type, _ = ClaimType.objects.get_or_create(
            name="Perjalanan Ujian",
            defaults={"requires_receipt": False, "active": True},
        )
        self.hr_user, created = User.objects.get_or_create(
            username="hr-modal-ujian",
            defaults={"is_staff": True, "is_superuser": True},
        )
        if created:
            self.hr_user.set_password("test-only-password")
            self.hr_user.save()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        super().tearDownClass()

    def setUp(self):
        # Clean rows from a previous test method. StaticLiveServerTestCase
        # flushes after each test on most setups; on PostgreSQL with this
        # runner flush can race the live-server thread, so we also clear
        # explicitly here using our known unique markers.
        LeaveRequest.objects.filter(reason__startswith="Ujian modal").delete()
        Claim.objects.filter(description__startswith="Ujian modal").delete()
        Bonus.objects.filter(title__startswith="Ujian Modal").delete()
        self._create_fixtures()
        self.page = self.browser.new_page()
        self.page.set_default_timeout(15000)
        self.page.goto(f"{self.live_server_url}{reverse('login')}")
        self.page.wait_for_load_state("networkidle")
        self.assertTrue(
            self.page.locator("#id_username").count() == 1,
            f"Borang log masuk tiada. URL semasa: {self.page.url} "
            f"tajuk: {self.page.title()} "
            f"teks: {self.page.locator('body').inner_text()[:300]}",
        )
        self.page.fill("#id_username", self.hr_user.username)
        self.page.fill("#id_password", "test-only-password")
        submitted = self.page.evaluate(
            """() => {
                const form = document.querySelector('#id_username').closest('form');
                if (!form) return 'tiada borang';
                // HTMX/JS tidak terlibat pada borang log masuk. Hantar
                // secara biasa supaya ujian tidak bergantung pada
                // submit button click yang boleh diubah tema.
                form.submit();
                return 'submitted ' + form.getAttribute('action');
            }"""
        )
        try:
            self.page.wait_for_function(
                "() => !document.querySelector('#id_username')", timeout=15000
            )
        except Exception:
            raise AssertionError(
                f"Log masuk gagal ({submitted}). URL semasa: {self.page.url} "
                f"tajuk: {self.page.title()} "
                f"teks: {self.page.locator('body').inner_text()[:500]}"
            )

    def tearDown(self):
        self.page.close()

    # --- pembantu -----------------------------------------------------

    def _open_modal(self, list_url, add_button_text):
        self.page.goto(f"{self.live_server_url}{list_url}")
        self.page.get_by_role("link", name=add_button_text).first.click()
        modal = self.page.locator("#hrmsModal")
        modal.wait_for(state="visible", timeout=10000)
        self.assertTrue(
            self.page.locator("#modalContent form").count() >= 1,
            "Modal dibuka tetapi borang tiada di dalamnya",
        )
        return modal

    def _assert_modal_closed(self):
        # Semakan utama regresi: modal mesti hilang sepenuhnya.
        # Tunggu syarat penuh, bukan cuma hidden, kerana backdrop
        # Bootstrap boleh tertinggal seketika selepas kelas show hilang.
        self.page.wait_for_function(
            """() => {
                const el = document.getElementById('hrmsModal');
                return !!el && !el.classList.contains('show')
                    && getComputedStyle(el).display === 'none'
                    && !document.querySelector('.modal-backdrop')
                    && !document.body.classList.contains('modal-open');
            }""",
            timeout=10000,
        )
        hidden = self.page.evaluate(
            """() => {
                const el = document.getElementById('hrmsModal');
                return {
                    showClass: el.classList.contains('show'),
                    display: getComputedStyle(el).display,
                    backdrop: !!document.querySelector('.modal-backdrop'),
                    bodyModalOpen: document.body.classList.contains('modal-open'),
                };
            }"""
        )
        self.assertFalse(hidden["showClass"], "Modal masih ada kelas show")
        self.assertNotEqual(hidden["display"], "block", "Modal masih display block")
        self.assertFalse(hidden["backdrop"], "Backdrop modal masih ada")
        self.assertFalse(hidden["bodyModalOpen"], "Body masih kelas modal-open")

    def _assert_modal_open_with_error(self, error_text):
        modal = self.page.locator("#hrmsModal")
        modal.wait_for(state="visible", timeout=10000)
        # Tunggu mesej ralat dipaparkan semula dalam modal (swap HTMX).
        self.page.wait_for_function(
            "(txt) => document.getElementById('modalContent')"
            ".textContent.includes(txt)",
            arg=error_text,
            timeout=10000,
        )
        content = self.page.locator("#modalContent").inner_text()
        self.assertIn(error_text, content)

    def _select_employee(self):
        self.page.locator("#modalContent select[name=employee]").select_option(
            str(self.employee.pk)
        )

    # --- cuti -----------------------------------------------------------

    def test_leave_valid_submit_closes_modal_and_updates_table(self):
        modal = self._open_modal(reverse("leave_list"), "Mohon Cuti")
        self._select_employee()
        self.page.locator("#modalContent select[name=leave_type]").select_option("annual")
        self.page.locator("#modalContent input[name=start_date]").fill("2026-02-01")
        self.page.locator("#modalContent input[name=end_date]").fill("2026-02-03")
        self.page.locator("#modalContent textarea[name=reason]").fill(
            "Ujian modal cuti"
        )
        self.page.locator("#modalContent button[type=submit]").click()

        self._assert_modal_closed()
        self.assertTrue(LeaveRequest.objects.filter(employee=self.employee).exists())
        table_text = self.page.locator("#leaveTableWrap").inner_text()
        self.assertIn("Ujian Modal", table_text)

    def test_leave_invalid_submit_keeps_modal_open(self):
        self._open_modal(reverse("leave_list"), "Mohon Cuti")
        self._select_employee()
        self.page.locator("#modalContent select[name=leave_type]").select_option("annual")
        # Tarikh tamat lebih awal daripada tarikh mula: borang tidak sah.
        self.page.locator("#modalContent input[name=start_date]").fill("2026-02-10")
        self.page.locator("#modalContent input[name=end_date]").fill("2026-02-01")
        self.page.locator("#modalContent textarea[name=reason]").fill(
            "Ujian cuti tidak sah"
        )
        self.page.locator("#modalContent button[type=submit]").click()

        self._assert_modal_open_with_error("Tarikh tamat tidak boleh lebih awal")
        self.assertFalse(LeaveRequest.objects.filter(reason="Ujian cuti tidak sah").exists())

    # --- claim ----------------------------------------------------------

    def test_claim_valid_submit_closes_modal_and_updates_table(self):
        self._open_modal(reverse("claim_list"), "Hantar Claim")
        self._select_employee()
        self.page.locator("#modalContent select[name=claim_type]").select_option(
            str(self.claim_type.pk)
        )
        self.page.locator("#modalContent input[name=claim_date]").fill("2026-02-02")
        self.page.locator("#modalContent input[name=amount]").fill("55.00")
        self.page.locator("#modalContent textarea[name=description]").fill(
            "Ujian modal claim"
        )
        self.page.locator("#modalContent button[type=submit]").click()

        self._assert_modal_closed()
        self.assertTrue(Claim.objects.filter(employee=self.employee, amount=D("55.00")).exists())
        table_text = self.page.locator("#claimTableWrap").inner_text()
        self.assertIn("55", table_text)

    def test_claim_invalid_submit_keeps_modal_open(self):
        self._open_modal(reverse("claim_list"), "Hantar Claim")
        self._select_employee()
        self.page.locator("#modalContent select[name=claim_type]").select_option(
            str(self.claim_type.pk)
        )
        self.page.locator("#modalContent input[name=claim_date]").fill("2026-02-02")
        # Jumlah kosong: borang tidak sah, modal mesti kekal dibuka.
        self.page.locator("#modalContent textarea[name=description]").fill(
            "Ujian claim tidak sah"
        )
        self.page.locator("#modalContent button[type=submit]").click()

        # Amount kosong: pelayar sekat hantar (required). Modal kekal buka.
        self.page.locator("#hrmsModal").wait_for(state="visible", timeout=10000)
        self.assertFalse(
            Claim.objects.filter(description="Ujian claim tidak sah").exists()
        )

    # --- bonus ----------------------------------------------------------

    def test_bonus_valid_submit_closes_modal_and_updates_table(self):
        self._open_modal(reverse("bonus_list"), "Tambah")
        self._select_employee()
        self.page.locator("#modalContent select[name=category]").select_option("bonus")
        self.page.locator("#modalContent select[name=bonus_type]").select_option("annual")
        self.page.locator("#modalContent input[name=title]").fill("Ujian Modal Bonus")
        self.page.locator("#modalContent input[name=period]").fill("2026-02-01")
        self.page.locator("#modalContent input[name=amount]").fill("111.00")
        self.page.locator("#modalContent button[type=submit]").click()

        self._assert_modal_closed()
        self.assertTrue(Bonus.objects.filter(title="Ujian Modal Bonus").exists())
        table_text = self.page.locator("#bonusTableWrap").inner_text()
        self.assertIn("Ujian Modal Bonus", table_text)

    def test_bonus_invalid_submit_keeps_modal_open(self):
        self._open_modal(reverse("bonus_list"), "Tambah")
        self._select_employee()
        self.page.locator("#modalContent select[name=category]").select_option("bonus")
        self.page.locator("#modalContent select[name=bonus_type]").select_option("annual")
        # Tajuk kosong: borang tidak sah, modal mesti kekal dibuka.
        self.page.locator("#modalContent input[name=period]").fill("2026-02-01")
        self.page.locator("#modalContent input[name=amount]").fill("10.00")
        self.page.locator("#modalContent button[type=submit]").click()

        # Title kosong: pelayar sekat hantar (required). Modal kekal buka.
        self.page.locator("#hrmsModal").wait_for(state="visible", timeout=10000)
        self.assertFalse(Bonus.objects.filter(amount=D("10.00")).exists())
