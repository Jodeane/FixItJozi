from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from core.models import UserProfile


class ResidentPortalTests(TestCase):
    def test_dashboard_requires_sign_in_and_old_welcome_still_loads(self):
        response = self.client.get(reverse('residents:home'))
        self.assertEqual(response.status_code,302)
        self.assertIn(reverse('accounts:login'),response['Location'])
        self.assertEqual(self.client.get('/home/').status_code,200)

    def test_resident_has_own_navigation_and_reporting_screen(self):
        user = get_user_model().objects.create_user('portal-resident')
        UserProfile.objects.create(auth_user=user,phone='+27820001122')
        self.client.force_login(user)
        response = self.client.get(reverse('residents:home'))
        self.assertContains(response,'data-portal="resident"')
        self.assertContains(response,reverse('residents:report'))
        self.assertNotContains(response,'Users &amp; team')
        report = self.client.get(reverse('residents:report'))
        self.assertContains(report,'residents/js/report.js')
