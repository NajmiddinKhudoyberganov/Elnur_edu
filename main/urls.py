from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("qarzdorlar/", views.debtors, name="debtors"),
    path("qarzdorlar/excel/", views.debtors_export, name="debtors_export"),
]