from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from core.models import Report, RegisteredAsset, TeamMember, ReportUpdate, UserProfile, ResolutionFeedback
from .analytics import analytics_data


class AdministratorAnalyticsTests(TestCase):
    def setUp(self):
        self.now = timezone.now()
        self.admin = get_user_model().objects.create_user("analytics-admin", is_staff=True)
        self.worker = get_user_model().objects.create_user("analytics-worker")
        TeamMember.objects.create(user=self.worker, role="worker")
        self.resident = get_user_model().objects.create_user("analytics-resident")

    def issue(self, days, **values):
        item = Report.objects.create(title="Recorded road issue", issue_type="roads", neighbourhood="Vorna Valley", **values)
        Report.objects.filter(pk=item.pk).update(created_at=self.now-timedelta(days=days))
        item.refresh_from_db()
        return item

    def metrics(self, **filters):
        return analytics_data({"period":"30", **filters}, self.now)

    def test_analytics_requires_administrator_for_pages_and_filter_requests(self):
        url = reverse("administration:analytics")
        self.assertEqual(self.client.get(url).status_code,302)
        for user in [self.worker, self.resident]:
            self.client.force_login(user)
            self.assertEqual(self.client.get(url,{"period":"all"}).status_code,403)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(url),"Know what needs attention")

    def test_short_period_does_not_hide_older_open_workload(self):
        self.issue(80, assigned_to=self.worker, assigned_team="roads")
        self.issue(2)
        data = self.metrics()
        self.assertEqual((data["incoming"],data["open_total"],data["aged_total"],data["unassigned"]),(1,2,1,1))
        self.assertEqual(data["teams"][0]["total"]+data["teams"][1]["total"],2)

    def test_age_bands_partition_backlog_at_exact_boundaries(self):
        for days in [0,6,7,13,14,29,30,60]:
            self.issue(days)
        self.issue(20,status="resolved")
        data = self.metrics()
        self.assertEqual([row["count"] for row in data["ageing"]],[2,2,2,2])
        self.assertEqual(sum(row["count"] for row in data["ageing"]),data["open_total"])

    def test_resolution_samples_use_latest_recorded_date_and_exclude_reopened_or_missing(self):
        self.issue(4,status="resolved",resolved_at=self.now-timedelta(days=3))
        self.issue(4,status="resolved",resolved_at=self.now-timedelta(days=1))
        self.issue(3,status="resolved")
        self.issue(2,status="in_progress",resolved_at=self.now-timedelta(days=1))
        data = self.metrics()
        self.assertEqual((data["timed_count"],data["mean_hours"],data["median_hours"]),(2,48.0,48.0))
        self.assertEqual(data["missing_completion_dates"],1)

    def test_period_tracks_resolution_date_even_when_report_was_created_earlier(self):
        self.issue(100,status="resolved",resolved_at=self.now-timedelta(days=2))
        self.issue(100,status="resolved",resolved_at=self.now-timedelta(days=60))
        data = self.metrics()
        self.assertEqual((data["incoming"],data["completed_total"],data["timed_count"]),(0,1,1))
        self.assertEqual(data["mean_hours"],98*24)

    def test_invalid_or_future_dates_do_not_produce_negative_or_inferred_times(self):
        self.issue(1,status="resolved",resolved_at=self.now-timedelta(days=2))
        self.issue(1,status="resolved",resolved_at=self.now+timedelta(days=1))
        self.issue(-2)
        data = self.metrics()
        self.assertIsNone(data["mean_hours"])
        self.assertIsNone(data["median_hours"])
        self.assertEqual(data["invalid_completion_dates"],2)
        self.assertEqual(data["open_total"],0)

    def test_filters_apply_to_backlog_new_reports_and_resolution_samples(self):
        self.issue(1)
        outside = self.issue(1)
        Report.objects.filter(pk=outside.pk).update(neighbourhood="Noordwyk",issue_type="water")
        data = self.metrics(category="roads",neighbourhood="Vorna Valley")
        self.assertEqual((data["incoming"],data["open_total"]),(1,1))

    def test_recurring_groups_are_separate_for_assets_and_unregistered_area_reports(self):
        asset = RegisteredAsset.objects.create(code="AN-LIGHT",name="Library light",asset_type="streetlight",category="electricity",
            address="Main Road",neighbourhood="Vorna Valley",latitude=-26,longitude=28)
        for days in [1,2]:
            self.issue(days,asset=asset)
            self.issue(days)
        data = self.metrics()
        self.assertEqual(len(data["recurring_assets"]),1)
        self.assertEqual(len(data["recurring_areas"]),1)
        self.assertEqual(data["recurring_assets"][0]["total"],2)
        self.assertEqual(data["recurring_areas"][0]["total"],2)

    def test_workload_and_oldest_report_order_are_based_on_current_assignment(self):
        older = self.issue(90,assigned_to=self.worker,assigned_team="roads",status="in_progress")
        self.issue(2,assigned_to=self.worker,assigned_team="roads")
        self.worker.is_active=False
        self.worker.save()
        data = self.metrics()
        self.assertEqual(data["people"][0]["total"],2)
        self.assertFalse(data["people"][0]["assigned_to__is_active"])
        self.assertEqual(data["people"][0]["in_progress"],1)
        self.assertEqual(data["oldest_reports"][0].pk,older.pk)

    def test_missing_neighbourhoods_are_not_misrepresented_as_a_shared_location(self):
        first=self.issue(1)
        second=self.issue(2)
        Report.objects.filter(pk__in=[first.pk,second.pk]).update(neighbourhood="")
        self.assertEqual(self.metrics()["recurring_areas"],[])

    def test_expanded_operational_kpis_use_current_assignment_and_confirmation_state(self):
        assigned = self.issue(2, status="in_progress", priority="high", assigned_to=self.worker, assigned_team="roads")
        ReportUpdate.objects.create(report=assigned, status="in_progress", kind="reopened")
        self.issue(4, assigned_team="water", priority="unreviewed")
        self.issue(8, priority="medium")
        reporter = UserProfile.objects.create(phone="+27821110001", auth_user=self.resident)
        confirmed = self.issue(3, status="resolved", priority="low", resolved_at=self.now-timedelta(days=1), user=reporter)
        confirmed.resolution_version = 1
        confirmed.save(update_fields=["resolution_version"])
        ResolutionFeedback.objects.create(report=confirmed, user=reporter, is_resolved=True, resolution_version=1)

        data = self.metrics()
        self.assertEqual(data["total"], 4)
        self.assertEqual(data["incoming"], 4)
        self.assertEqual(data["open_total"], 3)
        self.assertEqual(data["resolved_current"], 1)
        self.assertEqual(data["confirmed_total"], 1)
        self.assertEqual(data["reopened_total"], 1)
        self.assertEqual(data["allocated_total"], 2)
        self.assertEqual(data["unassigned"], 1)
        self.assertEqual(data["awaiting_assessment"], 1)
        self.assertEqual(data["high_open"], 1)
        self.assertEqual(len(data["categories"]), 1)
        self.assertTrue(data["creation_trend"])

    def test_dashboard_filters_apply_together_without_date_filtering_current_backlog(self):
        self.issue(120, status="in_progress", priority="high", assigned_team="roads")
        self.issue(1, status="logged", priority="low", assigned_team="water")
        data = analytics_data({"period": "30", "category": "roads", "status": "in_progress",
            "priority": "high", "department": "roads", "allocation": "allocated"}, self.now)
        self.assertEqual((data["total"], data["incoming"], data["open_total"]), (1, 0, 1))

    def test_date_range_filters_new_and_resolution_period_without_dropping_backlog(self):
        old_open = self.issue(100)
        in_range = self.issue(4, status="resolved", resolved_at=self.now-timedelta(days=2))
        outside = self.issue(40, status="resolved", resolved_at=self.now-timedelta(days=35))
        data = analytics_data({"period": "all", "start_date": (self.now-timedelta(days=7)).date(),
            "end_date": (self.now-timedelta(days=1)).date()}, self.now)
        self.assertEqual(data["incoming"], 1)
        self.assertEqual(data["open_total"], 1)
        self.assertEqual(data["completed_total"], 1)
        self.assertEqual(data["oldest_reports"][0].pk, old_open.pk)

    def test_invalid_date_order_is_rejected_by_analytics_filter(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("administration:analytics"), {
            "start_date": "2026-11-14", "end_date": "2026-11-01",
        })
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "End date must be on or after the start date", status_code=400)

    def test_csv_export_is_authorized_filtered_and_omits_personal_report_content(self):
        profile = UserProfile.objects.create(phone="+27821110002", auth_user=self.resident)
        issue = self.issue(3, user=profile)
        Report.objects.filter(pk=issue.pk).update(title="Private resident title", description="Private private detail")
        self.client.force_login(self.admin)
        response = self.client.get(reverse("administration:analytics_export"), {"period": "all", "category": "roads"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response["Content-Type"])
        self.assertIn(issue.reference_number, response.content.decode())
        self.assertIn("Current open workload", response.content.decode())
        self.assertNotIn(profile.phone, response.content.decode())
        self.assertNotIn(issue.title, response.content.decode())
        self.assertNotIn("Private private detail", response.content.decode())

        self.client.force_login(self.worker)
        self.assertEqual(self.client.get(reverse("administration:analytics_export")).status_code, 403)

    def test_invalid_filters_show_errors_and_empty_metrics_have_clear_copy(self):
        self.client.force_login(self.admin)
        url=reverse("administration:analytics")
        self.assertEqual(self.client.get(url,{"period":"-10"}).status_code,400)
        self.assertEqual(self.client.get(url,{"category":"unknown"}).status_code,400)
        response=self.client.get(url)
        self.assertContains(response,"No usable recorded resolution times")
        self.assertNotContains(response,"0.0 h")
        response=self.client.get(url,{"category":"roads"})
        self.assertEqual(response.context["filter_form"]["period"].value(),"90")
        self.assertEqual(response.context["metrics"]["period"],"90")
