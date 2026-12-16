from django.contrib import admin
from django.db.models import F, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from import_export import fields, resources
from import_export.admin import ExportMixin

from .models import (
    Announcement,
    ContactMessage,
    Course,
    Enrollment,
    Group,
    Payment,
    Result,
    Schedule,
    Student,
    Subject,
    Teacher,
    WeeklyResult,
)


class ScheduleInline(admin.TabularInline):
    model = Schedule
    extra = 1


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ["name"]


@admin.register(Teacher)
class TeacherAdmin(admin.ModelAdmin):
    list_display = ["last_name", "first_name", "subject", "experience"]


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = ["name", "subject", "teacher", "monthly_price"]
    list_filter = ["subject"]
    inlines = [ScheduleInline]


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ["name", "price", "duration", "is_active"]
    list_filter = ["is_active"]
    search_fields = ["name"]


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ["title", "created"]
    search_fields = ["title"]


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


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ["student", "for_month", "amount", "method", "paid_date"]
    list_filter = ["for_month", "method", "student__group"]
    search_fields = ["student__first_name", "student__last_name"]
    autocomplete_fields = ["student"]


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ["name", "phone", "course", "status", "created"]
    list_filter = ["status", "course"]
    search_fields = ["name", "phone"]


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ["name", "phone", "created", "is_read"]
    list_filter = ["is_read"]


@admin.register(Result)
class ResultAdmin(admin.ModelAdmin):
    list_display = ["student_name", "exam", "score", "university", "year", "is_published"]
    list_filter = ["year", "exam", "is_published"]
    search_fields = ["student_name", "university"]