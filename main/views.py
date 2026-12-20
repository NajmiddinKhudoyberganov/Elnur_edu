import io

from django.contrib import messages
from django.db.models import Q, Sum
from django.db.models.functions import Coalesce
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from openpyxl import Workbook

from .decorators import manager_required
from .forms import (GroupForm, PaymentForm, StudentForm, SubjectForm,
                    WeeklyResultForm, month_label)
from .models import Group, Payment, Student, Subject, WeeklyResult
from .templatetags.money import money

# ---------- Qarzdorlar ----------


def get_debtors():
    month_start = timezone.localdate().replace(day=1)
    students = (
        Student.objects.filter(is_active=True, group__monthly_price__gt=0)
        .select_related("group", "group__subject")
        .annotate(
            paid=Coalesce(
                Sum("payments__amount", filter=Q(payments__for_month=month_start)), 0
            )
        )
    )
    rows = []
    for s in students:
        debt = s.group.monthly_price - s.paid
        if debt > 0:
            rows.append({"student": s, "group": s.group, "paid": s.paid, "debt": debt})
    rows.sort(key=lambda r: r["student"].last_name)
    return rows


@manager_required
def debtors(request):
    rows = get_debtors()
    return render(request, "main/debtors.html", {
        "rows": rows,
        "total": sum(r["debt"] for r in rows),
        "month": timezone.localdate(),
    })


def _xlsx_response(wb, filename):
    buf = io.BytesIO()
    wb.save(buf)
    response = HttpResponse(
        buf.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@manager_required
def debtors_export(request):
    wb = Workbook()
    ws = wb.active
    ws.title = "Qarzdorlar"
    ws.append(["Familiya", "Ism", "Guruh", "Ota-ona telefoni", "To'lagan", "Qarz"])
    for r in get_debtors():
        s = r["student"]
        ws.append([s.last_name, s.first_name, str(r["group"]), s.parent_phone,
                   r["paid"], r["debt"]])
    return _xlsx_response(wb, "qarzdorlar.xlsx")


@manager_required
def weekly_export(request):
    wb = Workbook()
    ws = wb.active
    ws.title = "Haftalik ball"
    ws.append(["Fan", "Guruh", "Familiya", "Ism", "Sana", "Ball", "Maksimal", "Foiz"])
    qs = WeeklyResult.objects.select_related("student__group__subject")
    for w in qs:
        s = w.student
        ws.append([s.group.subject.name, s.group.name, s.last_name, s.first_name,
                   w.week_date.strftime("%d.%m.%Y"), w.score, w.max_score, w.percent])
    return _xlsx_response(wb, "haftalik_ball.xlsx")


# ---------- Ro'yxat / qo'shish / o'zgartirish / o'chirish ----------

SECTIONS = {
    "students": {
        "title": "O'quvchilar", "one": "O'quvchi",
        "model": Student, "form": StudentForm,
        "qs": lambda: Student.objects.select_related("group__subject"),
        "columns": [
            ("O'quvchi", lambda o: str(o)),
            ("Guruh", lambda o: str(o.group)),
            ("Ota-ona telefoni", lambda o: o.parent_phone),
            ("To'lov kuni", lambda o: f"{o.payment_day}-kun"),
            ("Holat", lambda o: "O'qiyapti" if o.is_active else "Ketgan"),
        ],
    },
    "groups": {
        "title": "Guruhlar", "one": "Guruh",
        "model": Group, "form": GroupForm,
        "qs": lambda: Group.objects.select_related("subject"),
        "columns": [
            ("Guruh", lambda o: o.name),
            ("Fan", lambda o: str(o.subject)),
            ("Oylik narx", lambda o: money(o.monthly_price)),
            ("O'quvchilar soni", lambda o: o.students.count()),
        ],
    },
    "subjects": {
        "title": "Fanlar", "one": "Fan",
        "model": Subject, "form": SubjectForm,
        "qs": lambda: Subject.objects.all(),
        "columns": [("Fan", lambda o: o.name)],
    },
    "payments": {
        "title": "To'lovlar", "one": "To'lov",
        "model": Payment, "form": PaymentForm,
        "qs": lambda: Payment.objects.select_related("student__group"),
        "columns": [
            ("O'quvchi", lambda o: str(o.student)),
            ("Summa", lambda o: money(o.amount)),
            ("Qaysi oy uchun", lambda o: month_label(o.for_month)),
            ("To'langan sana", lambda o: o.paid_date.strftime("%d.%m.%Y")),
            ("Turi", lambda o: o.get_method_display()),
        ],
    },
    "weekly": {
        "title": "Haftalik ball", "one": "Natija",
        "model": WeeklyResult, "form": WeeklyResultForm,
        "qs": lambda: WeeklyResult.objects.select_related("student__group"),
        "export": "weekly_export",
        "columns": [
            ("O'quvchi", lambda o: str(o.student)),
            ("Guruh", lambda o: str(o.student.group)),
            ("Sana", lambda o: o.week_date.strftime("%d.%m.%Y")),
            ("Ball", lambda o: f"{o.score} / {o.max_score}"),
            ("Foiz", lambda o: f"{o.percent}%"),
        ],
    },
}


def _section(key):
    if key not in SECTIONS:
        raise Http404
    return SECTIONS[key]


@manager_required
def crud_list(request, key):
    cfg = _section(key)
    rows = []
    for obj in cfg["qs"]():
        rows.append({"obj": obj, "cells": [fn(obj) for _, fn in cfg["columns"]]})
    return render(request, "main/crud_list.html", {
        "key": key, "cfg": cfg, "rows": rows,
        "headers": [h for h, _ in cfg["columns"]],
    })


@manager_required
def crud_edit(request, key, pk=None):
    cfg = _section(key)
    obj = get_object_or_404(cfg["model"], pk=pk) if pk else None
    form = cfg["form"](request.POST or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Saqlandi")
        return redirect("crud_list", key=key)
    return render(request, "main/crud_form.html", {
        "key": key, "cfg": cfg, "form": form, "obj": obj,
    })


@manager_required
def crud_delete(request, key, pk):
    cfg = _section(key)
    obj = get_object_or_404(cfg["model"], pk=pk)
    if request.method == "POST":
        obj.delete()
        messages.success(request, "O'chirildi")
        return redirect("crud_list", key=key)
    return render(request, "main/crud_delete.html", {"key": key, "cfg": cfg, "obj": obj})