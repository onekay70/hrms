"""Ujian untuk sidebar Unfold pada panel admin.

Setiap item sidebar mesti ada semakan izin ``view`` untuk modelnya.
Pengguna tanpa izin itu tidak boleh nampak pautan model berkenaan
dalam sidebar, termasuk dalam HTML halaman admin.
"""

from django.contrib import admin
from django.contrib.auth.models import Permission, User
from django.contrib.contenttypes.models import ContentType
from django.conf import settings
from django.test import RequestFactory, TestCase
from django.urls import reverse

from .models import Department, Employee


def _expected_perm(link):
    # Link sidebar bentuk /admin/<app_label>/<model_name>/
    parts = [part for part in str(link).split("/") if part]
    app_label, model_name = parts[1], parts[2]
    return f"{app_label}.view_{model_name}"


def _sidebar_items(request):
    navigation = admin.site.get_sidebar_list(request)
    return [item for group in navigation for item in group["items"]]


def _visible_links(user):
    request = RequestFactory().get("/admin/")
    request.user = user
    return [
        str(item["link"])
        for item in _sidebar_items(request)
        if item.get("has_permission")
    ]


def _all_configured_items():
    navigation = settings.UNFOLD["SIDEBAR"]["navigation"]
    return [item for group in navigation for item in group["items"]]


class UnfoldSidebarPermissionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.superuser = User.objects.create_superuser(
            username="admin-sidebar", password="test-only-password"
        )
        cls.limited_user = User.objects.create_user(
            username="staf-sidebar", password="test-only-password", is_staff=True
        )
        for model in (Employee, Department):
            content_type = ContentType.objects.get_for_model(model)
            permission = Permission.objects.get(
                content_type=content_type,
                codename=f"view_{model._meta.model_name}",
            )
            cls.limited_user.user_permissions.add(permission)
        cls.no_perm_user = User.objects.create_user(
            username="staf-tanpa-izin", password="test-only-password", is_staff=True
        )

    def test_every_sidebar_item_checks_its_view_permission(self):
        items = _all_configured_items()
        self.assertEqual(len(items), 29)
        for item in items:
            with self.subTest(link=str(item["link"])):
                self.assertIn("permission", item)
                permission_callback = item["permission"]
                self.assertTrue(callable(permission_callback))
                defaults = permission_callback.__defaults__ or ()
                self.assertEqual(defaults, (_expected_perm(item["link"]),))

    def test_limited_user_only_sees_links_with_view_permission(self):
        visible = _visible_links(self.limited_user)
        self.assertEqual(
            set(visible),
            {
                reverse("admin:core_employee_changelist"),
                reverse("admin:core_department_changelist"),
            },
        )

    def test_user_without_view_permission_sees_no_sidebar_links(self):
        self.assertEqual(_visible_links(self.no_perm_user), [])

    def test_superuser_sees_all_sidebar_links(self):
        visible = _visible_links(self.superuser)
        expected = {str(item["link"]) for item in _all_configured_items()}
        self.assertEqual(set(visible), expected)

    def test_admin_page_hides_forbidden_links_from_limited_user(self):
        self.client.force_login(self.limited_user)
        response = self.client.get(reverse("admin:index"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("admin:core_employee_changelist"))
        self.assertContains(response, reverse("admin:core_department_changelist"))
        self.assertNotContains(response, reverse("admin:core_payroll_changelist"))
        self.assertNotContains(response, reverse("admin:auth_user_changelist"))

    def test_admin_page_shows_all_links_to_superuser(self):
        self.client.force_login(self.superuser)
        response = self.client.get(reverse("admin:index"))
        self.assertEqual(response.status_code, 200)
        for item in _all_configured_items():
            with self.subTest(link=str(item["link"])):
                self.assertContains(response, str(item["link"]))
