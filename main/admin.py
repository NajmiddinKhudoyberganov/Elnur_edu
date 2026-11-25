from django.contrib import admin
from .models import Subject, Teacher, Group, Schedule, Student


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