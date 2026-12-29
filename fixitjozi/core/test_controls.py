"""Language selection and progressive controls must preserve the server contract."""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import translation
from django.utils.translation import gettext

from .languages import LANGUAGE_OPTIONS
from .models import UserProfile
from tools.check_translations import audit


class LanguageControlsTests(TestCase):
    def test_all_eleven_text_languages_have_real_navigation_translations(self):
        self.assertEqual({code for code, _ in settings.LANGUAGES}, {"en", "af", "zu", "xh", "nso", "st", "tn", "ss", "ve", "ts", "nr"})
        for language in LANGUAGE_OPTIONS:
            with self.subTest(language=language["code"]), translation.override(language["code"]):
                self.assertEqual(translation.get_language_info(language["code"])["name_local"], language["name"])
                if language["code"] != "en":
                    self.assertNotEqual(gettext("Home"), "Home")
                    self.assertNotEqual(gettext("Report an issue"), "Report an issue")
                    self.assertNotEqual(gettext("Verify & sign in"), "Verify & sign in")

    def test_post_language_sets_a_persistent_cookie_and_keeps_the_task(self):
        for code, _ in settings.LANGUAGES:
            response = self.client.post(reverse("set_language"), {"language": code, "next": "/pulse/?category=roads"})
            self.assertEqual(response.status_code, 302)
            self.assertEqual(response["Location"], "/pulse/?category=roads")
            self.assertEqual(response.cookies[settings.LANGUAGE_COOKIE_NAME].value, code)
            page = self.client.get(response["Location"])
            self.assertContains(page, f'<html lang="{code}">')

    def test_bad_language_and_external_return_url_are_not_accepted(self):
        response = self.client.post(reverse("set_language"), {"language": "xx", "next": "https://example.invalid/"})
        self.assertNotIn("example.invalid", response["Location"])
        self.assertNotIn(settings.LANGUAGE_COOKIE_NAME, response.cookies)

    def test_language_post_keeps_csrf_protection(self):
        response = Client(enforce_csrf_checks=True).post(reverse("set_language"), {"language": "af"})
        self.assertEqual(response.status_code, 403)

    def test_supported_languages_render_the_public_and_auth_pages(self):
        for code, _ in settings.LANGUAGES:
            self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = code
            for name in ["landing", "login", "home", "pulse", "help"]:
                with self.subTest(language=code, page=name):
                    response = self.client.get(reverse(name))
                    self.assertEqual(response.status_code, 200)
                    self.assertContains(response, f'<html lang="{code}">')

    def test_native_language_fallback_and_upload_contract_remain_in_html(self):
        response = self.client.get(reverse("login"))
        for language in LANGUAGE_OPTIONS:
            self.assertContains(response, f'value="{language["code"]}" data-english=')
        user = get_user_model().objects.create_user("upload-resident")
        UserProfile.objects.create(auth_user=user, phone="+27825550000")
        self.client.force_login(user)
        page = self.client.get(reverse("report"))
        self.assertContains(page, 'name="photos"')
        self.assertContains(page, 'enctype="multipart/form-data"')
        self.assertContains(page, "Pictures are sent with your report.")
        self.assertNotContains(page, "Uploaded")

    def test_catalog_coverage_and_placeholders_match_documented_fallbacks(self):
        result = audit()
        self.assertEqual(len(result), 11)
        for code, row in result.items():
            self.assertGreater(row["translated"], 0)
            self.assertEqual(row["translated"] + row["missing"], row["total"])
