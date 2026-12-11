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
import threading

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover - bergantung pada persekitaran
    sync_playwright = None

from django.contrib.auth.models import User
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.db import connections
from django.test import override_settings
from django.test.runner import DiscoverRunner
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


def _run_sync(func):
    """Jalankan kerja DB dalam thread biasa.

    Playwright sync API tinggalkan running event loop pada thread
    utama. Django anggap panggilan DB dari thread itu sebagai kod
    async dan tolak. Thread baharu tiada loop itu, jadi Django
    benarkan kerja DB biasa. Cara ini ganti hack env.
    """
    result = {}

    def target():
        try:
            result["value"] = func()
        except BaseException as exc:  # noqa: BLE001 - diteruskan semula
            result["error"] = exc
        finally:
            # Tutup connection thread ini supaya tiada sesi DB
            # tertinggal selepas thread tamat.
            try:
                from django.db import connections as _conns

                for _conn in _conns.all(initialized_only=True):
                    _conn.close()
            except Exception:
                pass

    thread = threading.Thread(target=target)
    thread.start()
    thread.join()
    if "error" in result:
        raise result["error"]
    return result.get("value")


BROWSER_AVAILABLE = _browser_available()


class _ThreadedDiscoverRunner(DiscoverRunner):
    """Jalankan setup/teardown DB runner dalam thread biasa.

    Playwright tinggalkan running loop pada thread utama, jadi
    panggilan DB Django pada thread itu ditolak. Setup/teardown
    database runner dialih ke thread biasa. Langkah isyarat
    kekal pada thread utama.
    """

    def setup_databases(self, **kwargs):
        def _setup():
            return DiscoverRunner.setup_databases(self, **kwargs)

        return _run_sync(_setup)

    def teardown_databases(self, old_config, **kwargs):
        def _teardown():
            # Tamatkan sesi lain pada test DB supaya DROP berjaya.
            # Pelayan hidup masih jalan pada masa ini; sesi DBnya
            # juga tertutup. Kaedah Django untuk PostgreSQL buat
            # perkara sama di dalam destroy.
            for conn in connections.all(initialized_only=True):
                try:
                    if hasattr(conn, "close_pool"):
                        conn.close_pool()
                except Exception:
                    pass
                try:
                    conn.close()
                except Exception:
                    pass
            # Tamatkan backend lain guna connection nodb.
            try:
                from django.db import connections as _all

                # Guna satu connection sementara ke DB postgres.
                import psycopg

                from django.conf import settings as _dj_settings

                _cfg = _dj_settings.DATABASES["default"]
                with psycopg.connect(
                    host=_cfg.get("HOST") or "127.0.0.1",
                    port=_cfg.get("PORT") or 5432,
                    dbname="postgres",
                    user=_cfg["USER"],
                    password=_cfg.get("PASSWORD", ""),
                ) as _conn:
                    _conn.autocommit = True
                    with _conn.cursor() as _cur:
                        _cur.execute(
                            "SELECT pg_terminate_backend(pid) "
                            "FROM pg_stat_activity "
                            "WHERE datname=%s AND pid<>pg_backend_pid()",
                            ("test_hrms",),
                        )
                        _cur.fetchall()
            except Exception:
                pass
            return DiscoverRunner.teardown_databases(
                self, old_config, **kwargs
            )

        return _run_sync(_teardown)

    def setup_test_environment(self, **kwargs):
        # Pasang patch close_all SEBELUM ujian jalan.
        def _close_all_in_thread(*args, **kwargs):
            def _close():
                for conn in connections.all(initialized_only=True):
                    conn.close()

            try:
                _run_sync(_close)
            except Exception:
                pass

        connections.close_all = _close_all_in_thread  # type: ignore[method-assign]
        type(connections).close_all = _close_all_in_thread  # type: ignore[method-assign]
        return super().setup_test_environment(**kwargs)

    def teardown_test_environment(self, **kwargs):
        return super().teardown_test_environment(**kwargs)

    def run_tests(self, test_labels, **kwargs):
        return super().run_tests(test_labels, **kwargs)


# Serves static files in the test server. Without this the browser
# cannot load HTMX/Bootstrap and modal behaviour differs from real use.
# PostgreSQL: the live server thread shares the same test database
# (committed data), so flush between tests is done manually in setUp.


TEST_RUNNER = "core.test_htmx_modal_browser._ThreadedDiscoverRunner"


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

    claim_type = None
    receipt_claim_type = None
    limit_claim_type = None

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
        # Jenis untuk kes tidak sah melalui pelayan: resit wajib,
        # dan had tahunan kecil untuk ralat jumlah.
        self.receipt_claim_type, _ = ClaimType.objects.get_or_create(
            name="Medical Ujian Resit",
            defaults={"requires_receipt": True, "active": True},
        )
        self.limit_claim_type, _ = ClaimType.objects.get_or_create(
            name="Perjalanan Had Ujian",
            defaults={
                "requires_receipt": False,
                "active": True,
                "max_amount_per_year": D("20.00"),
            },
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
        try:
            _run_sync(lambda: cls.browser.close())
        except Exception:
            pass
        try:
            _run_sync(lambda: cls.playwright.stop())
        except Exception:
            pass
        super().tearDownClass()

    def _post_teardown(self):
        # Flush DB oleh Django mesti jalan dalam thread biasa,
        # bukan thread utama yang ada loop Playwright.
        _run_sync(super()._post_teardown)

    def _fixture_teardown(self):
        _run_sync(super()._fixture_teardown)

    def _set_up_with_db(self):
        # Clean rows from a previous test method.
        LeaveRequest.objects.filter(reason__startswith="Ujian modal").delete()
        Claim.objects.filter(description__startswith="Ujian modal").delete()
        Bonus.objects.filter(title__startswith="Ujian Modal").delete()
        self._create_fixtures()

    def _login(self):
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

    def setUp(self):
        # Kerja DB dalam thread biasa (lihat _run_sync).
        _run_sync(self._set_up_with_db)
        self._login()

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

    def _submit_modal(self):
        # Hantar melalui butang supaya HTMX ambil borang.
        # Untuk kes tidak sah pelayan, panggil kaedah ini selepas
        # buang atribut required supaya pelayar tidak sekat.
        self.page.locator("#modalContent button[type=submit]").click()

    def _disable_browser_validation(self):
        # Buang required satu-satu pada semua input modal,
        # kecuali input fail. Pelayan mesti periksa semula.
        self.page.evaluate(
            """() => {
                document.querySelectorAll('#modalContent input, '
                    + '#modalContent select, #modalContent textarea')
                    .forEach(el => { if (el.type !== 'file') el.required = false; });
            }"""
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
        self.assertTrue(_run_sync(lambda: LeaveRequest.objects.filter(employee=self.employee).exists()))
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
        self.assertFalse(_run_sync(lambda: LeaveRequest.objects.filter(reason="Ujian cuti tidak sah").exists()))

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
        self.assertTrue(_run_sync(lambda: Claim.objects.filter(employee=self.employee, amount=D("55.00")).exists()))
        table_text = self.page.locator("#claimTableWrap").inner_text()
        self.assertIn("55", table_text)

    def test_claim_invalid_submit_keeps_modal_open(self):
        # Ralat 1: resit wajib tetapi tiada fail dimuat naik.
        self._open_modal(reverse("claim_list"), "Hantar Claim")
        self._select_employee()
        self.page.locator("#modalContent select[name=claim_type]").select_option(
            str(self.receipt_claim_type.pk)
        )
        self.page.locator("#modalContent input[name=claim_date]").fill("2026-02-02")
        self.page.locator("#modalContent input[name=amount]").fill("10.00")
        self.page.locator("#modalContent textarea[name=description]").fill(
            "Ujian claim tanpa resit"
        )
        self._disable_browser_validation()
        self._submit_modal()
        self._assert_modal_open_with_error(
            "Resit diperlukan untuk jenis claim ini."
        )
        self.assertFalse(
            _run_sync(
                lambda: Claim.objects.filter(
                    description="Ujian claim tanpa resit"
                ).exists()
            )
        )

    def test_claim_over_limit_submit_keeps_modal_open(self):
        # Ralat 2: jumlah lampaui had tahunan jenis claim.
        self._open_modal(reverse("claim_list"), "Hantar Claim")
        self._select_employee()
        self.page.locator("#modalContent select[name=claim_type]").select_option(
            str(self.limit_claim_type.pk)
        )
        self.page.locator("#modalContent input[name=claim_date]").fill("2026-02-02")
        self.page.locator("#modalContent input[name=amount]").fill("99.00")
        self.page.locator("#modalContent textarea[name=description]").fill(
            "Ujian claim had lebih"
        )
        self._disable_browser_validation()
        self._submit_modal()
        self._assert_modal_open_with_error("telah dilampaui")
        self.assertFalse(
            _run_sync(
                lambda: Claim.objects.filter(
                    description="Ujian claim had lebih"
                ).exists()
            )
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
        self.assertTrue(_run_sync(lambda: Bonus.objects.filter(title="Ujian Modal Bonus").exists()))
        table_text = self.page.locator("#bonusTableWrap").inner_text()
        self.assertIn("Ujian Modal Bonus", table_text)

    def test_bonus_invalid_submit_keeps_modal_open(self):
        self._open_modal(reverse("bonus_list"), "Tambah")
        self._select_employee()
        self.page.locator("#modalContent select[name=category]").select_option("bonus")
        self.page.locator("#modalContent select[name=bonus_type]").select_option("annual")
        # Tajuk kosong: pelayan mesti tolak walaupun pelayar dibenarkan hantar.
        self.page.locator("#modalContent input[name=period]").fill("2026-02-01")
        self.page.locator("#modalContent input[name=amount]").fill("10.00")
        self.page.locator("#modalContent textarea[name=description]").fill(
            "Ujian bonus tiada tajuk"
        )
        self._disable_browser_validation()
        self._submit_modal()
        self._assert_modal_open_with_error("Medan ini diperlukan.")
        self.assertFalse(
            _run_sync(
                lambda: Bonus.objects.filter(
                    description="Ujian bonus tiada tajuk"
                ).exists()
            )
        )
        self.assertFalse(
            _run_sync(lambda: Bonus.objects.filter(amount=D("10.00")).exists())
        )
