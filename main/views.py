import io
from datetime import date

from django.contrib import messages
from django.db.models import FloatField, Q, Sum
from django.db.models.functions import Cast, Coalesce
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.safestring import mark_safe
from django.views.decorators.http import require_POST
from openpyxl import Workbook

from .decorators import manager_required
from .forms import (AdmissionForm, GroupForm, PaymentForm, StudentForm,
                    SubjectForm, WeeklyResultForm)
from .models import (Admission, Group, Payment, Student, Subject,
                     WeeklyResult)
from .templatetags.money import money

# ---------- Qarzdorlar ----------


def get_debtors(q="", group_id=None):
    students = (
        Student.objects.filter(is_active=True)
        .select_related("group", "group__subject")
        .annotate(paid=Coalesce(Sum("payments__amount"), 0))
    )
    if q:
        students = students.filter(
            Q(first_name__icontains=q)
            | Q(last_name__icontains=q)
            | Q(parent_phone__icontains=q)
        )
    if group_id:
        students = students.filter(group_id=group_id)

    rows = []
    for s in students:
        price = s.total_price
        if price <= 0:
            continue
        debt = price - s.paid
        if debt > 0:
            rows.append({"student": s, "group": s.group, "price": price,
                         "paid": s.paid, "debt": debt})
    rows.sort(key=lambda r: -r["debt"])
    return rows


def _debtor_filters(request):
    q = request.GET.get("q", "").strip()
    selected = request.GET.get("f", "")
    group_id = int(selected) if selected.isdigit() else None
    if group_id is None:
        selected = ""
    return q, selected, group_id


@manager_required
def debtors(request):
    q, selected, group_id = _debtor_filters(request)
    rows = get_debtors(q, group_id)
    return render(request, "main/debtors.html", {
        "rows": rows,
        "total": sum(r["debt"] for r in rows),
        "q": q,
        "selected": selected,
        "groups": Group.objects.select_related("subject"),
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
    q, _, group_id = _debtor_filters(request)
    wb = Workbook()
    ws = wb.active
    ws.title = "Qarzdorlar"
    ws.append(["Familiya", "Ism", "Guruh", "Ota-ona telefoni",
               "Yillik narx", "To'lagan", "Qolgan qarz"])
    for r in get_debtors(q, group_id):
        s = r["student"]
        ws.append([s.last_name, s.first_name, str(r["group"]), s.parent_phone,
                   r["price"], r["paid"], r["debt"]])
    return _xlsx_response(wb, "qarzdorlar.xlsx")


# ---------- Haftalik ball ----------


def _with_percent(qs):
    return qs.annotate(
        pct=Cast("score", FloatField()) * 100.0 / Cast("max_score", FloatField())
    )


# Topshirmaganlar eng pastda, qolganlari foiz bo'yicha, teng bo'lsa familiya
WEEKLY_ORDER = ["-submitted", "-pct", "student__last_name", "student__first_name"]


@manager_required
def weekly_export(request):
    wb = Workbook()
    ws = wb.active
    ws.title = "Haftalik ball"
    ws.append(["Fan", "Guruh", "Familiya", "Ism", "Sana", "Ball", "Maksimal", "Foiz"])
    qs = WeeklyResult.objects.select_related("student__group__subject")
    group = request.GET.get("f", "")
    if group.isdigit():
        qs = qs.filter(student__group_id=int(group))
    week = request.GET.get("w", "")
    if week:
        qs = qs.filter(week_date=week)
    qs = _with_percent(qs).order_by(*WEEKLY_ORDER)
    for w in qs:
        s = w.student
        if w.submitted:
            ball, foiz = w.score, w.percent
        else:
            ball, foiz = "Topshirmadi", ""
        ws.append([s.group.subject.name, s.group.name, s.last_name, s.first_name,
                   w.week_date.strftime("%d.%m.%Y"), ball, w.max_score, foiz])
    return _xlsx_response(wb, "haftalik_ball.xlsx")


@manager_required
def weekly_bulk(request):
    groups = Group.objects.select_related("subject")
    g = request.GET.get("g", "")
    group = groups.filter(pk=int(g)).first() if g.isdigit() else None

    try:
        week_date = date.fromisoformat(request.GET.get("d", ""))
    except ValueError:
        week_date = timezone.localdate()

    ctx = {"groups": groups, "group": group, "week_date": week_date}
    if not group:
        return render(request, "main/weekly_bulk.html", ctx)

    students = list(group.students.filter(is_active=True))

    if request.method == "POST":
        saved = 0
        bad = []
        for s in students:
            raw_score = request.POST.get(f"score_{s.pk}", "").strip()
            raw_max = request.POST.get(f"max_{s.pk}", "").strip()
            max_score = int(raw_max) if raw_max.isdigit() and int(raw_max) > 0 else 100

            if raw_score == "":
                score, submitted = 0, False
            elif raw_score.isdigit() and int(raw_score) <= max_score:
                score, submitted = int(raw_score), True
            else:
                bad.append(str(s))
                continue

            WeeklyResult.objects.update_or_create(
                student=s, week_date=week_date,
                defaults={"score": score, "max_score": max_score,
                          "submitted": submitted},
            )
            saved += 1

        if bad:
            messages.error(
                request,
                "Noto'g'ri ball (maksimaldan katta yoki raqam emas), saqlanmadi: "
                + ", ".join(bad),
            )
        if saved:
            messages.success(request, f"{saved} ta o'quvchi natijasi saqlandi")
        url = f"{reverse('weekly_bulk')}?g={group.pk}&d={week_date.isoformat()}"
        return redirect(url)

    existing = {
        r.student_id: r
        for r in WeeklyResult.objects.filter(student__in=students, week_date=week_date)
    }
    rows = []
    for s in students:
        r = existing.get(s.pk)
        rows.append({
            "student": s,
            "score": r.score if r and r.submitted else "",
            "max": r.max_score if r else 100,
            "saved": r is not None,
            "submitted": r.submitted if r else None,
        })
    ctx["rows"] = rows
    return render(request, "main/weekly_bulk.html", ctx)


@manager_required
@require_POST
def weekly_delete(request):
    try:
        week_date = date.fromisoformat(request.POST.get("w", ""))
    except ValueError:
        messages.error(request, "Avval haftani tanlang")
        return redirect("crud_list", key="weekly")

    qs = WeeklyResult.objects.filter(week_date=week_date)
    group = request.POST.get("f", "")
    if group.isdigit():
        qs = qs.filter(student__group_id=int(group))

    count, _ = qs.delete()
    messages.success(request, f"{count} ta natija o'chirildi")
    return redirect("crud_list", key="weekly")


# ---------- O'qishga kirganlar ----------


ADMISSION_SEARCH = ["first_name", "last_name", "university"]


@manager_required
def admissions_export(request):
    qs = Admission.objects.all()
    year = request.GET.get("y", "")
    if year.isdigit():
        qs = qs.filter(year=int(year))
    q = request.GET.get("q", "").strip()
    if q:
        cond = Q()
        for f in ADMISSION_SEARCH:
            cond |= Q(**{f"{f}__icontains": q})
        qs = qs.filter(cond)

    wb = Workbook()
    ws = wb.active
    ws.title = "O'qishga kirganlar"
    ws.append(["Familiya", "Ism", "Universitet", "Ball",
               "Grant / Kontrakt", "Ta'lim shakli", "Yil"])
    for a in qs:
        ws.append([a.last_name, a.first_name, a.university, float(a.score),
                   a.get_funding_display(), a.get_study_form_display(), a.year])
    return _xlsx_response(wb, "oqishga_kirganlar.xlsx")


@manager_required
@require_POST
def admissions_delete_year(request):
    year = request.POST.get("y", "")
    if year.isdigit():
        count, _ = Admission.objects.filter(year=int(year)).delete()
        messages.success(request, f"{year}-yil: {count} ta yozuv o'chirildi")
    else:
        messages.error(request, "Avval yilni tanlang")
    return redirect("crud_list", key="admissions")


# ---------- Ro'yxat / qo'shish / o'zgartirish / o'chirish ----------


def group_filter(prefix=""):
    return {
        "field": f"{prefix}group",
        "options": lambda: Group.objects.select_related("subject"),
        "label": "Hamma guruhlar",
    }


def paid_total(student):
    return student.payments.aggregate(s=Sum("amount"))["s"] or 0


def left_to_pay(student):
    return max(student.total_price - paid_total(student), 0)


def weekly_ball(o):
    if not o.submitted:
        return mark_safe('<span class="text-danger fw-bold">Topshirmadi</span>')
    return f"{o.score} / {o.max_score}"


def weekly_percent(o):
    return f"{o.percent}%" if o.submitted else "—"


SECTIONS = {
    "admissions": {
        "title": "O'qishga kirganlar", "one": "O'qishga kirgan",
        "model": Admission, "form": AdmissionForm,
        "qs": lambda: Admission.objects.all(),
        "search": ADMISSION_SEARCH,
        "export": "admissions_export",
        "placeholder": "Ism, familiya yoki universitet bo'yicha qidirish",
        "columns": [
            ("Talaba", lambda o: str(o)),
            ("Universitet", lambda o: o.university),
            ("Ball", lambda o: o.score),
            ("Grant / Kontrakt", lambda o: o.get_funding_display()),
            ("Ta'lim shakli", lambda o: o.get_study_form_display()),
            ("Yil", lambda o: str(o.year)),
        ],
    },
    "students": {
        "title": "O'quvchilar", "one": "O'quvchi",
        "model": Student, "form": StudentForm,
        "qs": lambda: Student.objects.select_related("group__subject"),
        "search": ["first_name", "last_name", "parent_phone"],
        "placeholder": "Ism, familiya yoki telefon bo'yicha qidirish",
        "filter": group_filter(""),
        "columns": [
            ("O'quvchi", lambda o: str(o)),
            ("Guruh", lambda o: str(o.group)),
            ("Telefon (ota-ona)", lambda o: o.parent_phone),
            ("Yillik narx", lambda o: money(o.total_price)),
            ("To'lagan", lambda o: money(paid_total(o))),
            ("Qolgan", lambda o: money(left_to_pay(o))),
        ],
    },
    "groups": {
        "title": "Guruhlar", "one": "Guruh",
        "model": Group, "form": GroupForm,
        "qs": lambda: Group.objects.select_related("subject"),
        "search": ["name", "subject__name"],
        "placeholder": "Guruh yoki fan nomi bo'yicha qidirish",
        "filter": {
            "field": "subject",
            "options": lambda: Subject.objects.all(),
            "label": "Hamma fanlar",
        },
        "columns": [
            ("Guruh", lambda o: o.name),
            ("Fan", lambda o: str(o.subject)),
            ("Yillik narx", lambda o: money(o.yearly_price)),
            ("O'quvchilar soni", lambda o: o.students.count()),
        ],
    },
    "subjects": {
        "title": "Fanlar", "one": "Fan",
        "model": Subject, "form": SubjectForm,
        "qs": lambda: Subject.objects.all(),
        "search": ["name"],
        "placeholder": "Fan nomi bo'yicha qidirish",
        "columns": [("Fan", lambda o: o.name)],
    },
    "payments": {
        "title": "To'lovlar", "one": "To'lov",
        "model": Payment, "form": PaymentForm,
        "qs": lambda: Payment.objects.select_related("student__group"),
        "search": ["student__first_name", "student__last_name", "student__parent_phone"],
        "placeholder": "O'quvchi ismi, familiyasi yoki telefon bo'yicha qidirish",
        "filter": group_filter("student__"),
        "columns": [
            ("O'quvchi", lambda o: str(o.student)),
            ("To'ladi", lambda o: money(o.amount)),
            ("To'langan sana", lambda o: o.paid_date.strftime("%d.%m.%Y")),
            ("Turi", lambda o: o.get_method_display()),
            ("Yillik narx", lambda o: money(o.student.total_price)),
            ("Qolgan qarz", lambda o: money(left_to_pay(o.student))),
        ],
    },
    "weekly": {
        "title": "Haftalik ball", "one": "Natija",
        "model": WeeklyResult, "form": WeeklyResultForm,
        "qs": lambda: _with_percent(
            WeeklyResult.objects.select_related("student__group")
        ),
        "order": WEEKLY_ORDER,
        "search": ["student__first_name", "student__last_name"],
        "placeholder": "O'quvchi ismi yoki familiyasi bo'yicha qidirish",
        "filter": group_filter("student__"),
        "export": "weekly_export",
        "bulk": True,
        "columns": [
            ("O'quvchi", lambda o: str(o.student)),
            ("Guruh", lambda o: str(o.student.group)),
            ("Sana", lambda o: o.week_date.strftime("%d.%m.%Y")),
            ("Ball", weekly_ball),
            ("Foiz", weekly_percent),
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
    qs = cfg["qs"]()

    q = request.GET.get("q", "").strip()
    if q and cfg.get("search"):
        cond = Q()
        for f in cfg["search"]:
            cond |= Q(**{f"{f}__icontains": q})
        qs = qs.filter(cond)

    flt = cfg.get("filter")
    selected = request.GET.get("f", "")
    filter_options = None
    if flt:
        filter_options = flt["options"]()
        if selected.isdigit():
            qs = qs.filter(**{flt["field"]: int(selected)})
        else:
            selected = ""

    week_options = None
    week = ""
    if key == "weekly":
        week_options = (
            WeeklyResult.objects.order_by("-week_date")
            .values_list("week_date", flat=True).distinct()
        )
        week = request.GET.get("w", "")
        if week:
            qs = qs.filter(week_date=week)

    year_options = None
    year = ""
    if key == "admissions":
        year_options = (
            Admission.objects.order_by("-year")
            .values_list("year", flat=True).distinct()
        )
        year = request.GET.get("y", "")
        if year.isdigit():
            qs = qs.filter(year=int(year))
        else:
            year = ""

    if cfg.get("order"):
        qs = qs.order_by(*cfg["order"])

    rows = [{"obj": o, "cells": [fn(o) for _, fn in cfg["columns"]]} for o in qs]
    return render(request, "main/crud_list.html", {
        "key": key, "cfg": cfg, "rows": rows,
        "headers": [h for h, _ in cfg["columns"]],
        "q": q, "selected": selected, "filter_options": filter_options,
        "filter_label": flt["label"] if flt else "",
        "week_options": week_options, "week": week,
        "year_options": year_options, "year": year,
        "count": len(rows),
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