from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("ustozlar/", views.teachers, name="teachers"),
    path("jadval/", views.schedule, name="schedule"),
]