from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from core.models import Report, TeamMember


class WorkerPortalTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.worker = get_user_model().objects.create_user('isolated-portal-worker')
        TeamMember.objects.create(user=cls.worker,role='worker')
        cls.resident = get_user_model().objects.create_user('isolated-resident')
        cls.own = Report.objects.create(title='Assigned portal job',issue_type='roads',assigned_to=cls.worker,status='assigned')
        cls.other = Report.objects.create(title='An unassigned issue',issue_type='roads')

    def test_resident_cannot_enter_worker_workspace(self):
        self.client.force_login(self.resident)
        self.assertEqual(self.client.get(reverse('workers:dashboard')).status_code,403)

    def test_worker_portal_shows_only_their_queue_and_links(self):
        self.client.force_login(self.worker)
        response = self.client.get(reverse('workers:dashboard'))
        self.assertContains(response,'data-portal="worker"')
        self.assertContains(response,self.own.title)
        self.assertNotContains(response,self.other.title)
        self.assertContains(response,reverse('workers:progress',args=[self.own.reference_number]))

    def test_canonical_worker_progress_uses_shared_assignment_checks(self):
        self.client.force_login(self.worker)
        self.assertEqual(self.client.post(reverse('workers:progress',args=[self.other.reference_number]),{'status':'in_progress','note':'Wrong job'}).status_code,403)
        result = self.client.post(reverse('workers:progress',args=[self.own.reference_number]),{'status':'in_progress','note':'Starting inspection'})
        self.assertEqual(result.status_code,302)
        self.own.refresh_from_db()
        self.assertEqual(self.own.status,'in_progress')
