from django.contrib import messages
from django.shortcuts import render, get_object_or_404, redirect

from .forms import EnrollmentForm, ContactForm
from .models import Teacher, Group, Course, Announcement, Result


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