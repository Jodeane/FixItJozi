"""Roles are enforced on direct requests as well as visible workspace controls."""
from io import BytesIO, StringIO
import json
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .forms import StatusUpdateForm
from .models import JWTSession, PlatformAdministrator, Report, TeamAudit, TeamLoginAttempt, TeamMember, UserProfile
from .services import apply_staff_update
from .tokens import ACCESS_COOKIE, REFRESH_COOKIE
from .roles import is_system_administrator


class TeamRoleTests(TestCase):
    def setUp(self):
        self.media = TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        setting = override_settings(MEDIA_ROOT=self.media.name)
        setting.enable()
        self.addCleanup(setting.disable)

    @classmethod
    def setUpTestData(cls):
        cls.password = 'Original!strong-team-password-928'
        cls.admin = get_user_model().objects.create_user('team-admin',password=cls.password,is_staff=True)
        TeamMember.objects.create(user=cls.admin,role='admin')
        cls.system = get_user_model().objects.create_user('team-system-admin',password=cls.password)
        PlatformAdministrator.objects.create(user=cls.system,granted_by=cls.admin)
        cls.worker = get_user_model().objects.create_user('team-worker',password=cls.password)
        TeamMember.objects.create(user=cls.worker,role='worker',team='roads')
        cls.other = get_user_model().objects.create_user('other-worker',password=cls.password)
        TeamMember.objects.create(user=cls.other,role='worker')
        cls.resident = get_user_model().objects.create_user('team-resident',password=cls.password)
        profile = UserProfile.objects.create(auth_user=cls.resident,phone='+27824561234')
        cls.job = Report.objects.create(user=profile,title='Road damage by the clinic',issue_type='roads',status='assigned',assigned_to=cls.worker,assigned_team='roads')
        cls.other_job = Report.objects.create(user=profile,title='Other worker job',issue_type='water',status='assigned',assigned_to=cls.other)

    def sign_in(self,user=None,client=None):
        client = client or self.client
        return client.post(reverse('team_login'),{'username':(user or self.worker).username,'password':self.password})

    def photo(self):
        buffer = BytesIO()
        Image.new('RGB',(60,40),'#cbdf9b').save(buffer,'PNG')
        return SimpleUploadedFile('repair.png',buffer.getvalue(),content_type='image/png')

    def test_team_login_issues_jwt_and_routes_each_role(self):
        for user,route in [(self.worker,'workers:dashboard'),(self.admin,'administration:dashboard')]:
            client = Client()
            response = self.sign_in(user,client)
            self.assertRedirects(response,reverse(route),fetch_redirect_response=False)
            self.assertIn(ACCESS_COOKIE,response.cookies)
            self.assertIn(REFRESH_COOKIE,response.cookies)
            self.assertEqual(client.get(reverse('api_session')).json()['role'],'worker' if user==self.worker else 'admin')

    def test_resident_cannot_use_team_sign_in(self):
        response = self.sign_in(self.resident)
        self.assertEqual(response.status_code,200)
        self.assertTrue(response.context['form'].errors)
        self.assertNotIn(ACCESS_COOKIE,response.cookies)

    def test_initial_password_change_is_required_for_pages_and_api(self):
        TeamMember.objects.filter(user=self.worker).update(must_change_password=True)
        response = self.sign_in()
        self.assertRedirects(response,reverse('accounts:password'),fetch_redirect_response=False)
        self.assertRedirects(self.client.get(reverse('workers:dashboard')),reverse('accounts:password'),fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse('api_session')).status_code,403)
        changed = self.client.post(reverse('accounts:password'),{'old_password':self.password,'new_password1':'Changed!secure-password-724','new_password2':'Changed!secure-password-724'})
        self.assertRedirects(changed,reverse('accounts:team_login'))
        self.assertFalse(TeamMember.objects.get(user=self.worker).must_change_password)
        self.assertIsNotNone(JWTSession.objects.get(user=self.worker).revoked_at)
        self.assertEqual(self.client.post(reverse('team_login'),{'username':self.worker.username,'password':'Changed!secure-password-724'}).status_code,302)

    def test_worker_queue_contains_only_assigned_jobs(self):
        self.client.force_login(self.worker)
        response = self.client.get(reverse('workers:dashboard'))
        self.assertContains(response,self.job.title)
        self.assertNotContains(response,self.other_job.title)
        self.assertRedirects(self.client.get(reverse('home')),reverse('workers:dashboard'),fetch_redirect_response=False)
        self.assertRedirects(self.client.get(reverse('dashboard')),reverse('workers:dashboard'),fetch_redirect_response=False)

    def test_worker_cannot_manage_users_or_use_django_admin(self):
        self.client.force_login(self.worker)
        for route in [reverse('team_users'),reverse('edit_team_user',args=[self.other.pk])]:
            self.assertEqual(self.client.get(route).status_code,403)
            self.assertEqual(self.client.post(route,{}).status_code,403)
        self.assertEqual(self.client.get('/admin/').status_code,302)
        self.worker.refresh_from_db()
        self.assertFalse(self.worker.is_staff)

    def test_worker_cannot_update_or_attach_repairs_to_another_job(self):
        self.client.force_login(self.worker)
        self.assertEqual(self.client.post(reverse('staff_update',args=[self.other_job.reference_number]),{'status':'in_progress','note':'Unauthorised change'}).status_code,403)
        self.assertEqual(self.client.post(reverse('repair_evidence',args=[self.other_job.reference_number]),{'note':'Unauthorised repair','photo':self.photo()}).status_code,403)
        response = self.client.patch(reverse('api_status',args=[self.other_job.reference_number]),json.dumps({'status':'in_progress','note':'Unauthorised API'}),content_type='application/json')
        self.assertEqual(response.status_code,403)
        self.assertNotContains(self.client.get(reverse('report_detail',args=[self.other_job.reference_number])),'id="repair-form"')

    def test_worker_starts_job_and_posts_repair_evidence(self):
        self.client.force_login(self.worker)
        self.assertEqual(self.client.post(reverse('staff_update',args=[self.job.reference_number]),{'status':'in_progress','note':'Inspecting the damaged road.'}).status_code,302)
        self.assertEqual(self.client.post(reverse('repair_evidence',args=[self.job.reference_number]),{'note':'Repaired the damaged road surface.','photo':self.photo()}).status_code,302)
        self.job.refresh_from_db()
        self.assertEqual(self.job.status,'resolved')
        self.assertEqual(self.job.resolution_version,1)
        self.assertTrue(self.job.updates.filter(kind='repair',actor=self.worker).exists())
        self.assertFalse(self.job.feedback.exists())

    def test_worker_cannot_reassign_or_complete_without_photo(self):
        self.client.force_login(self.worker)
        self.assertEqual(self.client.post(reverse('staff_update',args=[self.job.reference_number]),{'status':'in_progress','note':'Trying to reassign','assigned_to':self.other.pk}).status_code,403)
        self.assertEqual(self.client.post(reverse('staff_update',args=[self.job.reference_number]),{'status':'resolved','note':'No proof attached'}).status_code,400)
        self.job.refresh_from_db()
        self.assertEqual(self.job.assigned_to,self.worker)
        self.assertEqual(self.job.status,'assigned')

    def test_service_rechecks_assignment_and_requires_worker_repair_photo(self):
        Report.objects.filter(pk=self.job.pk).update(assigned_to=self.other)
        with self.assertRaises(PermissionDenied):
            apply_staff_update(self.job,{'status':'in_progress','note':'Stale assignment'},self.worker)
        with self.assertRaises(ValidationError):
            apply_staff_update(self.other_job,{'status':'resolved','note':'Missing photo'},self.other)

    def test_admin_can_assign_active_worker_but_not_resident(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse('staff_update',args=[self.job.reference_number]),{'status':'assigned','note':'Assigned to another worker','assigned_to':self.other.pk,'assigned_team':'water'})
        self.assertEqual(response.status_code,302)
        self.job.refresh_from_db()
        self.assertEqual(self.job.assigned_to,self.other)
        self.assertIn(self.worker,list(StatusUpdateForm().fields['assigned_to'].queryset))
        self.assertNotIn(self.resident,list(StatusUpdateForm().fields['assigned_to'].queryset))

    def test_admin_creates_worker_without_admin_privileges(self):
        self.client.force_login(self.system)
        response = self.client.post(reverse('platformadmin:accounts'),{'username':'new-team-worker','first_name':'New','role':'worker','team':'roads','password1':'Create!secure-password-537','password2':'Create!secure-password-537'})
        self.assertEqual(response.status_code,302)
        user = get_user_model().objects.get(username='new-team-worker')
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.team_member.must_change_password)
        self.assertEqual(user.team_member.role,'worker')
        self.assertTrue(TeamAudit.objects.filter(actor=self.system,subject=user,action='created').exists())

    def test_system_admin_deactivation_revokes_worker_access(self):
        worker_client = Client()
        self.sign_in(client=worker_client)
        self.client.force_login(self.system)
        url = reverse('platformadmin:account_edit',args=[self.worker.pk])
        response = self.client.post(url,{'role':'worker','team':'roads','is_active':''})
        self.assertEqual(response.status_code,400)
        self.worker.refresh_from_db()
        self.assertTrue(self.worker.is_active)
        response = self.client.post(url,{'role':'worker','team':'roads','is_active':'', 'confirm_access_change':'yes'})
        self.assertEqual(response.status_code,302)
        self.assertFalse(worker_client.get(reverse('api_session')).json()['authenticated'])
        self.assertIsNotNone(JWTSession.objects.get(user=self.worker).revoked_at)

    def test_self_demotion_and_superuser_edits_are_blocked(self):
        self.client.force_login(self.system)
        self.assertEqual(self.client.post(reverse('platformadmin:account_edit',args=[self.system.pk]),{'role':'worker','is_active':''}).status_code,403)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_staff and self.admin.is_active)
        root = get_user_model().objects.create_superuser('protected-root','',self.password)
        self.assertEqual(self.client.post(reverse('platformadmin:account_edit',args=[root.pk]),{'role':'worker'}).status_code,403)

    def test_password_reset_revokes_tokens_and_requires_new_password(self):
        self.sign_in()
        admin_client = Client()
        admin_client.force_login(self.system)
        url = reverse('platformadmin:account_edit',args=[self.worker.pk])
        password_data = {'action':'reset_password','new_password1':'Reset!secure-password-456','new_password2':'Reset!secure-password-456'}
        response = admin_client.post(url,password_data)
        self.assertEqual(response.status_code,400)
        self.assertTrue(self.client.get(reverse('api_session')).json()['authenticated'])
        response = admin_client.post(url,{**password_data,'confirm_password_reset':'yes'})
        self.assertEqual(response.status_code,302)
        self.assertTrue(TeamMember.objects.get(user=self.worker).must_change_password)
        self.assertFalse(self.client.get(reverse('api_session')).json()['authenticated'])

    def test_team_sign_in_limits_failed_attempts_and_rejects_external_next(self):
        for _ in range(8):
            self.client.post(reverse('team_login'),{'username':self.worker.username,'password':'wrong'})
        self.assertEqual(TeamLoginAttempt.objects.count(),8)
        self.assertEqual(self.sign_in().status_code,429)
        TeamLoginAttempt.objects.all().delete()
        response = self.client.post(reverse('team_login'),{'username':self.worker.username,'password':self.password,'next':'https://example.invalid/'})
        self.assertEqual(response['Location'],reverse('workers:dashboard'))

    def test_team_mutations_keep_csrf_protection(self):
        secured = Client(enforce_csrf_checks=True)
        secured.force_login(self.system)
        self.assertEqual(secured.post(reverse('platformadmin:accounts'),{}).status_code,403)

    def test_new_administrator_has_app_access_without_superuser_privileges(self):
        self.client.force_login(self.system)
        response = self.client.post(reverse('platformadmin:accounts'),{'username':'new-site-manager','role':'admin','password1':'Manager!secure-password-537','password2':'Manager!secure-password-537'})
        self.assertEqual(response.status_code,302)
        user = get_user_model().objects.get(username='new-site-manager')
        self.assertTrue(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.has_perm('core.change_report'))
        self.assertFalse(user.has_perm('auth.change_user'))
        self.assertFalse(is_system_administrator(user))
        TeamMember.objects.filter(user=user).update(must_change_password=False)
        role_client = Client()
        role_client.force_login(user)
        self.assertEqual(role_client.get(reverse('platformadmin:dashboard')).status_code,403)
        self.assertEqual(role_client.get(reverse('administration:dashboard')).status_code,200)

    def test_revoked_admin_jwt_cannot_fall_back_to_django_session(self):
        self.sign_in(self.admin)
        JWTSession.objects.filter(user=self.admin).update(revoked_at=timezone.now())
        self.assertFalse(self.client.get(reverse('api_session')).json()['authenticated'])
