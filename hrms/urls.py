from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path("admin/", admin.site.urls),
    path("ess/", include("ess.urls")),
    path("governance/", include("governance.urls")),
    path("documents/", include("documents.urls")),
    path("onboarding/", include("onboarding.urls")),
    path("offboarding/", include("offboarding.urls")),
    path("appraisals/", include("appraisals.urls")),
    path("reports/", include("reports.urls")),
    path("rbac/", include("rbac.urls")),
    path("notifications/", include("notifications.urls")),
    path("payslips/", include("payslips.urls")),
    path("statutory/", include("statutory.urls")),
    path("import/", include("bulkimport.urls")),
    path("leave/", include("leaveplus.urls")),
    path("", include("core.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
