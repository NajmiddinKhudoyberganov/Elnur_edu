from django import forms
from django.contrib import admin
from django.db.models import F, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from import_export import fields, resources
from import_export.admin import ExportMixin

from .models import (
    Group,
    Payment,
    Schedule,
    Student,
    Subject,
    WeeklyResult,
)

UNIT_CHOICES = [("1000", "ming"), ("1000000", "mln"), ("1", "so'm")]


class ScheduleInline(admin.TabularInline):
    model = Schedule
    extra = 1


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ["name"]


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = ["name", "subject", "monthly_price_fmt"]
    list_filter = ["subject"]
    inlines = [ScheduleInline]

    @admin.display(description="Oylik narx")
    def monthly_price_fmt(self, obj):
        return f"{obj.monthly_price:,}".replace(",", " ")


class PaymentStatusFilter(admin.SimpleListFilter):
    title = "To'lov holati (shu oy)"
    parameter_name = "pay_status"

    def lookups(self, request, model_admin):
        return [
            ("debt", "Qarzdorlar"),
            ("today", "Bugun to'lov kuni"),
            ("soon", "3 kun ichida"),
        ]

    def queryset(self, request, queryset):
        value = self.value()
        if not value:
            return queryset
        today = timezone.localdate()
        month_start = today.replace(day=1)
        qs = (
            queryset.filter(is_active=True)
            .annotate(
                paid=Coalesce(
                    Sum("payments__amount", filter=Q(payments__for_month=month_start)), 0
                )
            )
            .filter(paid__lt=F("group__monthly_price"))
        )
        if value == "debt":
            return qs.filter(payment_day__lt=today.day)
        if value == "today":
            return qs.filter(payment_day=today.day)
        return qs.filter(payment_day__gt=today.day, payment_day__lte=today.day + 3)


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ["last_name", "first_name", "group", "parent_phone", "payment_day", "is_active"]
    list_filter = [PaymentStatusFilter, "group", "is_active"]
    search_fields = ["first_name", "last_name", "parent_phone"]


class WeeklyResultResource(resources.ModelResource):
    subject = fields.Field(attribute="student__group__subject__name", column_name="Fan")
    group = fields.Field(attribute="student__group__name", column_name="Guruh")
    last_name = fields.Field(attribute="student__last_name", column_name="Familiya")
    first_name = fields.Field(attribute="student__first_name", column_name="Ism")
    week_date = fields.Field(attribute="week_date", column_name="Sana")
    score = fields.Field(attribute="score", column_name="Ball")
    percent = fields.Field(column_name="Foiz")

    class Meta:
        model = WeeklyResult
        fields = ("subject", "group", "last_name", "first_name", "week_date", "score", "percent")
        export_order = ("subject", "group", "last_name", "first_name", "week_date", "score", "percent")

    def dehydrate_percent(self, obj):
        return obj.percent


@admin.register(WeeklyResult)
class WeeklyResultAdmin(ExportMixin, admin.ModelAdmin):
    resource_classes = [WeeklyResultResource]
    list_display = ["student", "group_name", "week_date", "score", "max_score", "percent"]
    list_filter = ["week_date", "student__group", "student__group__subject"]
    search_fields = ["student__first_name", "student__last_name"]
    autocomplete_fields = ["student"]

    @admin.display(description="Guruh")
    def group_name(self, obj):
        return obj.student.group


class AmountWidget(forms.MultiWidget):
    """Son + birlik (ming / mln / so'm)."""

    def __init__(self, attrs=None):
        widgets = [
            forms.NumberInput(attrs={"min": 0, "step": "any", "placeholder": "300", "style": "width:140px"}),
            forms.Select(choices=UNIT_CHOICES),
        ]
        super().__init__(widgets, attrs)

    def decompress(self, value):
        if value in (None, ""):
            return [None, "1000"]
        value = int(value)
        if value and value % 1000000 == 0:
            return [value // 1000000, "1000000"]
        if value and value % 1000 == 0:
            return [value // 1000, "1000"]
        return [value, "1"]


class AmountField(forms.MultiValueField):
    widget = AmountWidget

    def __init__(self, **kwargs):
        fields_ = (
            forms.DecimalField(min_value=0, decimal_places=3),
            forms.ChoiceField(choices=UNIT_CHOICES),
        )
        super().__init__(fields=fields_, require_all_fields=True, **kwargs)

    def compress(self, data_list):
        if not data_list:
            return None
        number, unit = data_list
        return int(number * int(unit))


class PaymentForm(forms.ModelForm):
    amount = AmountField(label="Summa")

    class Meta:
        model = Payment
        fields = "__all__"


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    form = PaymentForm
    list_display = ["student", "for_month", "amount_fmt", "method", "paid_date"]
    list_filter = ["for_month", "method", "student__group"]
    search_fields = ["student__first_name", "student__last_name"]
    autocomplete_fields = ["student"]

    @admin.display(description="Summa (so'm)", ordering="amount")
    def amount_fmt(self, obj):
        return f"{obj.amount:,}".replace(",", " ")