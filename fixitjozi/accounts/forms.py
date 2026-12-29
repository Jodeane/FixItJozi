import re
from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from core.roles import is_platform_administrator, role_for


def normalize_phone(value):
    value = re.sub(r"[\s()\-]", "", value or "")
    if re.fullmatch(r"0[6-8]\d{8}", value):
        return "+27" + value[1:]
    if re.fullmatch(r"27[6-8]\d{8}", value):
        return "+" + value
    if re.fullmatch(r"\+27[6-8]\d{8}", value):
        return value
    raise ValidationError(_("Enter a South African mobile number, for example 082 123 4567."))


class PhoneForm(forms.Form):
    phone = forms.CharField(label=_("Mobile number"), max_length=30, widget=forms.TextInput(attrs={
        "type": "tel", "autocomplete": "tel", "placeholder": "082 123 4567", "inputmode": "tel"}))

    def clean_phone(self):
        return normalize_phone(self.cleaned_data["phone"])


class OTPForm(forms.Form):
    code = forms.RegexField(r"^[0-9]{6}$", label=_("Verification code"), max_length=6, min_length=6,
        error_messages={"invalid": "Enter the six-digit verification code."},
        widget=forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "one-time-code", "pattern": "[0-9]{6}", "placeholder": "000000", "autofocus": True}))


class TeamLoginForm(AuthenticationForm):
    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if role_for(user) not in {"admin", "worker"} and not is_platform_administrator(user):
            raise forms.ValidationError("This sign-in is for administrators and workers. Residents should use phone sign-in.", code="not_team")
