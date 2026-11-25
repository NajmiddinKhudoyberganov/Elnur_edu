from django.contrib import admin
from import_export import resources, fields
from import_export.admin import ExportMixin
from .models import Subject, Teacher, Group, Schedule, Student, WeeklyResult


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


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ["last_name", "first_name", "group", "parent_phone", "is_active"]
    list_filter = ["group", "is_active"]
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