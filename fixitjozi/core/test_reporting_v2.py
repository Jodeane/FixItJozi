"""Evidence limits, real map locations and revocable JWT sign-in contracts."""
from datetime import timedelta
from io import BytesIO
import json
from tempfile import TemporaryDirectory

import jwt
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import HttpResponse
from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .forms import ReportForm
from .models import JWTSession, Report, UserProfile
from .services import create_report
from .tokens import ACCESS_COOKIE, REFRESH_COOKIE, decode, encode, signing_key, start_login


class ReportingV2Tests(TestCase):
    def setUp(self):
        media = TemporaryDirectory()
        self.addCleanup(media.cleanup)
        settings = override_settings(MEDIA_ROOT=media.name)
        settings.enable()
        self.addCleanup(settings.disable)
        self.user = get_user_model().objects.create_user('reporting-v2')
        self.profile = UserProfile.objects.create(auth_user=self.user, phone='+27821231234')
        self.data = {'title':'Broken pavement at the clinic', 'issue_type':'roads', 'description':'Needs repair', 'address':'Main Road, Midrand', 'neighbourhood':'Halfway House'}

    def image(self, name='photo.png'):
        output = BytesIO()
        Image.new('RGB', (40, 30), '#d3e5a5').save(output, 'PNG')
        return SimpleUploadedFile(name, output.getvalue(), content_type='image/png')

    def make_report(self, count=3):
        form = ReportForm(self.data, {'photos':[self.image(f'photo-{i}.png') for i in range(count)]})
        self.assertTrue(form.is_valid(), form.errors)
        return create_report(form, self.profile)[0]

    def jwt_client(self):
        request = RequestFactory().get('/')
        request.session = {}
        response = start_login(request, HttpResponse(), self.user)
        client = Client()
        client.cookies.update(response.cookies)
        return client

    def test_three_photos_are_sanitised_and_publicly_available(self):
        report = self.make_report()
        self.assertEqual(len(report.evidence_photos), 3)
        for picture in report.evidence_photos:
            with Image.open(picture['file'].path) as image:
                self.assertEqual(image.format, 'JPEG')
        data = self.client.get(reverse('api_report', args=[report.reference_number])).json()['report']
        self.assertEqual(len(data['photo_urls']), 3)

    def test_four_pictures_and_invalid_content_are_rejected(self):
        form = ReportForm(self.data, {'photos':[self.image() for _ in range(4)]})
        self.assertFalse(form.is_valid())
        self.assertIn('photos', form.errors)
        bad = SimpleUploadedFile('fake.png', b'not an image', content_type='image/png')
        self.assertFalse(ReportForm(self.data, {'photos':[bad]}).is_valid())

    def test_edit_keeps_saved_pictures_and_enforces_combined_limit(self):
        report = self.make_report()
        original = [picture['url'] for picture in report.evidence_photos]
        form = ReportForm(self.data, instance=report)
        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        self.assertEqual([picture['url'] for picture in report.evidence_photos], original)
        too_many = ReportForm(self.data, {'photos':[self.image()]}, instance=report)
        self.assertFalse(too_many.is_valid())

    def test_replace_primary_remove_extra_and_add_new_pictures(self):
        report = self.make_report()
        before = report.evidence_photos
        form = ReportForm({**self.data, 'remove_photos':json.dumps(['primary',before[1]['key']])}, {'photos':[self.image('replacement.png')]}, instance=report)
        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        self.assertEqual(len(report.evidence_photos), 2)
        self.assertEqual(report.photo.url, before[2]['url'])
        self.assertNotEqual(report.evidence_photos[1]['url'], before[0]['url'])

    def test_cannot_remove_another_reports_picture(self):
        report = self.make_report(1)
        form = ReportForm({**self.data,'remove_photos':'["99999"]'}, instance=report)
        self.assertFalse(form.is_valid())
        self.assertIn('remove_photos', form.errors)

    def test_transcript_is_editable_evidence_and_persists(self):
        form = ReportForm({**self.data,'description':'','voice_transcript':'A water pipe is leaking near the gate.'})
        self.assertTrue(form.is_valid(), form.errors)
        report = create_report(form, self.profile)[0]
        self.assertContains(self.client.get(reverse('report_detail',args=[report.reference_number])), report.voice_transcript)

    def test_neighbourhood_only_location_gets_an_explicitly_approximate_pin(self):
        report = self.make_report(0)
        self.assertIsNotNone(report.latitude)
        self.assertEqual(report.location_accuracy, 'area')
        data = self.client.get(reverse('api_pulse')).json()
        self.assertTrue(data['reports'][0]['approximate'])

    def test_unknown_address_is_visible_as_unlocated_instead_of_disappearing(self):
        report = Report.objects.create(title='Unknown location report',issue_type='roads',address='Unverified Extension 7')
        data = self.client.get(reverse('api_pulse')).json()
        self.assertEqual((data['total'], data['unlocated_total']), (1,1))
        self.assertContains(self.client.get(reverse('pulse')), report.title)

    def test_community_map_includes_pins_beyond_first_list_page(self):
        for index in range(13):
            Report.objects.create(title=f'Report {index}',issue_type='roads',latitude=-26,longitude=28.1,neighbourhood='Halfway House')
        response = self.client.get(reverse('community'))
        self.assertEqual(len(response.context['page_obj']),12)
        self.assertEqual(len(response.context['map_reports']),13)

    def test_jwt_authenticates_without_a_django_login_session(self):
        client = self.jwt_client()
        self.assertEqual(client.get(reverse('api_session')).json()['authenticated'],True)
        self.assertNotIn('_auth_user_id',client.session)
        self.assertTrue(client.cookies[ACCESS_COOKIE]['httponly'])

    def test_expired_access_renews_from_refresh_cookie(self):
        client = self.jwt_client()
        session = decode(client.cookies[ACCESS_COOKIE].value,'access')
        payload = jwt.decode(encode(session),signing_key(),algorithms=['HS256'],options={'verify_aud':False})
        payload['exp'] = int((timezone.now()-timedelta(seconds=2)).timestamp())
        client.cookies[ACCESS_COOKIE] = jwt.encode(payload, signing_key(), algorithm='HS256')
        response = client.get(reverse('api_session'))
        self.assertTrue(response.json()['authenticated'])
        self.assertIn(ACCESS_COOKIE,response.cookies)

    def test_logout_revokes_copied_tokens_and_clears_both_cookies(self):
        client = self.jwt_client()
        copied = Client()
        copied.cookies.update(client.cookies)
        self.assertEqual(client.get(reverse('logout')).status_code,405)
        response = client.post(reverse('logout'))
        self.assertEqual(response.cookies[ACCESS_COOKIE]['max-age'],0)
        self.assertEqual(response.cookies[REFRESH_COOKIE]['max-age'],0)
        self.assertFalse(copied.get(reverse('api_session')).json()['authenticated'])
        self.assertIsNotNone(JWTSession.objects.get().revoked_at)

    def test_invalid_signature_type_and_account_changes_are_rejected(self):
        client = self.jwt_client()
        session = decode(client.cookies[ACCESS_COOKIE].value,'access')
        for bad in [encode(session,'refresh'), 'invalid.jwt.token']:
            client.cookies[ACCESS_COOKIE] = bad
            self.assertFalse(client.get(reverse('api_session')).json()['authenticated'])
        client = self.jwt_client()
        self.user.set_password('changed-password-for-test')
        self.user.save()
        self.assertFalse(client.get(reverse('api_session')).json()['authenticated'])

    def test_jwt_writes_still_require_csrf(self):
        client = self.jwt_client()
        secured = Client(enforce_csrf_checks=True)
        secured.cookies.update(client.cookies)
        self.assertEqual(secured.post(reverse('api_reports'),self.data).status_code,403)

    def test_approximate_report_does_not_claim_an_exact_duplicate_distance(self):
        from .nearby import nearby_reports
        report = self.make_report(0)
        self.assertEqual(nearby_reports('roads',report.latitude,report.longitude),[])
        self.assertEqual(nearby_reports('roads',neighbourhood='Halfway House')[0][1],None)

    def test_malformed_signed_session_identifier_is_rejected(self):
        client = self.jwt_client()
        payload = jwt.decode(client.cookies[ACCESS_COOKIE].value,signing_key(),algorithms=['HS256'],options={'verify_aud':False})
        payload['sid'] = 'bad-id'
        client.cookies[ACCESS_COOKIE] = jwt.encode(payload,signing_key(),algorithm='HS256')
        self.assertFalse(client.get(reverse('api_session')).json()['authenticated'])

    def test_admin_logout_also_revokes_resident_jwt_cookies(self):
        client = self.jwt_client()
        staff = get_user_model().objects.create_user('admin-session-staff',is_staff=True)
        client.force_login(staff)
        response = client.post('/admin/logout/')
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.cookies[REFRESH_COOKIE]['max-age'],0)
        self.assertIsNotNone(JWTSession.objects.get().revoked_at)
