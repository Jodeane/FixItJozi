from django import forms
from django.contrib.auth.forms import UserCreationForm
from core.models import (DepartmentCategory, GeographicArea, InternalFollowUpRule, Report,
    RegisteredAsset, ServiceDepartment, ExternalHandoff, Team, TeamCategory, TeamMember, WorkerExpertise)
import math
import re


class TeamAccountForm(UserCreationForm):
    role = forms.ChoiceField(choices=[("worker", "Worker"), ("admin", "COJ Administrator")])
    team = forms.ChoiceField(required=False, choices=[("", "Select a team"), *Report.TEAMS])

    class Meta(UserCreationForm.Meta):
        fields = ["username", "first_name", "last_name", "email"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["team"].choices = [("", "Select a team"), *Team.objects.filter(is_active=True).values_list("code", "name")]


class TeamAccountEditForm(forms.Form):
    first_name = forms.CharField(max_length=150, required=False, label="First name")
    last_name = forms.CharField(max_length=150, required=False, label="Last name")
    email = forms.EmailField(required=False)
    role = forms.ChoiceField(choices=[("worker", "Worker"), ("admin", "COJ Administrator")])
    team = forms.ChoiceField(required=False, choices=[("", "Select a team"), *Report.TEAMS])
    is_active = forms.BooleanField(required=False, label="Account is active")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["team"].choices = [("", "Select a team"), *Team.objects.filter(is_active=True).values_list("code", "name")]


class AssetForm(forms.ModelForm):
    class Meta:
        model = RegisteredAsset
        fields = ["code", "name", "asset_type", "category", "address", "neighbourhood", "latitude", "longitude", "is_active"]
        labels = {"code": "Asset code", "name": "Asset name", "category": "Suggested report category", "is_active": "Accept new reports"}
        widgets = {"latitude": forms.NumberInput(attrs={"step":"any", "min":-90, "max":90}),
            "longitude": forms.NumberInput(attrs={"step":"any", "min":-180, "max":180})}
        help_texts = {"code":"A unique label, such as MID-LIGHT-001. Letters, digits and hyphens only.",
            "is_active":"Turn off to retire this label without losing its report history."}

    def clean_code(self):
        code = self.cleaned_data["code"].strip().upper()
        if not re.fullmatch(r"[A-Z0-9][A-Z0-9-]{2,39}", code):
            raise forms.ValidationError("Use 3–40 letters, digits or hyphens, starting with a letter or digit.")
        return code

    def clean(self):
        data = super().clean()
        for name, limit in [("latitude",90), ("longitude",180)]:
            value = data.get(name)
            if value is not None and (not math.isfinite(value) or not -limit <= value <= limit):
                self.add_error(name, f"Choose a valid {name} between {-limit} and {limit}.")
        return data


class AnalyticsFilterForm(forms.Form):
    period = forms.ChoiceField(required=False, choices=[("30","Last 30 days"),("90","Last 90 days"),("365","Last year"),("all","All recorded time")])
    category = forms.ChoiceField(required=False, choices=[("","All categories"), *Report.ISSUE_TYPES])
    neighbourhood = forms.ChoiceField(required=False, choices=[("","All neighbourhoods"), *Report.NEIGHBOURHOODS])
    status = forms.ChoiceField(required=False, choices=[("", "All statuses"), *Report.STATUS_CHOICES])
    priority = forms.ChoiceField(required=False, choices=[("", "All priorities"), *Report.PRIORITY_CHOICES])
    department = forms.ChoiceField(required=False, choices=[("", "All teams")])
    allocation = forms.ChoiceField(required=False, choices=[("", "All allocation states"), ("allocated", "Allocated"), ("unallocated", "Unallocated")])
    service_department = forms.ModelChoiceField(required=False, queryset=ServiceDepartment.objects.filter(is_active=True),
        empty_label="All departments", label="Service department")
    start_date = forms.DateField(required=False, input_formats=["%Y-%m-%d"], widget=forms.DateInput(attrs={"type": "date"}))
    end_date = forms.DateField(required=False, input_formats=["%Y-%m-%d"], widget=forms.DateInput(attrs={"type": "date"}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["department"].choices = [("", "All teams"), *Team.objects.filter(is_active=True).values_list("code", "name")]

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get("start_date"), cleaned.get("end_date")
        if start and end and start > end:
            self.add_error("end_date", "End date must be on or after the start date.")
        return cleaned


class ReportQueueFilterForm(forms.Form):
    q = forms.CharField(required=False, max_length=120, label="Search reports")
    status = forms.ChoiceField(required=False, choices=[("", "All statuses"), *Report.STATUS_CHOICES])
    category = forms.ChoiceField(required=False, choices=[("", "All categories"), *Report.ISSUE_TYPES])
    priority = forms.ChoiceField(required=False, choices=[("", "All priorities"), *Report.PRIORITY_CHOICES])
    neighbourhood = forms.ChoiceField(required=False, choices=[("", "All neighbourhoods"), *Report.NEIGHBOURHOODS])
    department = forms.ChoiceField(required=False, choices=[("", "All teams")])
    service_department = forms.ModelChoiceField(required=False, queryset=ServiceDepartment.objects.filter(is_active=True),
        empty_label="All departments", label="Service department")
    allocation = forms.ChoiceField(required=False, choices=[("", "All allocation states"), ("allocated", "Allocated"), ("unallocated", "Unallocated")])
    sort = forms.ChoiceField(required=False, choices=[("newest", "Newest"), ("oldest", "Oldest first"), ("priority", "Priority")])
    start_date = forms.DateField(required=False, input_formats=["%Y-%m-%d"], widget=forms.DateInput(attrs={"type": "date"}))
    end_date = forms.DateField(required=False, input_formats=["%Y-%m-%d"], widget=forms.DateInput(attrs={"type": "date"}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["department"].choices = [("", "All teams"), *Team.objects.filter(is_active=True).values_list("code", "name")]

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get("start_date"), cleaned.get("end_date")
        if start and end and start > end:
            self.add_error("end_date", "End date must be on or after the start date.")
        return cleaned


class ServiceDepartmentForm(forms.ModelForm):
    categories = forms.MultipleChoiceField(required=False, choices=Report.ISSUE_TYPES,
        widget=forms.CheckboxSelectMultiple, label="Handled report categories")

    class Meta:
        model = ServiceDepartment
        fields = ["code", "name", "description", "is_active", "is_demonstration"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["categories"].initial = list(self.instance.category_links.values_list("category", flat=True))
        self.fields["is_demonstration"].label = "Demonstration responsibility record"

    def save(self, commit=True):
        department = super().save(commit=commit)
        if commit:
            DepartmentCategory.objects.filter(department=department).delete()
            DepartmentCategory.objects.bulk_create([DepartmentCategory(department=department, category=value)
                for value in self.cleaned_data["categories"]])
        return department


class GeographicAreaForm(forms.ModelForm):
    intersecting_wards = forms.ModelMultipleChoiceField(required=False,
        queryset=GeographicArea.objects.filter(area_type="ward", is_active=True),
        widget=forms.CheckboxSelectMultiple, label="Wards intersected by this extension")

    class Meta:
        model = GeographicArea
        fields = ["name", "area_type", "parent", "boundary_geojson", "boundary_source",
            "boundary_verified", "is_demonstration", "is_active"]
        widgets = {"boundary_geojson": forms.Textarea(attrs={"rows": 6})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["parent"].queryset = GeographicArea.objects.filter(is_active=True).exclude(pk=self.instance.pk)
        if self.instance.pk:
            self.fields["intersecting_wards"].initial = self.instance.intersecting_wards.all()
        self.fields["boundary_verified"].label = "Boundary geometry checked against the named source"
        self.fields["is_demonstration"].label = "Demonstration / provisional area"

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("boundary_verified") and not cleaned.get("boundary_source"):
            self.add_error("boundary_source", "Record the boundary source before marking its geometry verified.")
        if cleaned.get("area_type") != "extension" and cleaned.get("intersecting_wards"):
            self.add_error("intersecting_wards", "Only extensions can be linked to intersecting wards.")
        return cleaned

    def save(self, commit=True):
        area = super().save(commit=commit)
        if commit:
            area.intersecting_wards.set(self.cleaned_data["intersecting_wards"] if area.area_type == "extension" else [])
        return area


class InternalFollowUpRuleForm(forms.ModelForm):
    class Meta:
        model = InternalFollowUpRule
        fields = ["category", "priority", "follow_up_days", "is_active", "is_demonstration"]
        labels = {"follow_up_days": "Internal follow-up interval (days)", "is_demonstration": "Demonstration rule"}
        help_texts = {"follow_up_days": "An internal review target only. This is not an official municipal SLA."}


class ExternalHandoffForm(forms.ModelForm):
    class Meta:
        model = ExternalHandoff
        fields = ["report", "organization_label", "external_reference", "status", "note"]
        labels = {"organization_label": "External organisation label"}
        help_texts = {"status": "This records staff-entered tracking only. It does not send data to an external system."}


class TeamForm(forms.ModelForm):
    categories = forms.MultipleChoiceField(required=False, choices=Report.ISSUE_TYPES,
        widget=forms.CheckboxSelectMultiple, label="Worker service categories")

    class Meta:
        model = Team
        fields = ["code", "name", "description", "department", "is_active", "is_demonstration"]
        help_texts = {"code": "Stable routing key. Existing report and worker assignments keep their historical key."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["department"].queryset = ServiceDepartment.objects.filter(is_active=True)
        if self.instance.pk:
            self.fields["code"].disabled = True
        if self.instance.pk:
            self.fields["categories"].initial = list(self.instance.category_links.values_list("category", flat=True))

    def clean_code(self):
        code = self.cleaned_data["code"].strip().lower()
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{1,24}", code):
            raise forms.ValidationError("Use 2–25 lowercase letters, digits, underscores or hyphens.")
        return code

    def save(self, commit=True):
        team = super().save(commit=commit)
        if commit:
            TeamCategory.objects.filter(team=team).delete()
            TeamCategory.objects.bulk_create([TeamCategory(team=team, category=value)
                for value in self.cleaned_data["categories"]])
        return team


class WorkerMembershipForm(forms.Form):
    member = forms.ModelChoiceField(queryset=TeamMember.objects.none(), label="Worker")
    team = forms.ModelChoiceField(queryset=Team.objects.none(), label="Team")
    expertise = forms.MultipleChoiceField(required=False, choices=Report.ISSUE_TYPES,
        widget=forms.CheckboxSelectMultiple, label="Worker expertise")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["member"].queryset = TeamMember.objects.filter(role="worker", user__is_active=True,
            user__is_staff=False, user__is_superuser=False).select_related("user", "team_record").order_by("user__username")
        self.fields["team"].queryset = Team.objects.filter(is_active=True).select_related("department")
