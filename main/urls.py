from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("kurslar/", views.courses, name="courses"),
    path("kurslar/<int:pk>/", views.course_detail, name="course_detail"),
    path("ustozlar/", views.teachers, name="teachers"),
    path("jadval/", views.schedule, name="schedule"),
    path("elonlar/", views.announcements, name="announcements"),
    path("natijalar/", views.results, name="results"),
    path("yozilish/", views.enroll, name="enroll"),
    path("aloqa/", views.contact, name="contact"),
    path("qarzdorlar/", views.debtors, name="debtors"),
    path("qarzdorlar/excel/", views.debtors_export, name="debtors_export"),
]