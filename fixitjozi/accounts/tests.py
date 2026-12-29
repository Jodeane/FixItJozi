from django.contrib.auth import get_user_model
from django.http import HttpResponse
from django.test import Client, RequestFactory, TestCase
from django.urls import reverse

from .tokens import ACCESS_COOKIE, REFRESH_COOKIE, start_login


class AccountRoutesTests(TestCase):
    def test_both_sign_in_routes_and_previous_bookmarks_work(self):
        for route in ['accounts:login','accounts:team_login','login','team_login']:
            self.assertEqual(self.client.get(reverse(route)).status_code,200)

    def test_canonical_logout_revokes_the_same_shared_tokens(self):
        user = get_user_model().objects.create_user('portal-jwt-resident')
        request = RequestFactory().get('/')
        request.session = {}
        response = start_login(request,HttpResponse(),user)
        self.client.cookies.update(response.cookies)
        copied = Client()
        copied.cookies.update(response.cookies)
        self.assertTrue(self.client.get(reverse('api_session')).json()['authenticated'])
        result = self.client.post(reverse('accounts:logout'))
        self.assertEqual(result.cookies[ACCESS_COOKIE]['max-age'],0)
        self.assertEqual(result.cookies[REFRESH_COOKIE]['max-age'],0)
        self.assertFalse(copied.get(reverse('api_session')).json()['authenticated'])
