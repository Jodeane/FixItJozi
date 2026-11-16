# Administrator analytics and QR asset reporting

## Administrator analytics

Open **Analytics** in the administrator navigation, at `/administration/analytics/`.
Workers, residents and anonymous visitors cannot read the analytics. Choose the
last 30, 90 or 365 days, or all recorded time, and optionally filter category and
neighbourhood. Invalid filter values show errors instead of changing the scope
silently. Results use the saved project reports; there is no municipal data feed.

The metrics deliberately use different, labelled time scopes:

| Metric | Scope and definition |
| --- | --- |
| New reports | Reports created during the selected period. |
| Workload | All currently open reports, regardless of submission date, within the category/neighbourhood filters. Grouped by current team and assignee; unassigned work and inactive assignees remain visible. Staff rows show up to the 20 largest assignment groups. |
| Ageing | Current backlog age since original submission, including assignment and repair waiting time. Bands are under 7, 7–13, 14–29 and 30+ days. These are not promised deadlines. The ten oldest open reports link to their details. |
| Recorded resolution times | Currently resolved reports whose latest `resolved_at` falls in the selected period and is between their submission date and the present. Mean and median are elapsed hours from original submission, including waiting time. Currently reopened reports are excluded. |
| Missing or inconsistent dates | Counts across all dates in the selected category/neighbourhood. Missing dates, negative intervals and future completion dates are excluded from timing samples, rather than inferred or treated as zero. Missing dates cannot be assigned to a completion period. |
| Recurring patterns | At least two reports created in the selected period with the same registered asset and category, or the same recorded neighbourhood and category for reports without an asset. Up to ten groups of each kind are shown. Missing neighbourhoods are excluded. A group suggests review; it does not prove duplicated reports or repeat physical failures. |

Timing measures the latest staff resolution mark, not active labour hours, each
individual repair attempt, or the original reporter's confirmation time. There
are no inferred service-level promises. Reassignment changes current workloads;
past staffing performance is not reconstructed from the current assignee.

Implementation: `administration/analytics.py` computes the metrics;
`administration/insight_views.py` validates access/filters and renders the page.
Semantic tables, age bars, empty states and a visible calculation guide provide
the same information without JavaScript or a third-party chart service.

The COJ Administrator overview at `/administration/` also shows an operational
summary. “Total reports recorded” uses all saved reports. “New reports” uses
the last 90 days on that overview. Open workload
and allocation cards include all report ages. An item is allocated when it has
an active worker assignment or a saved responsible team; otherwise it is
unallocated. “Resident confirmed” requires a positive confirmation by the
original reporter for the current resolution version. “Reopened” counts open
reports with a saved reopen event. “Requiring follow-up” is an internal review
queue for open reports that are unassessed, unallocated or have a recent active
community observation. It is not a municipal deadline or SLA breach. The
overview's mean and median use the existing valid latest-resolution definition
for the last 90 days.

The analytics filter also accepts a start/end date range, status, priority,
team and allocation state, in addition to period, category and neighbourhood.
Those dimensions apply together. Current backlog remains independent of report
creation date; date bounds select new submissions and resolution events. Area
charts use the report's saved neighbourhood label. No ward boundaries or
official geographic classification are inferred.

## Register and label an asset

Open **Assets & QR** at `/administration/assets/`. Administrators register a
streetlight, bin or facility with a unique code, name, suggested report category,
address, Midrand neighbourhood and exact coordinates. Use the map picker or
coordinate fields. Public asset names and locations should identify public
places; account creator/updater details are not published.

The asset receives an immutable public UUID. Its public link is
`/assets/{public_id}/`; editing the asset code, name or position does not change
that link. The administrator page provides a downloadable QR SVG and a printable
label with the asset identity, address, QR and readable URL. Codes are generated
locally using [python-qrcode](https://pypi.org/project/qrcode/), with a white
background and quiet border. No asset data is sent to an external QR service.

Generate permanent labels from the site's resident-accessible address. A label
generated at `localhost` or `127.0.0.1` opens that address on the scanning phone;
it is suitable for local testing, not public distribution. Existing `ALLOWED_HOSTS`
and hosting configuration still apply. This iteration does not deploy the site
or place physical labels on real infrastructure.

## Scan-to-report flow

1. Scan the physical label with a phone's QR-capable camera. The asset page opens
   without signing in and shows its code, name, registered pin/address and up to
   five recent open reports for that asset. Scanning never creates a report.
2. Check the physical code and choose **Report a problem with this asset**. The
   existing OTP sign-in retains the asset context in the return URL.
3. The reporting wizard preselects identity, location and suggested category.
   Residents describe the problem and can change the issue category. The asset
   location fields and map pin are fixed; use **Start a general report** for a
   different place. QR drafts are separate from general-report drafts.
4. Review and submit. Server-side validation reads the asset registry rather
   than trusting posted coordinates. The shared creation transaction rechecks
   that the asset is active, then saves its identity and location on the report.
   Report priority still starts as Awaiting assessment.

`Report.asset` links to the current registry entry. `Report.asset_label` and the
existing address/coordinate fields retain the submission snapshot. An admin's
later asset move or rename does not rewrite old reports; resident corrections
also preserve the saved asset location and identity. The public report and the
worker job screen display the recorded asset label.

Retire an asset by clearing **Accept new reports**. The old QR link still opens
an explanatory page, but its report button disappears and new submissions for
that asset are rejected. Existing reports remain available. There is no public
asset-management, arbitrary QR redirect target or destructive asset-delete flow.

The registry belongs to this project; it does not claim that these are verified
City of Johannesburg inventory records. New explanatory and administrator copy
is English pending translation. A browser-based camera scanner and offline QR
submissions are outside this iteration; phones scan the normal URL directly.

## API

`POST /api/v1/reports/` accepts optional `asset_token` containing an active asset's
public UUID. The usual title and evidence/description validation still applies.
The registered location overrides submitted address, neighbourhood, coordinates
and location accuracy. If the category is omitted, the asset's suggested category
is used. Unregistered/inactive tokens return field validation errors; retirement
during creation returns `409 asset_unavailable`.

Saved public reports include `asset: {label, url}` or `null`. A deleted registry
entry leaves the recorded label and location, with a null asset URL. Neither
creator/updater accounts nor registry administration controls are exposed.
Authentication, CSRF, evidence limits and submission idempotency still apply.

## Schema and checks

Migration `0013` creates `RegisteredAsset`, adds the optional report relationship
and identity snapshot, and constrains valid asset coordinate ranges. The
[ERD](ERD.md) and [iteration history](ITERATIONS.md) include this iteration.

```powershell
..\.venv\Scripts\python.exe manage.py test administration.test_analytics core.test_assets
..\.venv\Scripts\python.exe tools\insights_smoke.py
..\.venv\Scripts\python.exe manage.py export_erd --check
```

Install `requirements-dev.txt` for the browser check. It uses the optional
[ZXing Python decoder](https://github.com/zxing-cpp/zxing-cpp/blob/master/wrappers/python/README.md)
to read the actual rendered QR independently, follows the decoded URL through
terminal OTP and submission, checks the saved report, renders a printable PDF,
and checks desktop/tablet/narrow layouts with external services blocked. The
runtime website needs `qrcode` from `requirements.txt`, not the test decoder.
