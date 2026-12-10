"""Pengimport generik CSV/Excel. Lajur = nama medan model. Menyesuaikan diri dengan model sebenar projek."""
import csv
import io
from datetime import datetime
from decimal import Decimal, InvalidOperation

from django.apps import apps
from django.core.exceptions import ValidationError
from django.db import models, transaction

TARGETS = {
    "employees": {"label": "Pekerja", "candidates": [("core", "Employee")]},
    "attendance": {"label": "Kehadiran", "candidates": [("core", "Attendance"), ("core", "AttendanceRecord")]},
    "statutory": {"label": "Maklumat statutori pekerja", "candidates": [("statutory", "EmployeeStatutory")]},
}
EMP_ID_FIELDS = ("emp_no", "employee_no", "staff_no", "employee_id")
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y")
DATETIME_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%Y-%m-%dT%H:%M:%S")
TIME_FORMATS = ("%H:%M:%S", "%H:%M")
TRUE = {"1", "true", "ya", "y", "yes", "benar"}
FALSE = {"0", "false", "tidak", "t", "n", "no", "salah"}


class ImportError_(Exception):
    pass


def get_model(target):
    for app_label, name in TARGETS[target]["candidates"]:
        try:
            return apps.get_model(app_label, name)
        except LookupError:
            continue
    return None


def employee_id_field():
    Employee = apps.get_model("core", "Employee")
    names = {f.name for f in Employee._meta.get_fields()}
    for candidate in EMP_ID_FIELDS:
        if candidate in names:
            return candidate
    raise ImportError_("Model Employee tiada medan nombor pekerja (emp_no).")


def editable_fields(model):
    result = []
    for f in model._meta.get_fields():
        if not getattr(f, "concrete", False) or f.many_to_many or getattr(f, "auto_created", False):
            continue
        if not f.editable or isinstance(f, models.AutoField):
            continue
        if getattr(f, "auto_now", False) or getattr(f, "auto_now_add", False):
            continue
        result.append(f)
    return result


def column_info(model):
    rows = []
    for f in editable_fields(model):
        kind = type(f).__name__.replace("Field", "")
        if f.is_relation:
            kind = f"Rujukan {f.related_model.__name__}"
        required = not (f.null or f.blank or f.has_default())
        choices = ", ".join(str(k) for k, _ in f.choices) if f.choices else ""
        rows.append({"name": f.name, "kind": kind, "required": required, "choices": choices})
    return rows


def key_fields(target, model):
    names = {f.name for f in model._meta.get_fields()}
    if target == "employees":
        return [employee_id_field()]
    if target == "attendance" and {"employee", "date"} <= names:
        return ["employee", "date"]
    if target == "statutory":
        return ["employee"]
    return []


def read_rows(uploaded):
    name = uploaded.name.lower()
    data = uploaded.read()
    if name.endswith((".xlsx", ".xlsm")):
        try:
            from openpyxl import load_workbook
        except ImportError:
            raise ImportError_("Untuk fail Excel, pasang openpyxl: pip install openpyxl. Atau simpan sebagai CSV.")
        wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        table = []
        for row in wb.active.iter_rows(values_only=True):
            table.append(["" if c is None else (c.isoformat(sep=" ") if hasattr(c, "isoformat") else str(c)) for c in row])
    elif name.endswith((".csv", ".txt")):
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("latin-1")
        sample = text[:2048]
        delimiter = ";" if sample.count(";") > sample.count(",") else ","
        table = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    else:
        raise ImportError_("Format fail tidak disokong. Guna .csv atau .xlsx.")
    table = [r for r in table if any(str(c).strip() for c in r)]
    if len(table) < 2:
        raise ImportError_("Fail kosong atau tiada baris data.")
    headers = [h.strip().lower() for h in table[0]]
    rows = [{headers[i]: (str(r[i]).strip() if i < len(r) else "") for i in range(len(headers)) if headers[i]} for r in table[1:]]
    return headers, rows


def _parse(value, formats):
    for fmt in formats:
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    raise ValueError


def convert(field, raw):
    """Return (value, skip). skip=True bermakna sel kosong dan tidak perlu ditetapkan."""
    if raw == "":
        if field.null:
            return None, False
        if field.has_default():
            return None, True
        if field.blank and not field.is_relation and not isinstance(field, (models.DateField, models.TimeField, models.DecimalField, models.IntegerField, models.FloatField)):
            return "", False
        raise ValueError("diperlukan")
    if field.is_relation:
        related = field.related_model
        if related.__name__ == "Employee":
            return related.objects.get(**{employee_id_field(): raw}), False
        if related.__name__ == "Department":
            return related.objects.get(name__iexact=raw), False
        return related.objects.get(pk=raw), False
    if field.choices:
        for key, label in field.choices:
            if raw.lower() in (str(key).lower(), str(label).lower()):
                return key, False
        raise ValueError("pilihan sah: " + ", ".join(str(k) for k, _ in field.choices))
    if isinstance(field, models.BooleanField):
        low = raw.lower()
        if low in TRUE:
            return True, False
        if low in FALSE:
            return False, False
        raise ValueError("guna ya/tidak atau 1/0")
    if isinstance(field, models.DateTimeField):
        try:
            return _parse(raw, DATETIME_FORMATS + DATE_FORMATS), False
        except ValueError:
            raise ValueError("format tarikh/masa tidak sah")
    if isinstance(field, models.DateField):
        try:
            return _parse(raw, DATE_FORMATS + DATETIME_FORMATS).date(), False
        except ValueError:
            raise ValueError("format tarikh tidak sah (guna YYYY-MM-DD atau DD/MM/YYYY)")
    if isinstance(field, models.TimeField):
        try:
            return _parse(raw, TIME_FORMATS).time(), False
        except ValueError:
            raise ValueError("format masa tidak sah (HH:MM)")
    if isinstance(field, models.DecimalField):
        try:
            return Decimal(raw.upper().replace("RM", "").replace(",", "").strip()), False
        except InvalidOperation:
            raise ValueError("nombor tidak sah")
    if isinstance(field, models.IntegerField):
        try:
            return int(Decimal(raw)), False
        except (InvalidOperation, ValueError):
            raise ValueError("nombor bulat tidak sah")
    if isinstance(field, models.FloatField):
        try:
            return float(raw), False
        except ValueError:
            raise ValueError("nombor tidak sah")
    return raw, False


def validate_rows(target, rows, headers):
    model = get_model(target)
    if model is None:
        raise ImportError_(f"Model untuk '{target}' tiada dalam projek ini.")
    fields = {f.name: f for f in editable_fields(model)}
    keys = key_fields(target, model)
    unknown = [h for h in headers if h and h not in fields]
    results, seen = [], set()
    for idx, row in enumerate(rows, start=2):
        errors, values, lookup = [], {}, {}
        for name, field in fields.items():
            if name not in row:
                continue
            try:
                value, skip = convert(field, row[name])
            except (ValueError, field.related_model.DoesNotExist if field.is_relation else ValueError) as exc:
                errors.append(f"{name}: {exc if str(exc) else 'tidak dijumpai'}")
                continue
            except Exception as exc:
                errors.append(f"{name}: {exc}")
                continue
            if not skip:
                values[name] = value
        instance, created = None, True
        if keys and all(k in values and values[k] is not None for k in keys):
            lookup = {k: values[k] for k in keys}
            marker = tuple(str(v) for v in lookup.values())
            if marker in seen:
                errors.append("Baris pendua dalam fail (kunci sama).")
            seen.add(marker)
            instance = model.objects.filter(**lookup).first()
            created = instance is None
        elif keys:
            errors.append("Lajur kunci diperlukan: " + ", ".join(keys))
        if instance is None:
            instance = model()
        if not errors:
            for name, value in values.items():
                if not created and row.get(name, "") == "":
                    continue
                setattr(instance, name, value)
            try:
                instance.full_clean(validate_unique=False)
            except ValidationError as exc:
                for field_name, msgs in exc.message_dict.items():
                    errors.append(f"{field_name}: {' '.join(msgs)}")
        results.append({"line": idx, "created": created, "errors": errors, "instance": instance, "preview": row})
    return results, unknown, fields


def commit(results):
    created = updated = 0
    with transaction.atomic():
        for r in results:
            r["instance"].save()
            created += r["created"]
            updated += not r["created"]
    return created, updated


def template_csv(target):
    model = get_model(target)
    if model is None:
        raise ImportError_("Model tiada.")
    out = io.StringIO()
    csv.writer(out, lineterminator="\r\n").writerow([f.name for f in editable_fields(model)])
    return out.getvalue()
