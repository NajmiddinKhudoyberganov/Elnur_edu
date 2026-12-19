from django.urls import path
from django.views.generic import RedirectView
from . import views

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="debtors", permanent=False), name="dashboard"),
    path("qarzdorlar/", views.debtors, name="debtors"),
    path("qarzdorlar/excel/", views.debtors_export, name="debtors_export"),
]