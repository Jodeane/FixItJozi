from django.db import models
import uuid

class Report(models.Model):
    ISSUE_TYPES = [
        ('electricity', 'Electricity'),
        ('gas', 'Gas'),
        ('parks', 'Parks'),
        ('roads', 'Roads'),
        ('traffic', 'Traffic Lights'),
        ('transport', 'Transport'),
        ('waste', 'Waste & Refuse'),
        ('water', 'Water & Sanitation'),
    ]

    PRIORITY_CHOICES = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
    ]

    STATUS_CHOICES = [
        ('logged', 'Logged'),
        ('assigned', 'Assigned'),
        ('in_progress', 'In Progress'),
        ('resolved', 'Resolved'),
    ]

    # Core
    issue_type = models.CharField(max_length=50, choices=ISSUE_TYPES)
    subcategory = models.CharField(max_length=100, blank=True)
    title = models.CharField(max_length=120, default="No title")  # FIXED
    description = models.TextField()

    # Location
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    address = models.CharField(max_length=255, blank=True)

    # Media
    photo = models.ImageField(upload_to='reports/photos/', null=True, blank=True)
    voice_note = models.FileField(upload_to='reports/audio/', null=True, blank=True)

    # Metadata
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default='low')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='logged')

    # FIXED → auto-generate instead of forcing input
    reference_number = models.CharField(
        max_length=20,
        unique=True,
        default=uuid.uuid4,
        editable=False
    )

    # FIXED → allow null to avoid migration crash
    user = models.ForeignKey(
        'UserProfile',
        on_delete=models.CASCADE,
        related_name='reports',
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.reference_number} — {self.issue_type}"


class UserProfile(models.Model):
    phone = models.CharField(max_length=15, unique=True)
    email = models.EmailField(blank=True, null=True)
    password = models.CharField(max_length=128)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.phone


class OTP(models.Model):
    phone = models.CharField(max_length=15)
    code = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now_add=True)
    is_verified = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.phone} - {self.code}"


class ReportUpdate(models.Model):
    STATUS_CHOICES = [
        ('logged', 'Logged'),
        ('assigned', 'Assigned'),
        ('in_progress', 'In Progress'),
        ('resolved', 'Resolved'),
    ]

    report = models.ForeignKey('Report', on_delete=models.CASCADE, related_name='updates')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.report.reference_number} - {self.status}"


class ResolutionFeedback(models.Model):
    report = models.ForeignKey('Report', on_delete=models.CASCADE)
    user = models.ForeignKey('UserProfile', on_delete=models.CASCADE)
    is_resolved = models.BooleanField()
    created_at = models.DateTimeField(auto_now_add=True)