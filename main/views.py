import io

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Q, Sum
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone
from openpyxl import Workbook

from .forms import EnrollmentForm, ContactForm
from .models import Teacher, Group, Course, Announcement, Result, Student

STATUS_LABELS = {
    "overdue": "Kechikkan",
    "today": "Bugun to'lov kuni",
    "soon": "3 kun ichida",
    "waiting": "Hali erta",
}
STATUS_ORDER = {"overdue": 0, "today": 1, "soon": 2, "waiting": 3}


def home(request):
    courses = Course.objects.filter(is_active=True)[:3]
    announcements = Announcement.objects.all()[:3]
    return render(request, "main/home.html", {
        "courses": courses,
        "announcements": announcements,
    })


def courses(request):
    courses = Course.objects.filter(is_active=True)
    return render(request, "main/courses.html", {"courses": courses})


def course_detail(request, pk):
    course = get_object_or_404(Course, pk=pk, is_active=True)
    return render(request, "main/course_detail.html", {"course": course})


def teachers(request):
    teachers = Teacher.objects.select_related("subject")
    return render(request, "main/teachers.html", {"teachers": teachers})


def schedule(request):
    groups = (
        Group.objects.select_related("subject", "teacher")
        .prefetch_related("schedules")
        .order_by("subject__name", "name")
    )
    return render(request, "main/schedule.html", {"groups": groups})


def announcements(request):
    items = Announcement.objects.all()
    return render(request, "main/announcements.html", {"announcements": items})


def results(request):
    items = Result.objects.filter(is_published=True)
    return render(request, "main/results.html", {"results": items})


def enroll(request):
    initial = {}
    if request.GET.get("course"):
        initial["course"] = request.GET["course"]
    form = EnrollmentForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Arizangiz qabul qilindi! Tez orada siz bilan bog'lanamiz.")
        return redirect("enroll")
    return render(request, "main/enroll.html", {"form": form})


def contact(request):
    form = ContactForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Xabaringiz yuborildi. Rahmat!")
        return redirect("contact")
    return render(request, "main/contact.html", {"form": form})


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


@staff_member_required
def debtors(request):
    rows = get_debtors()
    status = request.GET.get("status", "")
    if status in STATUS_LABELS:
        rows = [r for r in rows if r["status"] == status]
    return render(request, "main/debtors.html", {
        "rows": rows,
        "total": sum(r["debt"] for r in rows),
        "status": status,
        "statuses": STATUS_LABELS,
        "month": timezone.localdate(),
    })


@staff_member_required
def debtors_export(request):
    rows = get_debtors()
    status = request.GET.get("status", "")
    if status in STATUS_LABELS:
        rows = [r for r in rows if r["status"] == status]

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
    return responses