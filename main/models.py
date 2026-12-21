from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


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
    yearly_price = models.PositiveIntegerField("Yillik narx (so'm)", default=0)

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
    parent_phone = models.CharField("Ota-ona telefoni", max_length=20)
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="students", verbose_name="Guruh")
    is_active = models.BooleanField("O'qiyapti", default=True)
    payment_day = models.PositiveSmallIntegerField(
        "To'lov kuni (oyning nechasi)",
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(28)],
    )

    class Meta:
        verbose_name = "O'quvchi"
        verbose_name_plural = "O'quvchilar"
        ordering = ["last_name", "first_name"]

    @property
    def total_price(self):
        return self.group.yearly_price

    def __str__(self):
        return f"{self.last_name} {self.first_name}"


class WeeklyResult(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="weekly_results", verbose_name="O'quvchi")
    week_date = models.DateField("Hafta sanasi")
    submitted = models.BooleanField("Topshirdi", default=True)
    score = models.PositiveIntegerField("Ball", default=0)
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
        if not self.submitted or not self.max_score:
            return 0
        return round(self.score * 100 / self.max_score, 1)

    def __str__(self):
        return f"{self.student} - {self.week_date} - {self.score}"


class Payment(models.Model):
    METHODS = [("cash", "Naqd"), ("card", "Karta")]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="payments", verbose_name="O'quvchi")
    amount = models.PositiveIntegerField("Summa (so'm)")
    paid_date = models.DateField("To'langan sana", default=timezone.localdate)
    for_month = models.DateField("Qaysi oy uchun", help_text="Oyning 1-sanasini kiriting, masalan 2026-11-01")
    method = models.CharField("To'lov turi", max_length=10, choices=METHODS, default="cash")
    comment = models.CharField("Izoh", max_length=255, blank=True)

    class Meta:
        verbose_name = "To'lov"
        verbose_name_plural = "To'lovlar"
        ordering = ["-paid_date"]

    def __str__(self):
        return f"{self.student} - {self.for_month:%Y-%m} - {self.amount}"


class Course(models.Model):
    name = models.CharField("Kurs nomi", max_length=150)
    description = models.TextField("Tavsif", blank=True)
    image = models.ImageField("Rasm", upload_to="courses/", blank=True)
    price = models.PositiveIntegerField("Narx (so'm/oy)", default=0)
    duration = models.CharField("Davomiyligi", max_length=50, blank=True, help_text="Masalan: 6 oy")
    is_active = models.BooleanField("Saytda ko'rsatilsin", default=True)

    class Meta:
        verbose_name = "Kurs"
        verbose_name_plural = "Kurslar"

    def __str__(self):
        return self.name


class Announcement(models.Model):
    title = models.CharField("Sarlavha", max_length=200)
    text = models.TextField("Matn")
    created = models.DateTimeField("Sana", default=timezone.now)

    class Meta:
        verbose_name = "E'lon"
        verbose_name_plural = "E'lonlar"
        ordering = ["-created"]

    def __str__(self):
        return self.title


class Enrollment(models.Model):
    STATUSES = [
        ("new", "Yangi"),
        ("contacted", "Bog'lanildi"),
        ("accepted", "Qabul qilindi"),
        ("rejected", "Rad etildi"),
    ]

    name = models.CharField("Ism", max_length=100)
    phone = models.CharField("Telefon", max_length=20)
    course = models.ForeignKey(Course, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Kurs")
    status = models.CharField("Holat", max_length=10, choices=STATUSES, default="new")
    created = models.DateTimeField("Sana", default=timezone.now)

    class Meta:
        verbose_name = "Ariza"
        verbose_name_plural = "Arizalar"
        ordering = ["-created"]

    def __str__(self):
        return f"{self.name} - {self.phone}"


class ContactMessage(models.Model):
    name = models.CharField("Ism", max_length=100)
    phone = models.CharField("Telefon", max_length=20)
    message = models.TextField("Xabar")
    created = models.DateTimeField("Sana", default=timezone.now)
    is_read = models.BooleanField("O'qildi", default=False)

    class Meta:
        verbose_name = "Xabar"
        verbose_name_plural = "Xabarlar"
        ordering = ["-created"]

    def __str__(self):
        return f"{self.name} - {self.phone}"


class Result(models.Model):
    student_name = models.CharField("O'quvchi ismi", max_length=150)
    exam = models.CharField("Imtihon", max_length=100, help_text="Masalan: DTM, IELTS, Sertifikat")
    score = models.CharField("Ball", max_length=30, help_text="Masalan: 189.5 yoki 7.5")
    university = models.CharField("Universitet", max_length=150, blank=True)
    year = models.PositiveIntegerField("Yil", default=2026)
    photo = models.ImageField("Rasm", upload_to="results/", blank=True)
    is_published = models.BooleanField("Saytda ko'rsatilsin", default=True)

    class Meta:
        verbose_name = "Natija (saytda)"
        verbose_name_plural = "Natijalar (saytda)"
        ordering = ["-year", "-id"]

    def __str__(self):
        return f"{self.student_name} - {self.exam} {self.score}"


class Admission(models.Model):
    FUNDING = [("grant", "Grant"), ("contract", "Kontrakt")]
    FORMS = [("day", "Kunduzgi"), ("part", "Sirtqi"), ("distance", "Masofaviy")]

    first_name = models.CharField("Ism", max_length=100)
    last_name = models.CharField("Familiya", max_length=100)
    university = models.CharField("Universitet", max_length=200)
    score = models.DecimalField(
        "Umumiy ball", max_digits=4, decimal_places=1,
        validators=[MinValueValidator(0), MaxValueValidator(189)],
    )
    funding = models.CharField("Grant / Kontrakt", max_length=10, choices=FUNDING)
    study_form = models.CharField("Ta'lim shakli", max_length=10, choices=FORMS)
    year = models.PositiveIntegerField("Kirgan yili", default=2026)

    class Meta:
        verbose_name = "Kirish natijasi"
        verbose_name_plural = "Kirish natijalari"
        ordering = ["-year", "-score"]

    def __str__(self):
        return f"{self.last_name} {self.first_name}"