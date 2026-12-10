import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render

from hrcommon.utils import is_hr
from . import importer
from .models import ImportJob


def hr_only(view):
    @login_required
    def wrapper(request, *args, **kwargs):
        if not is_hr(request.user):
            return HttpResponseForbidden("Akses hanya untuk HR Admin.")
        return view(request, *args, **kwargs)
    wrapper.__name__ = view.__name__
    return wrapper


def _log(request, text):
    try:
        from governance.models import AuditLog
        AuditLog.objects.create(user=request.user, action="create", model_name="Import Pukal", description=text,
                                ip_address=request.META.get("REMOTE_ADDR"))
    except Exception:
        pass


@hr_only
def index(request):
    targets = []
    for key, meta in importer.TARGETS.items():
        targets.append({"key": key, "label": meta["label"], "available": importer.get_model(key) is not None})
    return render(request, "bulkimport/index.html", {"targets": targets, "jobs": ImportJob.objects.all()[:15]})


@hr_only
def guide(request, target):
    if target not in importer.TARGETS or importer.get_model(target) is None:
        messages.error(request, "Sasaran import tidak tersedia.")
        return redirect("bulkimport:index")
    model = importer.get_model(target)
    return render(request, "bulkimport/guide.html", {"target": target, "label": importer.TARGETS[target]["label"],
                                                     "columns": importer.column_info(model), "keys": importer.key_fields(target, model)})


@hr_only
def template(request, target):
    if target not in importer.TARGETS:
        return redirect("bulkimport:index")
    try:
        content = importer.template_csv(target)
    except importer.ImportError_ as exc:
        messages.error(request, str(exc))
        return redirect("bulkimport:index")
    response = HttpResponse(content, content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="templat_{target}.csv"'
    return response


@hr_only
def upload(request, target):
    if target not in importer.TARGETS:
        return redirect("bulkimport:index")
    if request.method == "POST" and request.FILES.get("file"):
        try:
            headers, rows = importer.read_rows(request.FILES["file"])
            importer.validate_rows(target, rows, headers)
        except importer.ImportError_ as exc:
            messages.error(request, str(exc))
            return redirect("bulkimport:guide", target=target)
        job = ImportJob.objects.create(user=request.user, target=target, filename=request.FILES["file"].name,
                                       headers_json=json.dumps(headers), rows_json=json.dumps(rows))
        return redirect("bulkimport:preview", pk=job.pk)
    return redirect("bulkimport:guide", target=target)


def _results(job):
    headers, rows = json.loads(job.headers_json), json.loads(job.rows_json)
    return importer.validate_rows(job.target, rows, headers)


@hr_only
def preview(request, pk):
    job = get_object_or_404(ImportJob, pk=pk)
    try:
        results, unknown, fields = _results(job)
    except importer.ImportError_ as exc:
        messages.error(request, str(exc))
        return redirect("bulkimport:index")
    error_count = sum(1 for r in results if r["errors"])
    return render(request, "bulkimport/preview.html", {
        "job": job, "label": importer.TARGETS[job.target]["label"], "results": results[:300], "total": len(results),
        "error_count": error_count, "new_count": sum(1 for r in results if r["created"] and not r["errors"]),
        "update_count": sum(1 for r in results if not r["created"] and not r["errors"]), "unknown": unknown,
    })


@hr_only
def run(request, pk):
    job = get_object_or_404(ImportJob, pk=pk)
    if request.method != "POST" or job.status == "committed":
        return redirect("bulkimport:preview", pk=pk)
    results, unknown, fields = _results(job)
    if any(r["errors"] for r in results):
        messages.error(request, "Import dibatalkan: masih ada ralat.")
        return redirect("bulkimport:preview", pk=pk)
    created, updated = importer.commit(results)
    job.status = "committed"
    job.summary = f"{created} baharu, {updated} dikemas kini"
    job.save()
    _log(request, f"Import {job.target}: {job.summary} ({job.filename})")
    messages.success(request, f"Import selesai: {job.summary}.")
    return redirect("bulkimport:index")
