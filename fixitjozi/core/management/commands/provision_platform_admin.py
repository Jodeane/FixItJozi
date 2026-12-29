import getpass

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from core.models import PlatformAdministrator, PlatformAdministratorAudit, TeamAudit
from core.audit import record_platform_audit
from core.roles import is_platform_administrator


class Command(BaseCommand):
    help = "Create, grant or revoke explicit System Administrator access after interactive operator authentication."

    def add_arguments(self, parser):
        parser.add_argument("action", choices=["create", "grant", "revoke"])
        parser.add_argument("username", help="Affected account, or the new account name when action is create.")
        parser.add_argument("--actor", required=True, help="Username of the authorized operator.")
        parser.add_argument("--bootstrap", action="store_true", help="Allow the first System Administrator to be created/granted by an existing Django superuser.")

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        try:
            actor = User.objects.select_for_update().get(username=options["actor"], is_active=True)
            subject = None if options["action"] == "create" else User.objects.select_for_update().get(username=options["username"])
        except User.DoesNotExist as exc:
            raise CommandError("The active actor and affected account must exist.") from exc

        active_count = PlatformAdministrator.objects.filter(is_active=True, user__is_active=True).count()
        if options["bootstrap"]:
            if options["action"] == "revoke" or active_count or not actor.is_superuser:
                raise CommandError("Bootstrap is allowed only for the first grant/create, by an active Django superuser.")
        elif not is_platform_administrator(actor):
            raise CommandError("The actor must be an active System Administrator. Use --bootstrap only for the first grant/create.")

        # The username is an audit label, not proof of identity. Verify the
        # operator interactively and never accept a password as a CLI argument.
        if not actor.check_password(getpass.getpass(f"Password for {actor.get_username()}: ")):
            raise CommandError("Operator authentication failed; no change was made.")

        if options["action"] == "create":
            try:
                username = User._meta.get_field("username").clean(options["username"], None)
            except ValidationError as exc:
                raise CommandError("Choose a valid account name.") from exc
            if User.objects.filter(username=username).exists():
                raise CommandError("That account name is already in use.")
            password = getpass.getpass("New System Administrator password: ")
            confirmation = getpass.getpass("Confirm new password: ")
            if password != confirmation:
                raise CommandError("The passwords did not match; no account was created.")
            try:
                validate_password(password)
            except ValidationError as exc:
                raise CommandError("The password does not meet the configured password policy.") from exc
            subject = User.objects.create_user(username=username, password=password, is_staff=False,
                is_superuser=False, is_active=True)
            TeamAudit.objects.create(actor=actor, subject=subject, action="system_account_created",
                summary="Created a dedicated System Administrator account.")

        membership = PlatformAdministrator.objects.select_for_update().filter(user=subject).first()
        if options["action"] in {"grant", "create"}:
            if not subject.is_active:
                raise CommandError("System Administrator access can only be granted to an active account.")
            if membership and membership.is_active:
                raise CommandError("This account already has active System Administrator access.")
            if membership:
                membership.is_active = True
                membership.granted_by = actor
                membership.granted_at = timezone.now()
                membership.updated_at = timezone.now()
                membership.save(update_fields=["is_active", "granted_by", "granted_at", "updated_at"])
            else:
                PlatformAdministrator.objects.create(user=subject, granted_by=actor)
        else:
            if not membership or not membership.is_active:
                raise CommandError("This account has no active System Administrator access.")
            if active_count <= 1:
                raise CommandError("The last active System Administrator cannot be revoked.")
            membership.is_active = False
            membership.updated_at = timezone.now()
            membership.save(update_fields=["is_active", "updated_at"])

        audit_action = "granted" if options["action"] in {"grant", "create"} else "revoked"
        PlatformAdministratorAudit.objects.create(actor=actor, subject=subject, action=audit_action)
        record_platform_audit(actor=actor, subject=subject, category="account", action=f"platform_access_{audit_action}",
            outcome="success", resource_type="platform_membership",
            summary=f"Explicit Platform Administrator membership {audit_action}.")
        verb = "Created" if options["action"] == "create" else options["action"].title()
        self.stdout.write(self.style.SUCCESS(f"{verb} recorded for {subject.get_username()}."))
