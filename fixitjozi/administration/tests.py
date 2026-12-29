from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from core.models import Report, TeamMember


class AdministratorPortalTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create_user('portal-admin',is_staff=True)
        cls.worker = get_user_model().objects.create_user('portal-worker')
        TeamMember.objects.create(user=cls.worker,role='worker')
        cls.job = Report.objects.create(title='Portal boundaries',issue_type='roads',neighbourhood='Vorna Valley',
            assigned_team='roads',assigned_to=cls.worker,status='assigned')

    def test_administration_requires_team_sign_in(self):
        response = self.client.get(reverse('administration:dashboard'))
        self.assertEqual(response.status_code,302)
        self.assertIn(reverse('accounts:team_login'),response['Location'])

    def test_worker_cannot_enter_admin_dashboard_or_mutate_through_admin_urls(self):
        self.client.force_login(self.worker)
        self.assertEqual(self.client.get(reverse('administration:dashboard')).status_code,403)
        self.assertEqual(self.client.post(reverse('administration:progress',args=[self.job.reference_number]),{'status':'in_progress','note':'Wrong portal'}).status_code,403)
        self.job.refresh_from_db()
        self.assertEqual(self.job.status,'assigned')

    def test_admin_navigation_points_at_its_own_user_management(self):
        self.client.force_login(self.admin)
        page = self.client.get(reverse('administration:dashboard'))
        self.assertContains(page,'data-portal="admin"')
        self.assertContains(page,reverse('administration:departments'))
        self.assertContains(page,reverse('administration:workers'))
        self.assertNotContains(page, "Users &amp; team")

    def test_report_queue_filters_combine_search_status_category_location_team_and_allocation(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse('administration:dashboard'), {
            'q': self.job.reference_number, 'status': 'assigned', 'category': 'roads', 'priority': 'unreviewed',
            'neighbourhood': 'Vorna Valley', 'department': 'roads', 'allocation': 'allocated', 'sort': 'priority',
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['page_obj'].object_list), [self.job])
        self.assertContains(response, 'Search reports')

    def test_report_queue_rejects_invalid_date_ranges(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse('administration:dashboard'), {
            'start_date': '2026-11-14', 'end_date': '2026-11-01',
        })
        self.assertEqual(response.status_code, 400)
