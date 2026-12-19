import io

from django.db.models import Q, Sum
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from openpyxl import Workbook

from .decorators import manager_required
from .models import Enrollment, Group, Payment, Student

STATUS_LABELS = {
    "overdue": "Kechikkan",
    "today": "Bugun to'lov kuni",
    "soon": "3 kun ichida",
    "waiting": "Hali erta",
}
STATUS_ORDER = {"overdue": 0, "today": 1, "soon": 2, "waiting": 3}


def get_debtors():
    """Shu oy uchun to'lamagan yoki to'liq to'lamagan o'quvchilar."""
    today = timezone.localdate()
    month_start = today.replace(day=1)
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
        if debt <= 0:
            continue
        diff = s.payment_day - today.day
        if diff < 0:
            status = "overdue"
        elif diff == 0:
            status = "today"
        elif diff <= 3:
            status = "soon"
        else:
            status = "waiting"
        rows.append({
            "student": s,
            "group": s.group,
            "price": s.group.monthly_price,
            "paid": s.paid,
            "debt": debt,
            "status": status,
            "status_label": STATUS_LABELS[status],
        })
    rows.sort(key=lambda r: (STATUS_ORDER[r["status"]], r["student"].last_name))
    return rows


def filter_rows(request):
    rows = get_debtors()
    status = request.GET.get("status", "")
    if status in STATUS_LABELS:
        rows = [r for r in rows if r["status"] == status]
    else:
        status = ""
    return rows, status


@manager_required
def dashboard(request):
    today = timezone.localdate()
    month_start = today.replace(day=1)
    rows = get_debtors()
    income = Payment.objects.filter(for_month=month_start).aggregate(s=Sum("amount"))["s"] or 0
    context = {
        "today": today,
        "students_count": Student.objects.filter(is_active=True).count(),
        "groups_count": Group.objects.count(),
        "income": income,
        "debtors_count": len(rows),
        "debt_total": sum(r["debt"] for r in rows),
        "new_enrollments": Enrollment.objects.filter(status="new").count(),
        "urgent": [r for r in rows if r["status"] in ("overdue", "today")][:8],
    }
    return render(request, "main/dashboard.html", context)


@manager_required
def debtors(request):
    rows, status = filter_rows(request)
    return render(request, "main/debtors.html", {
        "rows": rows,
        "total": sum(r["debt"] for r in rows),
        "status": status,
        "statuses": STATUS_LABELS,
        "month": timezone.localdate(),
    })


@manager_required
def debtors_export(request):
    rows, _ = filter_rows(request)

    wb = Workbook()
    ws = wb.active
    ws.title = "Qarzdorlar"
    ws.append(["Familiya", "Ism", "Guruh", "Ota-ona telefoni", "To'lov kuni",
               "Oylik narx", "To'lagan", "Qarz", "Holat"])
    for r in rows:
        s = r["student"]
        ws.append([s.last_name, s.first_name, str(r["group"]), s.parent_phone,
                   s.payment_day, r["price"], r["paid"], r["debt"], r["status_label"]])

    buf = io.BytesIO()
    wb.save(buf)
    response = HttpResponse(
        buf.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = 'attachment; filename="qarzdorlar.xlsx"'
    return response