"""Create local demonstration accounts without checking passwords into source."""
import secrets
from pathlib import Path
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from core.models import Team, TeamAudit, TeamMember
from core.roles import apply_role


class Command(BaseCommand):
    help = "Create local admin/worker accounts once; save generated initial credentials in ignored test-results."

    def handle(self,*args,**options):
        if not settings.DEBUG:
            raise CommandError("This demonstration setup is only available with DEBUG=True. Provision production accounts explicitly.")
        created = []
        with transaction.atomic():
            for username,role,name in [('fixit-admin','admin','Project administrator'),('fixit-worker','worker','Field worker')]:
                if get_user_model().objects.filter(username=username).exists():
                    self.stdout.write(f"{username} already exists; account and password left unchanged.")
                    continue
                password = secrets.token_urlsafe(21)
                user = get_user_model().objects.create_user(username=username,password=password,first_name=name,is_superuser=role=='admin')
                team_code = 'roads' if role == 'worker' else ''
                team = Team.objects.filter(code=team_code, is_active=True).first() if team_code else None
                TeamMember.objects.create(user=user,role=role,team=team_code,team_record=team,
                    department=team.department if team else None,must_change_password=True)
                apply_role(user,role)
                TeamAudit.objects.create(subject=user,action='bootstrap',summary=f'Created local {role} demonstration account.')
                created.append((username,role,password))
        if created:
            path = settings.BASE_DIR.parent/'test-results/team-accounts.txt'
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('a',encoding='utf-8') as file:
                file.write('Local development accounts. Change each initial password at first sign-in.\nSign in: http://127.0.0.1:8000/accounts/team/login/\n')
                for username,role,password in created:
                    file.write(f'\nRole: {role}\nUsername: {username}\nInitial password: {password}\n')
            self.stdout.write(f"Created {len(created)} local accounts. Initial credentials: {path}")
        self.stdout.write('No reports were reassigned. COJ operational work is in /administration/; identity and team governance is in /platform/.')
