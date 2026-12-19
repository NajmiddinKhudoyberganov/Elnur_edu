import io

from django.db.models import Q, Sum
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from openpyxl import Workbook

from .decorators import manager_required
from .models import Student


def get_debtors():
    """Shu oy uchun to'lamagan yoki to'liq to'lamagan o'quvchilar."""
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
            rows.append({
                "student": s,
                "group": s.group,
                "paid": s.paid,
                "debt": debt,
            })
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


@manager_required
def debtors_export(request):
    rows = get_debtors()

    wb = Workbook()
    ws = wb.active
    ws.title = "Qarzdorlar"
    ws.append(["Familiya", "Ism", "Guruh", "Ota-ona telefoni", "To'lagan", "Qarz"])
    for r in rows:
        s = r["student"]
        ws.append([s.last_name, s.first_name, str(r["group"]), s.parent_phone, r["paid"], r["debt"]])

    buf = io.BytesIO()
    wb.save(buf)
    response = HttpResponse(
        buf.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = 'attachment; filename="qarzdorlar.xlsx"'
    return response