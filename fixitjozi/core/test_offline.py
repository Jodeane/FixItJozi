import uuid
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from core.models import Report, ReportEditReceipt, ReportUpdate, UserProfile
from residents.offline_views import SHELL_ASSETS
from django.contrib.staticfiles import finders


class OfflineDeliveryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner=get_user_model().objects.create_user('draft-owner')
        cls.other=get_user_model().objects.create_user('other-draft-owner')
        cls.profile=UserProfile.objects.create(auth_user=cls.owner,phone='+27824441110')
        cls.key=uuid.uuid4()
        cls.issue=Report.objects.create(title='Pothole at the library',issue_type='roads',description='Deep hole.',
            address='Main Road, Midrand',neighbourhood='Halfway House',user=cls.profile,submission_key=cls.key)

    def edit(self,key=None,**extra):
        return self.client.post(reverse('residents:edit_report',args=[self.issue.reference_number]),
            {'submission_token':str(key or uuid.uuid4()),'title':'Updated library pothole','description':'The hole is still deep.',
             'issue_type':'roads','address':'Main Road, Midrand','neighbourhood':'Halfway House',**extra},HTTP_ACCEPT='application/json')

    def test_create_receipt_is_authenticated_owner_only_and_never_cached(self):
        url=reverse('api_submission_receipt',args=[self.key])
        self.assertEqual(self.client.get(url).status_code,401)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code,404)
        self.client.force_login(self.owner)
        response=self.client.get(url)
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()['reference'],self.issue.reference_number)
        self.assertIn('no-store',response['Cache-Control'])
        self.assertNotContains(response,self.profile.phone)

    def test_unknown_receipt_and_invalid_operation_do_not_disclose_reports(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(reverse('api_submission_receipt',args=[uuid.uuid4()])).status_code,404)
        self.assertEqual(self.client.get(reverse('api_submission_receipt',args=[self.key]),{'operation':'unknown'}).status_code,400)

    def test_retried_edit_returns_the_same_receipt_without_reapplying_changes(self):
        self.client.force_login(self.owner)
        key=uuid.uuid4()
        self.assertEqual(self.edit(key).status_code,200)
        self.assertEqual(self.edit(key,title='This retry must not replace the first edit').status_code,200)
        self.issue.refresh_from_db()
        self.assertEqual(self.issue.title,'Updated library pothole')
        self.assertEqual(ReportEditReceipt.objects.count(),1)
        self.assertEqual(self.issue.updates.filter(kind='edit').count(),1)
        response=self.client.get(reverse('api_submission_receipt',args=[key]),{'operation':'edit'})
        self.assertEqual(response.status_code,200)

    def test_completed_edit_can_be_acknowledged_after_the_report_is_assigned(self):
        self.client.force_login(self.owner)
        key=uuid.uuid4()
        self.edit(key)
        Report.objects.filter(pk=self.issue.pk).update(status='assigned')
        self.assertEqual(self.edit(key).status_code,200)
        self.assertEqual(self.issue.updates.filter(kind='edit').count(),1)
        self.assertEqual(self.edit().status_code,409)

    def test_edit_receipts_cannot_be_read_by_another_account(self):
        self.client.force_login(self.owner)
        key=uuid.uuid4()
        self.edit(key)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse('api_submission_receipt',args=[key]),{'operation':'edit'}).status_code,404)
        self.assertEqual(self.edit(key).status_code,403)

    def test_rejected_edit_retains_field_errors_and_does_not_create_a_receipt(self):
        self.client.force_login(self.owner)
        response=self.edit(title='X')
        self.assertEqual(response.status_code,400)
        self.assertIn('title',response.json()['error']['fields'])
        self.assertFalse(ReportEditReceipt.objects.exists())

    def test_json_edit_keeps_csrf_enforcement(self):
        client=Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        response=client.post(reverse('residents:edit_report',args=[self.issue.reference_number]),{},HTTP_ACCEPT='application/json')
        self.assertEqual(response.status_code,403)

    def test_session_reports_only_its_own_account_key(self):
        self.assertIsNone(self.client.get(reverse('api_session')).json()['account_key'])
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(reverse('api_session')).json()['account_key'],str(self.owner.pk))

    def test_offline_shell_has_no_account_content_or_csrf_even_when_requested_signed_in(self):
        self.client.force_login(self.owner)
        response=self.client.get(reverse('offline_report'))
        self.assertEqual(response.status_code,200)
        for text in [self.owner.username,self.profile.phone,'csrfmiddlewaretoken','data-account-key="'+str(self.owner.pk)+'"']:
            self.assertNotContains(response,text)
        self.assertContains(response,'data-offline-shell="true"')
        self.assertIn('public',response['Cache-Control'])

    def test_service_worker_is_same_origin_and_all_pre_cached_assets_exist(self):
        response=self.client.get(reverse('offline_worker'))
        self.assertEqual(response.status_code,200)
        self.assertEqual(response['Service-Worker-Allowed'],'/')
        self.assertContains(response,'credentials:\'omit\'')
        self.assertNotContains(response,'__SHELL_FILES__')
        for path in SHELL_ASSETS:
            self.assertTrue(finders.find(path),path)

    def test_sign_out_sets_the_local_draft_clear_marker(self):
        self.client.force_login(self.owner)
        response=self.client.post(reverse('accounts:logout'))
        self.assertIn('fixit_offline_logout',response.cookies)
        self.assertNotIn('HttpOnly',response.cookies['fixit_offline_logout'].OutputString())
