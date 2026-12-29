"""Report evidence and update validation shared by portals and the JSON API."""
import json
import math
from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.utils.translation import gettext_lazy as _
from .models import Report, ReportPhoto, RegisteredAsset, Team
from .assets import asset_initial
from .roles import assignable_users


class MultipleImageInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.ImageField):
    def clean(self, data, initial=None):
        files = data if isinstance(data, (list, tuple)) else [data] if data else []
        if len(files) > 3:
            raise ValidationError("Choose up to three pictures.")
        return [sanitise_photo(super(MultipleImageField, self).clean(file)) for file in files]


def sanitise_photo(photo):
    """Validate uploaded evidence and remove embedded image metadata."""
    if photo and isinstance(photo, UploadedFile):
        if photo.size > 5 * 1024 * 1024:
            raise ValidationError(_("Choose a photo smaller than 5 MB."))
        if photo.image.format not in {"JPEG", "PNG", "WEBP"}:
            raise ValidationError(_("Choose a JPEG, PNG or WebP photo."))
        if photo.image.width * photo.image.height > 25_000_000:
            raise ValidationError(_("Choose a photo with fewer than 25 million pixels. Resize this image and try again."))
        from io import BytesIO
        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image, ImageOps
        photo.seek(0)
        image = ImageOps.exif_transpose(Image.open(photo)).convert("RGB")
        image.thumbnail((2400, 2400))
        output = BytesIO()
        image.save(output, format="JPEG", quality=85)
        photo = SimpleUploadedFile("photo.jpg", output.getvalue(), content_type="image/jpeg")
    return photo


class ReportForm(forms.ModelForm):
    @property
    def category_guidance(self):
        from .report_guidance import category_guidance
        return category_guidance()

    asset_token = forms.UUIDField(required=False, widget=forms.HiddenInput)
    submission_token = forms.UUIDField(required=False, widget=forms.HiddenInput)
    photos = MultipleImageField(required=False, label="Pictures", widget=MultipleImageInput(attrs={"accept": "image/jpeg,image/png,image/webp"}))
    remove_photos = forms.CharField(required=False, widget=forms.HiddenInput, initial="[]")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.asset = None
        # Asset location is an authoritative registry value, rather than an
        # editable claim in a hidden browser input. Edits keep their snapshot.
        token = self.data.get("asset_token") if self.is_bound else self.initial.get("asset_token")
        if token and not self.instance.pk:
            try:
                token = self.fields["asset_token"].clean(token)
            except ValidationError:
                token = None
            if token:
                self.asset = RegisteredAsset.objects.filter(public_id=token, is_active=True).first()
            if self.asset:
                initial = asset_initial(self.asset)
                if self.is_bound and "issue_type" not in self.data:
                    self.data = self.data.copy()
                    self.data["issue_type"] = self.asset.category
                for name in ("address", "neighbourhood", "latitude", "longitude", "location_accuracy"):
                    self.fields[name].disabled = True
                    self.initial[name] = initial[name]
        if self.instance.pk and self.instance.asset_label:
            for name in ("address", "neighbourhood", "latitude", "longitude", "location_accuracy"):
                self.fields[name].disabled = True
                self.initial[name] = getattr(self.instance, name)
        self.original_photos = self.instance.evidence_photos if self.instance.pk else []
        self.fields["location_accuracy"].required = False
        self.fields["voice_note"].widget.attrs["hidden"] = True
        self.fields["voice_transcript"].widget = forms.Textarea(attrs={"rows": 3, "maxlength": 5000, "placeholder": "Your recording appears here as text. Review it before sending."})
        self.fields["address"].widget.attrs.update({"autocomplete": "off", "role": "combobox", "aria-autocomplete": "list", "aria-controls": "address-results", "aria-expanded": "false"})

    class Meta:
        model = Report
        fields = ["issue_type", "subcategory", "title", "description", "neighbourhood", "address", "latitude", "longitude", "location_accuracy", "photo", "voice_note", "voice_transcript"]
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "e.g. Pothole outside the library"}),
            "description": forms.Textarea(attrs={"rows": 5, "maxlength": 5000, "placeholder": "What happened? Include a nearby landmark if it helps."}),
            "address": forms.TextInput(attrs={"placeholder": "Street, Midrand neighbourhood and landmark", "autocomplete": "street-address"}),
            "latitude": forms.NumberInput(attrs={"step": "any", "min": -90, "max": 90}),
            "longitude": forms.NumberInput(attrs={"step": "any", "min": -180, "max": 180}),
            "photo": forms.FileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}),
            "voice_note": forms.FileInput(attrs={"accept": "audio/webm,audio/ogg,audio/mpeg,audio/wav,audio/mp4"})}
        labels = {"issue_type": _("Category"), "subcategory": _("More specific issue"),
            "photo": _("Photo"), "voice_note": _("Voice note"), "title": _("Title"),
            "description": _("Description"), "neighbourhood": _("Midrand neighbourhood"), "address": _("Address"), "latitude": _("Latitude"), "longitude": _("Longitude")}
        widgets["location_accuracy"] = forms.HiddenInput()

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        if len(title) < 5:
            raise ValidationError(_("Give your report a title of at least 5 characters."))
        return title

    def clean_description(self):
        description = self.cleaned_data.get("description", "").strip()
        if len(description) > 5000:
            raise ValidationError(_("Keep the description under 5,000 characters."))
        return description

    def clean_photo(self):
        return sanitise_photo(self.cleaned_data.get("photo"))

    def clean_voice_note(self):
        audio = self.cleaned_data.get("voice_note")
        if audio and isinstance(audio, UploadedFile):
            if audio.size > 10 * 1024 * 1024:
                raise ValidationError(_("Choose a voice note smaller than 10 MB."))
            header = audio.read(16)
            audio.seek(0)
            supported = (header.startswith(b"\x1aE\xdf\xa3"), header.startswith(b"OggS"),
                header.startswith(b"ID3"), header[:2] in {b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"},
                header.startswith(b"RIFF") and header[8:12] == b"WAVE", header[4:8] == b"ftyp")
            if not any(supported):
                raise ValidationError(_("Choose an audio recording in WebM, Ogg, MP3, WAV or M4A format."))
            extension = ("webm", "ogg", "mp3", "mp3", "wav", "m4a")[next(i for i, match in enumerate(supported) if match)]
            audio.name = "voice-note." + extension
        return audio

    def clean(self):
        data = super().clean()
        if data.get("asset_token") and self.instance.pk:
            self.add_error("asset_token", "An existing report cannot be attached to a different asset.")
        elif data.get("asset_token") and not self.asset:
            self.add_error("asset_token", "This registered asset is unavailable. Start a general report instead.")
        if "priority" in self.data:
            self.add_error(None, "Priority is assessed by an administrator. Submit the issue details without a priority field.")
        data["location_accuracy"] = data.get("location_accuracy") or "pin"
        try:
            removed = json.loads(data.get("remove_photos") or "[]")
            available = {item["key"] for item in self.original_photos}
            if not isinstance(removed, list) or any(not isinstance(key, str) or key not in available for key in removed):
                raise ValueError
        except (ValueError, TypeError):
            self.add_error("remove_photos", "Choose only pictures belonging to this report.")
            removed = []
        self.retained_photos = [item for item in self.original_photos if item["key"] not in removed]
        legacy_photo = data.get("photo")
        if isinstance(legacy_photo, UploadedFile):
            self.retained_photos = [item for item in self.retained_photos if item["key"] != "primary"]
        count = len(self.retained_photos) + len(data.get("photos", [])) + int(isinstance(legacy_photo, UploadedFile))
        if count > 3:
            self.add_error("photos", "Keep a maximum of three pictures. Remove a picture before adding another.")
        lat, lon = data.get("latitude"), data.get("longitude")
        if lat is None and lon is None:
            from .locations import area_location
            area = area_location(data.get("neighbourhood", ""), data.get("address", ""))
            if area:
                data.update(latitude=area[0], longitude=area[1], location_accuracy="area")
        if (lat is None) != (lon is None):
            self.add_error("latitude", _("Provide both latitude and longitude, or leave both blank."))
        if lat is not None and (not math.isfinite(lat) or not -90 <= lat <= 90):
            self.add_error("latitude", _("Latitude must be between -90 and 90."))
        if lon is not None and (not math.isfinite(lon) or not -180 <= lon <= 180):
            self.add_error("longitude", _("Longitude must be between -180 and 180."))
        if not data.get("address", "").strip() and (lat is None or lon is None):
            self.add_error("address", _("Enter an address or select the location coordinates."))
        if not any(data.get(field) for field in ("description", "voice_note", "voice_transcript")) and not count:
            self.add_error("description", _("Add a description, photo or voice note so the issue can be understood."))
        return data

    def save(self, commit=True):
        issue = super().save(commit=commit)
        if commit:
            self.save_evidence(issue)
        return issue

    def save_evidence(self, issue):
        pictures = [item["file"] for item in self.retained_photos]
        if isinstance(self.cleaned_data.get("photo"), UploadedFile):
            pictures.insert(0, self.cleaned_data["photo"])
        pictures.extend(self.cleaned_data.get("photos", []))
        issue.photo = pictures[0] if pictures else None
        issue.save(update_fields=["photo"])
        issue.additional_photos.all().delete()
        for image in pictures[1:]:
            ReportPhoto.objects.create(report=issue, image=image)


class StatusUpdateForm(forms.Form):
    status = forms.ChoiceField(label=_("Status"), choices=Report.STATUS_CHOICES)
    priority = forms.ChoiceField(label="Priority", required=False,
        choices=[("", "Keep current assessment"), *Report.ASSESSED_PRIORITIES],
        help_text="Assess the impact: Low for routine maintenance, Medium for disruption, High for a serious hazard.")
    note = forms.CharField(label=_("Public update note"), max_length=2000, min_length=5, widget=forms.Textarea(attrs={"rows": 3}),
        help_text="Explain the update. This note is visible to residents.")
    assigned_to = forms.ModelChoiceField(label=_("Responsible staff member"), required=False,
        queryset=get_user_model().objects.none(), empty_label=_("Leave unassigned"))
    assigned_team = forms.ChoiceField(label=_("Responsible project team"), required=False,
        choices=[("", _("Select a team"))])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assigned_to"].queryset = assignable_users()
        self.fields["assigned_team"].choices = [("", _("Select a team")), *Team.objects.filter(is_active=True).values_list("code", "name")]


class WorkerUpdateForm(forms.Form):
    status = forms.ChoiceField(choices=[("in_progress", "In progress")], label="Status")
    note = forms.CharField(min_length=5, max_length=2000, label="Progress update", widget=forms.Textarea(attrs={"rows": 3}))


class RepairEvidenceForm(forms.Form):
    photo = forms.ImageField(label=_("After photo"), widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png,image/webp", "capture": "environment"}))
    note = forms.CharField(label=_("What was repaired?"), min_length=5, max_length=2000, widget=forms.Textarea(attrs={"rows": 3}),
        help_text=_("Describe the work completed. This explanation and photo will be public."))

    def clean_photo(self):
        return sanitise_photo(self.cleaned_data["photo"])
