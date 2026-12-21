import json

from django import forms

from .models import Admission, Group, Payment, Student, Subject, WeeklyResult

UNIT_CHOICES = [("1000", "ming"), ("1000000", "mln"), ("1", "so'm")]


def month_label(d):
    names = ["Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun", "Iyul",
             "Avgust", "Sentyabr", "Oktyabr", "Noyabr", "Dekabr"]
    return f"{names[d.month - 1]} {d.year}"


class AmountWidget(forms.MultiWidget):
    def __init__(self, attrs=None):
        widgets = [
            forms.NumberInput(attrs={"min": 0, "step": "any", "placeholder": "14",
                                     "class": "form-control",
                                     "style": "width:140px;display:inline-block"}),
            forms.Select(choices=UNIT_CHOICES,
                         attrs={"class": "form-select",
                                "style": "width:110px;display:inline-block"}),
        ]
        super().__init__(widgets, attrs)

    def decompress(self, value):
        if value in (None, ""):
            return [None, "1000000"]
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
    yearly_price = AmountField(label="Yillik narx (guruhdagi hamma uchun)")

    class Meta:
        model = Group
        fields = ["name", "subject", "yearly_price"]


class StudentForm(StyledForm):
    class Meta:
        model = Student
        fields = ["last_name", "first_name", "group", "parent_phone", "is_active"]
        labels = {
            "parent_phone": "Telefon (ota-ona)",
            "is_active": "O'qiyapti",
        }


class PaymentForm(StyledForm):
    amount = AmountField(label="Qancha to'ladi")

    class Meta:
        model = Payment
        fields = ["student", "amount", "paid_date", "method", "comment"]
        labels = {"paid_date": "To'langan sana"}
        widgets = {"paid_date": date_input()}

    def save(self, commit=True):
        self.instance.for_month = self.cleaned_data["paid_date"].replace(day=1)
        return super().save(commit)


class WeeklyResultForm(StyledForm):
    class Meta:
        model = WeeklyResult
        fields = ["student", "week_date", "submitted", "score", "max_score", "comment"]
        labels = {"submitted": "Topshirdi"}
        widgets = {"week_date": date_input()}


class AdmissionForm(StyledForm):
    class Meta:
        model = Admission
        fields = ["last_name", "first_name", "university", "score",
                  "funding", "study_form", "year"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Tezkor qidiruv uchun o'quvchilar ro'yxati
        students = list(Student.objects.values_list("last_name", "first_name"))
        self.fields["last_name"].widget.attrs.update({
            "data-students": json.dumps(students),
            "autocomplete": "off",
            "placeholder": "Familiyani yoza boshlang",
        })