from django import forms
from core.models import Report


class JobFilterForm(forms.Form):
    q = forms.CharField(required=False, max_length=100, strip=True)
    status = forms.ChoiceField(required=False, choices=[("open","Open jobs"),("all","All my jobs"),*Report.STATUS_CHOICES])
