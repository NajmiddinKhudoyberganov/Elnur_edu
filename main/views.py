from django.shortcuts import render
from .models import Teacher, Group


def home(request):
    return render(request, "main/home.html")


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