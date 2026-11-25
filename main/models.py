from django.db import models


class Subject(models.Model):
    name = models.CharField("Fan", max_length=100)

    class Meta:
        verbose_name = "Fan"
        verbose_name_plural = "Fanlar"

    def __str__(self):
        return self.name


class Teacher(models.Model):
    first_name = models.CharField("Ism", max_length=100)
    last_name = models.CharField("Familiya", max_length=100)
    subject = models.ForeignKey(Subject, on_delete=models.SET_NULL, null=True, verbose_name="Fan")
    experience = models.PositiveIntegerField("Tajriba (yil)", default=0)
    photo = models.ImageField("Rasm", upload_to="teachers/", blank=True)
    bio = models.TextField("Qisqa ma'lumot", blank=True)

    class Meta:
        verbose_name = "Ustoz"
        verbose_name_plural = "Ustozlar"

    def __str__(self):
        return f"{self.last_name} {self.first_name}"


class Group(models.Model):
    name = models.CharField("Guruh nomi", max_length=100)
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, verbose_name="Fan")
    teacher = models.ForeignKey(Teacher, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Ustoz")
    monthly_price = models.PositiveIntegerField("Oylik narx (so'm)", default=0)

    class Meta:
        verbose_name = "Guruh"
        verbose_name_plural = "Guruhlar"

    def __str__(self):
        return f"{self.subject} - {self.name}"


class Schedule(models.Model):
    WEEKDAYS = [
        (1, "Dushanba"), (2, "Seshanba"), (3, "Chorshanba"),
        (4, "Payshanba"), (5, "Juma"), (6, "Shanba"), (7, "Yakshanba"),
    ]
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="schedules", verbose_name="Guruh")
    weekday = models.PositiveSmallIntegerField("Hafta kuni", choices=WEEKDAYS)
    start_time = models.TimeField("Boshlanishi")
    end_time = models.TimeField("Tugashi")
    room = models.CharField("Xona", max_length=50, blank=True)

    class Meta:
        verbose_name = "Dars jadvali"
        verbose_name_plural = "Dars jadvallari"
        ordering = ["weekday", "start_time"]

    def __str__(self):
        return f"{self.group} - {self.get_weekday_display()} {self.start_time:%H:%M}"


class Student(models.Model):
    first_name = models.CharField("Ism", max_length=100)
    last_name = models.CharField("Familiya", max_length=100)
    phone = models.CharField("Telefon", max_length=20, blank=True)
    parent_phone = models.CharField("Ota-ona telefoni", max_length=20)
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="students", verbose_name="Guruh")
    is_active = models.BooleanField("O'qiyapti", default=True)

    class Meta:
        verbose_name = "O'quvchi"
        verbose_name_plural = "O'quvchilar"
        ordering = ["last_name", "first_name"]

    def __str__(self):
        return f"{self.last_name} {self.first_name}"
class WeeklyResult(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="weekly_results", verbose_name="O'quvchi")
    week_date = models.DateField("Hafta sanasi")
    score = models.PositiveIntegerField("Ball")
    max_score = models.PositiveIntegerField("Maksimal ball", default=100)
    comment = models.CharField("Izoh", max_length=255, blank=True)

    class Meta:
        verbose_name = "Haftalik natija"
        verbose_name_plural = "Haftalik natijalar"
        ordering = ["-week_date", "student"]
        constraints = [
            models.UniqueConstraint(fields=["student", "week_date"], name="unique_student_week"),
        ]

    @property
    def percent(self):
        if not self.max_score:
            return 0
        return round(self.score * 100 / self.max_score, 1)

    def __str__(self):
        return f"{self.student} - {self.week_date} - {self.score}"