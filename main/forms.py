from django import forms
from .models import Enrollment, ContactMessage


class EnrollmentForm(forms.ModelForm):
    class Meta:
        model = Enrollment
        fields = ["name", "phone", "course"]
        labels = {"name": "Ismingiz", "phone": "Telefon raqamingiz", "course": "Kurs"}
        widgets = {"phone": forms.TextInput(attrs={"placeholder": "+998 90 123 45 67"})}


class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ["name", "phone", "message"]
        labels = {"name": "Ismingiz", "phone": "Telefon raqamingiz", "message": "Xabaringiz"}
        widgets = {"message": forms.Textarea(attrs={"rows": 4})}