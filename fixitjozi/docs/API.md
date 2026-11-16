# FixIt Jozi JSON API

Interactive endpoint links and schema examples are at `/developers/`. Base path: `/api/v1/`.

## Identity and writes

This is a same-origin API authenticated by JWT cookies after phone OTP sign-in, with Django sessions retained for staff administration. Fetch `GET /api/v1/session/` for `csrf_token` and the authentication type. Include cookies and `X-CSRFToken` for every write. Access lasts ten minutes and renews through a seven-day HttpOnly refresh cookie; sign-out revokes the server session and both tokens. No CORS wildcard, bearer-token issuance or CSRF bypass is provided. HTTPS is required for production cookies. See [REPORTING_UPDATE.md](REPORTING_UPDATE.md).

```javascript
const session = await fetch('/api/v1/session/').then(response => response.json());
const response = await fetch('/api/v1/reports/', {
  method: 'POST',
  credentials: 'same-origin',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRFToken': session.csrf_token,
    'Idempotency-Key': crypto.randomUUID()
  },
  body: JSON.stringify({
    issue_type: 'roads', title: 'Pothole beside the library',
    description: 'A deep pothole blocks the entrance.',
    neighbourhood: 'Halfway House', address: 'Church Street, Midrand'
  })
});
const result = await response.json();
// Check response.ok before using result.report; errors live at result.error.
```

Retain the same UUID when retrying a request after a network failure. A new submission returns 201 and `Location`; a repeated key belonging to the same resident returns the original report with 200. Reusing a key with changed content still returns the original record; use a fresh key for a genuinely new report. Another owner's key returns 409. Forms use the same service and a hidden UUID.

Multipart `FormData` supports repeated `photos` fields for up to three images, the legacy single `photo` field, and `voice_note`. `voice_transcript` accepts up to 5,000 characters. Let the browser set its multipart content type. Saved report detail includes `photo_urls`, the compatible primary `photo_url`, and `voice_transcript`. The server enforces the combined picture limit and validates formats/audio signatures; photos are re-encoded to remove metadata. The website offers recording rather than an audio-file picker. These checks do not replace operational upload moderation.

## Registered asset reports

`POST reports/` accepts optional `asset_token`, an active registered asset's public
UUID. The server reads its location from the registry, overriding submitted
address, neighbourhood, latitude, longitude and accuracy. When category is omitted,
the asset's suggested category is used. The usual title/evidence requirements
still apply. Unknown/inactive tokens are validation errors; retirement during
creation returns `409 asset_unavailable`. Public results include `asset` with
the recorded `label` and public `url`, or null for a general report. A removed
registry entry retains its label/location with a null URL.

Scanning a QR opens `/assets/{public_id}/`; that read never submits a report.
Registry management, QR downloads and analytics are administrator-only web
pages. See [ANALYTICS_AND_ASSETS.md](ANALYTICS_AND_ASSETS.md).

## Priority assessment

Report creation does not accept `priority`: any supplied value returns 403
`admin_priority_required`. New reports have `priority=unreviewed` (Awaiting
assessment). An administrator can PATCH the status endpoint with `status`, a
public `note`, and `priority=low|medium|high`; assignment fields are optional.
Omitting priority or sending an empty value preserves the current assessment.
Workers cannot assess priority, including on their own assigned jobs.

Public reports include `priority`, `priority_label` and `priority_assessed_at`.
Detail update history includes the assessed `priority` snapshot (or null when
that update did not assess priority). Administrator identities remain private.
Resident edits and worker progress cannot overwrite an administrator assessment.

## Endpoints

| Method | Path after `/api/v1/` | Access and result |
| --- | --- | --- |
| GET | `session/` | Session flags and CSRF token; never cached |
| GET | `categories/` | Categories, statuses, Midrand neighbourhoods and map centre |
| GET | `reports/` | Public results and pagination; optional `mine=true` requires sign-in |
| POST | `reports/` | Signed-in report creation; JSON or multipart |
| GET | `reports/{reference}/` | Public detail and recorded history |
| POST | `reports/{reference}/support/` | Signed-in `{"supported":true}` or `false`; repeated writes preserve the requested state |
| POST | `reports/{reference}/verify/` | Other residents only; JSON `{"confirmed":true,"resolution_version":0}` records/refreshes a still-here observation; `false` withdraws it |
| PATCH | `reports/{reference}/status/` | Admin: JSON `status`, `note`, optional `priority`, `assigned_team`, `assigned_to`. Assigned worker: `status=in_progress`, `note`; completion uses the repair-photo action. |
| GET | `stats/` | Total, resolved and open saved reports |
| GET | `locations/search/?q=...` | Signed-in location suggestions; 3–180 characters; optional listed `neighbourhood` bias; website debounces from four characters |
| GET | `locations/reverse/?latitude=...&longitude=...` | Signed-in nearby address lookup inside the Midrand search viewport; returns `result` or null, without moving the selected pin |
| GET | `pulse/` | Filtered Midrand map dataset, actual totals, confirmation counts and up to 500 pins |
| GET | `reports/nearby/` | Same-category open-report suggestions; coordinates within 150 metres, or an explicitly labelled neighbourhood match |

Report search accepts `q`, `category`, `status`, `neighbourhood`, `sort=newest|oldest|votes`, `page` and `page_size` (1–50, default 12). Invalid filters return 400. Responses include `results` and `pagination` with page, page_size, total, pages and has_next. References are case-insensitive for legacy compatibility.

Public responses exclude account IDs, phone numbers and staff identities. Report text, locations, images, recordings and public notes are deliberately public; the submission flow explains this. Team labels describe the project's internal workflow, not a municipal dispatch integration. Resident corrections use the owner-only web edit page while status is logged; resolution confirmation/reopening uses the protected web workflow.

`reports/nearby/` accepts `category` and either both `latitude`/`longitude` or a valid `neighbourhood`; `exclude` can omit the edited report's reference. It returns up to five suggestions with `match_type`, `radius_metres`, `distance_metres` and `support_url`. Neighbourhood-only matches have null distances. Read requests never merge, create or support reports. Use the existing idempotent support endpoint only after an explicit resident choice.

`pulse/` accepts the existing report filters and returns `reports`, `total`, `located_total`, `open`, `confirmed`, `truncated`, `center`, `bounds` and `updated_at`. Missing-coordinate reports count toward the list total but do not get fabricated pins. The dataset is a current view of saved project reports, not an external municipal live feed.

Report detail now includes `resolution` (version, marked_resolved_at, resident_confirmed and confirmed_at). Public updates include `kind`, `photo_url` and `resolution_version`. Staff upload repair photos and notes through the CSRF-protected multipart web action `/reports/{reference}/repair/`. This marks resolved, records evidence and begins a new resolution version. The owner confirms/reopens through the existing protected web action. Older feedback never confirms a newer repair attempt. A status-only resolution is explicitly distinguished from recorded photo evidence.

Errors use `{"error":{"code":"...","message":"...","fields":{...}}}`. Fields are supplied for form validation failures. Codes: 400 invalid input, 401 sign-in, 403 permissions/CSRF, 404 missing page/report, 405 unsupported method, 409 submission conflict, 415 unsupported status-update content type. Location search may return 429 (`Retry-After: 2`) or 503. `/health/` checks database connectivity without exposing configuration.

## Community verification

Neighbour observations are separate from support votes and reporter feedback.
Report detail includes `community_verification` with the current count,
`last_seen_at`, `window_days`, `confirmed_by_me`, `can_verify`, `needs_review` and
`resolution_version`. No observer identities are exposed. Only active accounts'
observations for the current repair version within 30 days count. Staff and the
original reporter cannot submit neighbour observations. Repeated submissions
refresh one row rather than adding votes. A stale repair version returns 409
`stale_repair`. The endpoint requires same-origin authentication and CSRF.
Observations never change report status or overwrite reporter confirmation.
See [COMMUNITY_AND_REPAIRS.md](COMMUNITY_AND_REPAIRS.md) for the admin review flow.

## External services and limits

Photon address search is optional and uses OpenStreetMap data with visible attribution. Requests occur only after pressing **Find address on map**. Results are biased and bounded to a broad Midrand viewport; it is not a verified administrative boundary. Results are cached for an hour; a database-backed reservation spaces requests across workers by at least 1.1 seconds. Cache storage defaults to per-process memory; request spacing is shared through the database.

The public Photon service has no availability guarantee and is intended here for a small demonstration. A public deployment must select an appropriate hosted or self-hosted provider, configure its URL/contact, capacity and terms, or disable search. Typed addresses, GPS and coordinates remain usable when search or map tiles fail. The browser loads Leaflet and tiles from external services only when available. Address search sends the entered address to the configured provider; it does not send phone numbers.

OTP requests have persistent per-phone and direct-client-IP limits; requests behind one proxy currently share that proxy's limit. Do not trust unverified forwarding headers. Before public exposure, configure trusted edge IP handling, traffic/upload limits, shared caching, monitoring and abuse controls appropriate to the chosen host. General API traffic does not yet have application-level quotas. No automatic municipal delivery, SMS status subscriptions or promised resolution times are implemented.

## Recording transcription

`POST /api/v1/transcription/` accepts multipart `audio` and an optional `language` hint. Authentication and CSRF are required. Maximum 10 MB / two minutes; one active transcription per app instance database. The local model returns `transcript`, detected `language`, `duration` and `engine`. This endpoint does not create a report or permanently save the recording. Responses distinguish 400 invalid audio, 401 sign-in required, 422 no speech, 429 busy and 503 unavailable model. The final report form separately saves the audio and reviewed transcript.

## Team roles

`GET /api/v1/session/` includes `role` (`resident`, `admin` or `worker`). A worker has `is_staff=false`; access is based on the explicit role and saved report assignment. Administrators can PATCH report status/assignment. Workers can PATCH only `status=in_progress` and `note` on their own assigned reports. Assignment fields are rejected for workers. Completion requires the CSRF-protected repair-photo action rather than a status-only PATCH. A completed worker job cannot be changed again until reopened by the resident or an administrator.

Initial passwords must be changed before using API endpoints; requests receive `password_change_required` until that is complete. Team account creation, edits and password resets use protected web actions under `/administration/users/`. See [USER_ROLES.md](USER_ROLES.md).

The role-portal split does not change `/api/v1/` endpoints, report references or stored data. New browser routes are namespaced by role; shared domain services continue to enforce the same API permissions.

## Offline submission receipts

`GET /api/v1/session/` includes the signed-in account's own `account_key` (or
null), used to prevent an offline queue being sent under another account.
`GET /api/v1/submissions/{uuid}/?operation=create|edit` requires sign-in and
returns `received`, `reference` and the public report `url` for an owned receipt.
Unknown or another owner's keys return 404, unauthenticated requests return 401,
and invalid operations return 400. These responses are never cached.

New report retries retain the same UUID via `Idempotency-Key`/`submission_token`.
Owner edits at `/resident/reports/{reference}/edit/` accept the existing multipart
form with `Accept: application/json` and a stable `submission_token`. A committed
edit creates a receipt atomically. Replaying it returns its result without
reapplying the edit; invalid fields return structured errors and do not create
a receipt. Cookie-authenticated edits keep CSRF protection.

The browser keeps blobs and queue state in IndexedDB, obtains fresh sign-in/CSRF
data and checks receipt ownership before sending. Server receipt records contain
no offline draft payload or tokens. [Offline guide](OFFLINE_DRAFTS.md).

## Pin addresses and category guidance

Pin clicks and GPS selections immediately fill the address input with the selected
coordinates. A debounced reverse lookup can replace that fallback with a nearby
street label within 200 metres. The actual pin coordinates remain unchanged;
the street label is a nearby reference, not proof of a specific house location.
An unavailable provider or missing street retains the coordinate fallback. Stale
responses cannot overwrite a new pin or manually typed address, and leaving the
location step cancels pending lookups so the review stays stable.

Search ranks matching house numbers and query words, uses the chosen
neighbourhood as context, and supports local road abbreviations and neighbourhood
suffixes. The local fallback now reads MultiLineString roads as well as points;
its street/area results remain explicitly approximate. Forward and reverse calls
share the persistent provider gate. Repeated reverse results are cached by
rounded coordinates. Provider details follow the [Photon API documentation](https://github.com/komoot/photon/blob/master/docs/api-v1.md).

Each category supplies a heading, icon, impact prompt and title/description/specific
issue examples from `core/report_guidance.py`. Changing categories updates these
prompts while preserving the resident's text. Guidance is embedded in the public
offline shell and does not require an API call.
