from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import Group
from django.utils import timezone
from .models import OTP, Report, ReportUpdate, ResolutionFeedback, UserProfile, Vote, TeamMember, TeamAudit, PlatformAdministrator, PlatformAdministratorAudit, Team
from .roles import assignable_users, is_system_administrator


class ReportUpdateInline(admin.TabularInline):
    model = ReportUpdate
    extra = 0
    readonly_fields = ("status", "note", "kind", "priority", "photo", "actor", "resolution_version", "created_at")
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ("reference_number", "title", "issue_type", "priority", "status", "created_at")
    list_filter = ("status", "priority", "issue_type")
    search_fields = ("reference_number", "title", "address")
    readonly_fields = ("reference_number", "asset", "asset_label", "priority_assessed_by", "priority_assessed_at", "resolution_version", "resolved_at", "created_at", "updated_at")
    inlines = (ReportUpdateInline,)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "assigned_to":
            kwargs["queryset"] = assignable_users()
        return super().formfield_for_foreignkey(db_field,request,**kwargs)

    def formfield_for_choice_field(self, db_field, request, **kwargs):
        if db_field.name == "assigned_team":
            kwargs["choices"] = [("", "Unassigned"), *Team.objects.filter(is_active=True).values_list("code", "name")]
        return super().formfield_for_choice_field(db_field, request, **kwargs)

    def save_model(self, request, obj, form, change):
        previous = Report.objects.filter(pk=obj.pk).first() if change else None
        priority_changed = bool(previous and previous.priority != obj.priority) or (obj.priority != "unreviewed" and (not previous or previous.priority_assessed_at is None))
        if priority_changed and obj.priority != "unreviewed":
            obj.priority_assessed_by = request.user
            obj.priority_assessed_at = timezone.now()
        elif obj.priority == "unreviewed":
            obj.priority_assessed_by = None
            obj.priority_assessed_at = None
        if obj.status == "resolved" and (not previous or previous.status != "resolved"):
            obj.resolution_version = (previous.resolution_version if previous else 0) + 1
            obj.resolved_at = timezone.now()
        super().save_model(request, obj, form, change)
        if not change or "status" in form.changed_data or priority_changed:
            ReportUpdate.objects.create(report=obj, status=obj.status, actor=request.user, resolution_version=obj.resolution_version,
                kind="priority" if priority_changed and previous and previous.status == obj.status else "status",
                priority=obj.priority if priority_changed else "",
                note=f"Priority assessed: {obj.get_priority_display()}. Updated through administration." if priority_changed else "Status updated by the project team through administration.")


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("phone", "auth_user", "created_at")
    search_fields = ("phone",)
    readonly_fields = ("created_at",)

    def has_module_permission(self, request):
        return is_system_administrator(request.user)

    def has_view_permission(self, request, obj=None):
        return is_system_administrator(request.user)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(OTP)
class OTPAdmin(admin.ModelAdmin):
    list_display = ("id", "created_at", "attempts", "verification_status", "delivery_status")
    exclude = ("code", "session_key", "phone", "request_ip_hash")
    readonly_fields = ("created_at", "attempts", "is_verified", "verification_status", "delivery_status")

    def has_add_permission(self, request):
        return False

    def has_module_permission(self, request):
        return is_system_administrator(request.user)

    def has_view_permission(self, request, obj=None):
        return is_system_administrator(request.user)

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(ResolutionFeedback)
class ResolutionFeedbackAdmin(admin.ModelAdmin):
    list_display = ("report", "is_resolved", "resolution_version", "updated_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
admin.site.register(Vote)


@admin.register(PlatformAdministrator)
class PlatformAdministratorAdmin(admin.ModelAdmin):
    list_display = ("user", "is_active", "granted_by", "granted_at", "updated_at")
    readonly_fields = ("user", "is_active", "granted_by", "granted_at", "updated_at")

    def has_module_permission(self, request):
        return is_system_administrator(request.user)

    def has_view_permission(self, request, obj=None):
        return is_system_administrator(request.user)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PlatformAdministratorAudit)
class PlatformAdministratorAuditAdmin(admin.ModelAdmin):
    list_display = ("action", "subject", "actor", "created_at")
    readonly_fields = ("action", "subject", "actor", "created_at")

    def has_module_permission(self, request):
        return is_system_administrator(request.user)

    def has_view_permission(self, request, obj=None):
        return is_system_administrator(request.user)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(TeamMember)
class TeamMemberAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "team", "must_change_password")
    readonly_fields = ("user", "role", "team", "must_change_password")

    def has_module_permission(self, request):
        return is_system_administrator(request.user)

    def has_view_permission(self, request, obj=None):
        return is_system_administrator(request.user)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(TeamAudit)
class TeamAuditAdmin(admin.ModelAdmin):
    list_display = ("subject", "action", "actor", "created_at")
    readonly_fields = ("subject", "action", "actor", "summary", "created_at")

    def has_module_permission(self, request):
        return is_system_administrator(request.user)

    def has_view_permission(self, request, obj=None):
        return is_system_administrator(request.user)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
admin.site.site_header = "FixIt Jozi administration"
admin.site.site_title = "FixIt Jozi"


class GovernedUserAdmin(UserAdmin):
    """Native admin remains available, but account actions use governed services."""
    fieldsets = (
        (None, {"fields": ("username", "password")} ),
        ("Personal info", {"fields": ("first_name", "last_name", "email")} ),
        ("Access state", {"fields": ("is_active",)} ),
        ("Important dates", {"fields": ("last_login", "date_joined")} ),
    )
    add_fieldsets = ((None, {"classes": ("wide",), "fields": ("username", "password1", "password2")} ),)

    def has_module_permission(self, request):
        return is_system_administrator(request.user)

    def has_view_permission(self, request, obj=None):
        return is_system_administrator(request.user)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


try:
    admin.site.unregister(get_user_model())
except admin.sites.NotRegistered:
    pass
admin.site.register(get_user_model(), GovernedUserAdmin)

try:
    admin.site.unregister(Group)
except admin.sites.NotRegistered:
    pass
