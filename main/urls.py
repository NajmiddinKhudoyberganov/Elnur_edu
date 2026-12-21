from django.urls import path
from django.views.generic import RedirectView

from . import views

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="debtors", permanent=False), name="dashboard"),
    path("qarzdorlar/", views.debtors, name="debtors"),
    path("qarzdorlar/excel/", views.debtors_export, name="debtors_export"),
    path("haftalik/excel/", views.weekly_export, name="weekly_export"),
    path("haftalik/kiritish/", views.weekly_bulk, name="weekly_bulk"),
    path("haftalik/ochirish/", views.weekly_delete, name="weekly_delete"),
    path("kirganlar/excel/", views.admissions_export, name="admissions_export"),
    path("kirganlar/ochirish/", views.admissions_delete_year, name="admissions_delete_year"),
    path("b/<str:key>/", views.crud_list, name="crud_list"),
    path("b/<str:key>/yangi/", views.crud_edit, name="crud_add"),
    path("b/<str:key>/<int:pk>/", views.crud_edit, name="crud_edit"),
    path("b/<str:key>/<int:pk>/ochirish/", views.crud_delete, name="crud_delete"),
]