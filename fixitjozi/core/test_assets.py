import json
import uuid
import xml.etree.ElementTree as ET
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.urls import reverse
from .models import RegisteredAsset, Report, TeamMember, UserProfile
from .forms import ReportForm
from .services import create_report
from administration.forms import AssetForm


class AssetReportingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users=get_user_model().objects
        cls.admin=users.create_user("asset-admin",is_staff=True)
        cls.worker=users.create_user("asset-worker")
        TeamMember.objects.create(user=cls.worker,role="worker")
        cls.resident=users.create_user("asset-resident")
        cls.profile=UserProfile.objects.create(auth_user=cls.resident,phone="+27823330001")
        cls.asset=RegisteredAsset.objects.create(code="MID-LIGHT-001",name="Library entrance light",asset_type="streetlight",category="electricity",
            address="Church Street, Midrand",neighbourhood="Halfway House",latitude=-25.9992,longitude=28.1263,created_by=cls.admin)
        cls.payload={"code":"MID-BIN-002","name":"Library bin","asset_type":"bin","category":"waste","address":"Church Street, Midrand",
            "neighbourhood":"Halfway House","latitude":-25.9992,"longitude":28.1263,"is_active":"on"}

    def report_form(self, **extra):
        return ReportForm({"asset_token":str(self.asset.public_id),"title":"The asset needs repair","description":"The light is not working.",**extra})

    def test_only_administrators_manage_assets_and_download_labels(self):
        routes=[reverse("administration:assets"),reverse("administration:asset_edit",args=[self.asset.pk]),
            reverse("administration:asset_qr",args=[self.asset.pk]),reverse("administration:asset_label",args=[self.asset.pk])]
        for user in [self.worker,self.resident]:
            self.client.force_login(user)
            for route in routes:
                self.assertEqual(self.client.get(route).status_code,403)
        self.assertEqual(self.client.post(routes[0],self.payload).status_code,403)

    def test_admin_registration_records_actor_and_normalizes_unique_code(self):
        self.client.force_login(self.admin)
        response=self.client.post(reverse("administration:assets"),{**self.payload,"code":"mid-bin-002"})
        self.assertEqual(response.status_code,302)
        asset=RegisteredAsset.objects.get(code="MID-BIN-002")
        self.assertEqual((asset.created_by,asset.updated_by),(self.admin,self.admin))
        self.assertFalse(AssetForm({**self.payload,"code":"mid-bin-002"}).is_valid())

    def test_asset_form_rejects_invalid_coordinates_and_unsafe_codes(self):
        for extra in [{"latitude":"nan"},{"longitude":181},{"code":"../../invalid"},{"code":"bad_code"}]:
            with self.subTest(extra=extra):
                self.assertFalse(AssetForm({**self.payload,**extra}).is_valid())

    def test_public_asset_page_identifies_location_without_exposing_staff(self):
        response=self.client.get(reverse("asset_detail",args=[self.asset.public_id]))
        self.assertContains(response,self.asset.code)
        self.assertContains(response,"Church Street, Midrand")
        self.assertContains(response,f'?asset={self.asset.public_id}')
        self.assertNotContains(response,self.admin.username)

    def test_qr_outputs_a_real_svg_for_the_same_origin_asset_link(self):
        self.client.force_login(self.admin)
        url=reverse("administration:asset_qr",args=[self.asset.pk])
        response=self.client.get(url,{"download":1})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response["Content-Type"],"image/svg+xml")
        root=ET.fromstring(response.content)
        self.assertTrue(root.findall("{http://www.w3.org/2000/svg}path"))
        self.assertIn("attachment",response["Content-Disposition"])
        with patch("administration.insight_views.qr_svg",return_value=b"<svg/>") as render_qr:
            self.client.get(url,{"target":"https://untrusted.example"})
        render_qr.assert_called_once_with("http://testserver"+reverse("asset_detail",args=[self.asset.public_id]))

    def test_scanned_asset_context_survives_the_sign_in_redirect(self):
        url=reverse("residents:report")+f'?asset={self.asset.public_id}'
        response=self.client.get(url)
        self.assertEqual(response.status_code,302)
        self.assertIn("asset%3D",response["Location"])
        self.client.force_login(self.resident)
        response=self.client.get(url)
        self.assertEqual(response.context["form"].asset,self.asset)
        self.assertEqual(response.context["form"]["latitude"].value(),self.asset.latitude)
        self.assertEqual(response.context["form"]["issue_type"].value(),"electricity")

    def test_asset_report_uses_registry_location_instead_of_forged_post_values(self):
        form=self.report_form(latitude=1,longitude=2,address="Unrelated address",neighbourhood="Noordwyk")
        self.assertTrue(form.is_valid(),form.errors)
        issue,_=create_report(form,self.profile)
        self.assertEqual((issue.asset,issue.address,issue.latitude,issue.longitude),(self.asset,self.asset.address,self.asset.latitude,self.asset.longitude))
        self.assertEqual(issue.asset_label,"MID-LIGHT-001 · Library entrance light")
        self.assertEqual(issue.priority,"unreviewed")

    def test_api_accepts_asset_token_and_returns_saved_asset_identity(self):
        self.client.force_login(self.resident)
        response=self.client.post(reverse("api_reports"),json.dumps({"asset_token":str(self.asset.public_id),"title":"The bin needs attention","description":"The door is broken."}),content_type="application/json")
        self.assertEqual(response.status_code,201,response.content)
        item=response.json()["report"]
        self.assertIn("MID-LIGHT-001",item["asset"]["label"])
        self.assertEqual(item["location"]["latitude"],self.asset.latitude)

    def test_asset_updates_do_not_rewrite_existing_report_snapshots(self):
        form=self.report_form()
        self.assertTrue(form.is_valid())
        issue,_=create_report(form,self.profile)
        self.client.force_login(self.admin)
        original_public_id=self.asset.public_id
        self.client.post(reverse("administration:asset_edit",args=[self.asset.pk]),{**self.payload,"code":"MID-LIGHT-001","name":"Renamed light","latitude":-25.97})
        self.asset.refresh_from_db()
        issue.refresh_from_db()
        self.assertEqual(self.asset.public_id,original_public_id)
        self.assertEqual(issue.latitude,-25.9992)
        self.assertIn("Library entrance light",issue.asset_label)

    def test_report_edits_keep_saved_identity_and_coordinates_after_registry_changes(self):
        form=self.report_form()
        self.assertTrue(form.is_valid())
        issue,_=create_report(form,self.profile)
        RegisteredAsset.objects.filter(pk=self.asset.pk).update(latitude=-25.90)
        self.client.force_login(self.resident)
        response=self.client.post(reverse("residents:edit_report",args=[issue.reference_number]),
            {"title":"Corrected description title","description":"Still not working","issue_type":"electricity","latitude":0,"longitude":0,"address":"Wrong place"})
        self.assertEqual(response.status_code,302)
        issue.refresh_from_db()
        self.assertEqual((issue.latitude,issue.longitude,issue.asset_id),(-25.9992,28.1263,self.asset.pk))

    def test_retired_or_unknown_assets_do_not_accept_new_reports(self):
        self.asset.is_active=False
        self.asset.save()
        response=self.client.get(reverse("asset_detail",args=[self.asset.public_id]))
        self.assertContains(response,"has been retired")
        self.assertNotContains(response,'id="report-asset"')
        form=self.report_form()
        self.assertFalse(form.is_valid())
        self.assertIn("asset_token",form.errors)
        self.assertFalse(self.report_form(asset_token=str(uuid.uuid4())).is_valid())

    def test_retirement_during_submission_rolls_back_report_creation(self):
        form=self.report_form()
        self.assertTrue(form.is_valid())
        RegisteredAsset.objects.filter(pk=self.asset.pk).update(is_active=False)
        with self.assertRaises(ValidationError):
            create_report(form,self.profile)
        self.assertFalse(Report.objects.exists())

    def test_malformed_asset_context_and_unknown_public_links_are_404(self):
        self.client.force_login(self.resident)
        self.assertEqual(self.client.get(reverse("residents:report"),{"asset":"bad-uuid"}).status_code,404)
        self.assertEqual(self.client.get(reverse("asset_detail",args=[uuid.uuid4()])).status_code,404)

    def test_public_asset_page_lists_only_open_reports_for_that_asset(self):
        issue=Report.objects.create(title="Linked open issue",issue_type="electricity",asset=self.asset)
        Report.objects.create(title="Linked repaired issue",issue_type="electricity",asset=self.asset,status="resolved")
        Report.objects.create(title="Different unlinked issue",issue_type="electricity")
        response=self.client.get(reverse("asset_detail",args=[self.asset.public_id]))
        self.assertContains(response,issue.title)
        self.assertNotContains(response,"Linked repaired issue")
        self.assertNotContains(response,"Different unlinked issue")

    def test_asset_creation_enforces_csrf(self):
        client=Client(enforce_csrf_checks=True)
        client.force_login(self.admin)
        self.assertEqual(client.post(reverse("administration:assets"),self.payload).status_code,403)
