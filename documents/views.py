import hashlib
from datetime import date, timedelta
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import FileResponse, HttpResponseForbidden
from django.shortcuts import render, redirect, get_object_or_404
from core.models import Employee
from ess.models import EmployeeProfile
from .models import EmployeeDocument, DocumentCategory, DocumentVersion, DocumentSignature, JobDocumentRequirement
from .forms import DocumentForm, DocumentVersionForm, JobDocumentRequirementForm


def is_hr(user):
    return user.is_superuser or user.groups.filter(name="HR Admin").exists()


def can_access_document(user, doc):
    if is_hr(user):
        return True
    profile = EmployeeProfile.objects.filter(user=user, employee=doc.employee).first()
    return bool(profile and not doc.is_confidential)


@login_required
def document_list(request):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    q, category, status = request.GET.get("q", ""), request.GET.get("category", ""), request.GET.get("status", "")
    docs = EmployeeDocument.objects.select_related("employee", "category")
    if q:
        docs = docs.filter(Q(title__icontains=q) | Q(employee__first_name__icontains=q) | Q(employee__last_name__icontains=q))
    if category:
        docs = docs.filter(category_id=category)
    if status == "expired":
        docs = docs.filter(expiry_date__lt=date.today())
    elif status == "expiring":
        docs = docs.filter(expiry_date__gte=date.today(), expiry_date__lte=date.today() + timedelta(days=60))
    elif status == "valid":
        docs = docs.filter(expiry_date__gt=date.today() + timedelta(days=60))
    return render(request, "documents/document_list.html", {"docs": docs, "categories": DocumentCategory.objects.filter(active=True), "q": q, "category": category, "status": status})


@login_required
def document_add(request):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    form = DocumentForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        doc = form.save(commit=False)
        doc.uploaded_by = request.user
        doc.version = 1
        doc.save()
        DocumentVersion.objects.create(document=doc, version_number=1, file=doc.file, issue_date=doc.issue_date, expiry_date=doc.expiry_date, notes=doc.notes, uploaded_by=request.user)
        messages.success(request, "Dokumen berjaya dimuat naik.")
        return redirect("documents:document_list")
    return render(request, "documents/document_form.html", {"form": form, "title": "Muat Naik Dokumen"})


@login_required
def document_edit(request, pk):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    doc = get_object_or_404(EmployeeDocument, pk=pk)
    form = DocumentForm(request.POST or None, request.FILES or None, instance=doc)
    if request.method == "POST" and form.is_valid():
        file_changed = "file" in form.changed_data
        doc = form.save(commit=False)
        if file_changed:
            doc.version += 1
        doc.save()
        if file_changed:
            DocumentVersion.objects.create(document=doc, version_number=doc.version, file=doc.file, issue_date=doc.issue_date, expiry_date=doc.expiry_date, notes=doc.notes, uploaded_by=request.user)
        messages.success(request, "Dokumen berjaya dikemas kini.")
        return redirect("documents:document_list")
    return render(request, "documents/document_form.html", {"form": form, "title": "Edit Dokumen"})


@login_required
def document_delete(request, pk):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    doc = get_object_or_404(EmployeeDocument, pk=pk)
    if request.method == "POST":
        doc.file.delete(save=False)
        doc.delete()
        messages.success(request, "Dokumen telah dipadam.")
    return redirect("documents:document_list")


@login_required
def document_new_version(request, pk):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    doc = get_object_or_404(EmployeeDocument, pk=pk)
    form = DocumentVersionForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        new_version = doc.version + 1
        version = form.save(commit=False)
        version.document = doc
        version.version_number = new_version
        version.uploaded_by = request.user
        version.save()
        doc.file = version.file
        doc.issue_date = version.issue_date
        doc.expiry_date = version.expiry_date
        doc.version = new_version
        doc.save()
        messages.success(request, f"Versi {new_version} berjaya dimuat naik.")
        return redirect("documents:document_history", pk=doc.pk)
    return render(request, "documents/version_form.html", {"form": form, "document": doc})


@login_required
def document_history(request, pk):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    doc = get_object_or_404(EmployeeDocument, pk=pk)
    return render(request, "documents/document_history.html", {"document": doc, "versions": doc.versions.all()})


@login_required
def expiring_documents(request):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    docs = EmployeeDocument.objects.select_related("employee", "category").filter(expiry_date__lte=date.today() + timedelta(days=60)).order_by("expiry_date")
    return render(request, "documents/expiring.html", {"docs": docs, "today": date.today()})


@login_required
def my_documents(request):
    profile = EmployeeProfile.objects.filter(user=request.user).first()
    if not profile:
        return render(request, "documents/not_linked.html")
    docs = profile.employee.documents.filter(is_confidential=False).select_related("category")
    return render(request, "documents/my_documents.html", {"docs": docs, "employee": profile.employee})


@login_required
def document_download(request, pk):
    doc = get_object_or_404(EmployeeDocument.objects.select_related("employee"), pk=pk)
    if not can_access_document(request.user, doc):
        return HttpResponseForbidden("Anda tiada akses kepada dokumen ini.")
    return FileResponse(doc.file.open("rb"), as_attachment=True, filename=doc.file.name.split("/")[-1])


@login_required
def version_download(request, pk):
    version = get_object_or_404(DocumentVersion.objects.select_related("document__employee"), pk=pk)
    if not can_access_document(request.user, version.document):
        return HttpResponseForbidden("Anda tiada akses kepada dokumen ini.")
    return FileResponse(version.file.open("rb"), as_attachment=True, filename=version.file.name.split("/")[-1])


@login_required
def document_sign(request, pk):
    doc = get_object_or_404(EmployeeDocument.objects.select_related("employee"), pk=pk)
    profile = EmployeeProfile.objects.filter(user=request.user, employee=doc.employee).first()
    if not profile or doc.is_confidential:
        return HttpResponseForbidden("Anda tiada akses kepada dokumen ini.")
    if not doc.requires_signature:
        messages.info(request, "Dokumen ini tidak memerlukan tandatangan.")
        return redirect("documents:my_documents")
    if doc.is_signed:
        messages.info(request, "Anda sudah menandatangani versi semasa dokumen ini.")
        return redirect("documents:my_documents")
    if request.method == "POST":
        signed_name = request.POST.get("signed_name", "").strip()
        consent = request.POST.get("consent")
        if not signed_name or not consent:
            messages.error(request, "Sila masukkan nama dan tandakan persetujuan.")
        else:
            with doc.file.open("rb") as fh:
                file_hash = hashlib.sha256(fh.read()).hexdigest()
            DocumentSignature.objects.create(
                document=doc, employee=doc.employee, version_number=doc.version,
                signed_by=request.user, signed_name=signed_name,
                ip_address=request.META.get("REMOTE_ADDR"), file_hash=file_hash,
            )
            messages.success(request, "Dokumen berjaya ditandatangani.")
            return redirect("documents:my_documents")
    return render(request, "documents/sign_document.html", {"document": doc})


@login_required
def requirement_list(request):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    requirements = JobDocumentRequirement.objects.select_related("category")
    return render(request, "documents/requirement_list.html", {"requirements": requirements})


@login_required
def requirement_form(request, pk=None):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    requirement = get_object_or_404(JobDocumentRequirement, pk=pk) if pk else None
    form = JobDocumentRequirementForm(request.POST or None, instance=requirement)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Dokumen wajib jawatan berjaya disimpan.")
        return redirect("documents:requirement_list")
    return render(request, "documents/requirement_form.html", {"form": form, "title": "Edit Dokumen Wajib" if requirement else "Tambah Dokumen Wajib"})


@login_required
def requirement_delete(request, pk):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    requirement = get_object_or_404(JobDocumentRequirement, pk=pk)
    if request.method == "POST":
        requirement.delete()
        messages.success(request, "Dokumen wajib telah dipadam.")
    return redirect("documents:requirement_list")


@login_required
def compliance_list(request):
    if not is_hr(request.user):
        return HttpResponseForbidden("Akses hanya untuk HR Admin.")
    employees = Employee.objects.filter(status__in=["active", "probation"]).select_related("department")
    requirements = JobDocumentRequirement.objects.select_related("category")
    by_job = {}
    for req in requirements:
        by_job.setdefault(req.job_title, []).append(req)
    rows = []
    today = date.today()
    for emp in employees:
        reqs = by_job.get(emp.job_title, [])
        items = []
        for req in reqs:
            doc = emp.documents.filter(category=req.category).order_by("-version").first()
            if not doc:
                status = "missing"
            elif doc.expiry_date and doc.expiry_date < today:
                status = "expired"
            else:
                status = "valid"
            items.append({"requirement": req, "document": doc, "status": status})
        if items:
            rows.append({"employee": emp, "items": items})
    return render(request, "documents/compliance_list.html", {"rows": rows})
