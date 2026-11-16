from django import forms
from django.utils.translation import gettext_lazy as _
from core.models import Report


class NeighbourhoodForm(forms.Form):
    neighbourhood = forms.ChoiceField(label=_("Your neighbourhood"), required=False,
        choices=[("", _("All Midrand areas")), *Report.NEIGHBOURHOODS])
