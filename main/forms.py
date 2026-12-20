from datetime import date

from django import forms
from django.utils import timezone

from .models import Group, Payment, Student, Subject, WeeklyResult

MONTH_NAMES = ["Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun", "Iyul",
               "Avgust", "Sentyabr", "Oktyabr", "Noyabr", "Dekabr"]
UNIT_CHOICES = [("1000", "ming"), ("1000000", "mln"), ("1", "so'm")]


def month_label(d):
    return f"{MONTH_NAMES[d.month - 1]} {d.year}"


class AmountWidget(forms.MultiWidget):
    def __init__(self, attrs=None):
        widgets = [
            forms.NumberInput(attrs={"min": 0, "step": "any", "placeholder": "300",
                                     "class": "form-control",
                                     "style": "width:140px;display:inline-block"}),
            forms.Select(choices=UNIT_CHOICES,
                         attrs={"class": "form-select",
                                "style": "width:110px;display:inline-block"}),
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
        fields = (
            forms.DecimalField(min_value=0, decimal_places=3),
            forms.ChoiceField(choices=UNIT_CHOICES),
        )
        super().__init__(fields=fields, require_all_fields=True, **kwargs)

    def compress(self, data_list):
        if not data_list:
            return None
        number, unit = data_list
        return int(number * int(unit))


class StyledForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            w = field.widget
            if isinstance(w, forms.MultiWidget):
                continue
            if isinstance(w, forms.CheckboxInput):
                w.attrs["class"] = "form-check-input"
            elif isinstance(w, forms.Select):
                w.attrs["class"] = "form-select"
            else:
                w.attrs["class"] = "form-control"


def date_input():
    return forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


class SubjectForm(StyledForm):
    class Meta:
        model = Subject
        fields = ["name"]


class GroupForm(StyledForm):
    monthly_price = AmountField(label="Oylik narx")

    class Meta:
        model = Group
        fields = ["name", "subject", "monthly_price"]


class StudentForm(StyledForm):
    class Meta:
        model = Student
        fields = ["last_name", "first_name", "group", "parent_phone", "phone",
                  "payment_day", "is_active"]
        labels = {
            "payment_day": "Oyning nechanchi sanasida to'laydi (1 dan 28 gacha)",
            "parent_phone": "Ota-ona telefoni",
            "phone": "O'quvchi telefoni",
            "is_active": "O'qiyapti",
        }


class PaymentForm(StyledForm):
    amount = AmountField(label="Summa")
    for_month = forms.ChoiceField(label="Qaysi oy uchun")

    class Meta:
        model = Payment
        fields = ["student", "amount", "for_month", "paid_date", "method", "comment"]
        widgets = {"paid_date": date_input()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        today = timezone.localdate()
        months = []
        y, m = today.year, today.month
        m += 1
        if m > 12:
            y, m = y + 1, 1
        for _ in range(14):
            months.append(date(y, m, 1))
            m -= 1
            if m < 1:
                y, m = y - 1, 12
        if self.instance.pk and self.instance.for_month not in months:
            months.append(self.instance.for_month)
        self.fields["for_month"].choices = [(d.isoformat(), month_label(d)) for d in months]
        if not self.instance.pk:
            self.fields["for_month"].initial = today.replace(day=1).isoformat()
        elif self.instance.for_month:
            self.fields["for_month"].initial = self.instance.for_month.isoformat()

    def clean_for_month(self):
        return date.fromisoformat(self.cleaned_data["for_month"])


class WeeklyResultForm(StyledForm):
    class Meta:
        model = WeeklyResult
        fields = ["student", "week_date", "score", "max_score", "comment"]
        widgets = {"week_date": date_input()}