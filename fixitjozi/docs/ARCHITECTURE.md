# One site, separate role applications

FixIt Jozi is one Django project and one database. Each role has its own application, URL namespace, views and templates. Authentication and domain logic are shared. This lets a change to reporting, permissions or sign-in apply consistently across the site.

| Application | Main URLs | Owns |
| --- | --- | --- |
| `residents` | `/resident/`, `/resident/report/` | Resident dashboard, neighbourhood preference, reporting wizard, owner corrections, support and repair feedback. The wizard's JavaScript is under `residents/static/residents/js/`. |
| `administration` | `/administration/`, `/administration/users/` | Administrator queue, team-account forms and management services. |
| `workers` | `/worker/`, `/worker/reports/{reference}/` | Assigned-job dashboard, search, maps, job evidence and update controls. |
| `platformadmin` | `/platform/`, `/platform/health/`, `/platform/accounts/`, `/platform/audit/`, `/platform/security/`, `/platform/recovery/`, `/platform/compliance/`, `/platform/about/` | Separate technical workspace, local health checks, privacy-safe security counts, and truthful unavailable states for integrations/catalogues not configured. |
| `accounts` | `/accounts/login/`, `/accounts/team/login/`, `/accounts/password/` | OTP and team sign-in, shared password changes, JWT cookies, initial-password middleware and local team-account setup. |
| `core` | `/`, `/community/`, `/pulse/`, `/overview/`, `/api/v1/` | Public site, report detail/tracking, maps, JSON API, domain models, evidence validation, permissions and shared report services. |

`/admin/` remains Django's built-in administration. The COJ operational portal is `/administration/`; technical platform governance is `/platform/` and requires an explicit membership marker.

```mermaid
flowchart TD
  Site[One Django project / one domain] --> Residents[Resident app]
  Site --> Administration[Administrator app]
  Site --> Workers[Worker app]
  Site --> Platform[Platform administration app]
  Site --> Accounts[Shared accounts app]
  Site --> Public[Public pages and API]
  Residents --> Core[Shared core models, policies and services]
  Administration --> Core
  Workers --> Core
  Platform --> Core
  Accounts --> Core
  Public --> Core
  Core --> Database[(One database)]
```

## Code ownership

```text
  fixitjozi/
  fixitjozi/          project settings, URL composition, legacy URL adapter
  accounts/          forms, middleware, JWTs, OTP/team views and account templates
  residents/         resident forms, views, URLs, templates and wizard assets
  administration/    admin forms, views, account services, URLs and templates
  workers/           job filter form, dashboard, URLs and templates
  platformadmin/     technical workspace, local health checks and access review
  core/              shared domain, public views, API, services and components
```

Each role's `base.html` extends `core/base.html`. The role template supplies its navigation, mobile navigation and workspace label. Branding, the language picker, sign-out, icons and shared controls have one implementation. Shared report detail and account screens select the signed-in role's base template so opening them keeps the same navigation.

## Shared behavior and boundaries

- `core/models.py` retains report, evidence, profile and team model ownership. Existing migration history and table names are preserved. There is no separate copy of reports or users for each portal, and this refactor requires no database migration.
- `core/roles.py` contains the role and assignment policy. Portal URLs do not replace permission checks. Workers still update only their assigned jobs and must attach repair evidence to complete work.
- `core/services.py` contains report creation and status/repair transactions. `core/report_actions.py` supplies the shared HTML update handlers. Administrator and worker routes pass a fixed role requirement to those handlers, which also enforce the saved assignment.
- `core/forms.py` holds shared evidence and update validation used by HTML and the API. Role-specific account, neighbourhood and job-filter forms live in their owning apps.
- `administration/services.py` owns account creation, role/access updates and initial-password resets. Views validate forms and call those services. The services retain transactions, permission checks, auditing and token revocation.
- `accounts/tokens.py` is the JWT implementation. `core/tokens.py` is a small compatibility import for existing callers. The signing key, cookies and revocation records are unchanged.
- `core.roles.is_coj_administrator` and `is_system_administrator` separate report operations from identity/technical governance. Django superuser/staff flags retain legacy report-operational meaning and never imply System Administrator access. Account and team management are restricted to `/platform/`; `provision_system_admin` is the authenticated, audited grant/revoke/create path.
- `core/presentation.py` builds shared report detail context, and `core/navigation.py` validates return URLs.

Citizen reporting remains available to authenticated team members when they follow a public reporting action. That does not grant administrative rights or access to another worker's jobs; the shared reporting screen keeps the account's own navigation.

## URL compatibility

New code and templates use namespaced names such as `residents:report`, `platformadmin:accounts`, `administration:workers`, `workers:dashboard` and `accounts:team_login`.

`fixitjozi/legacy_urls.py` keeps older bookmarks and route names working, including `/home/`, `/report/`, `/dashboard/`, `/work/` and `/team/login/`. It dispatches to the current application handlers and contains no duplicate business logic. The old public `/home/` welcome remains accessible; the canonical resident dashboard requires sign-in. The old public dashboard remains a community overview for residents/guests and opens the appropriate workspace for team accounts.

Prefer canonical names in new features. Keep compatibility adapters in the project routing layer; shared domain modules should not import role views.

## Making changes

1. Put a screen or role-specific form in its owning app.
2. Put a rule used by more than one portal in `core` or the shared accounts app.
3. Keep database writes in the shared report services or administrator account services.
4. Extend the relevant app's base template instead of copying the site shell.
5. Use namespaced URL names, not hard-coded role paths.
6. Regenerate `docs/ERD.md` with `python manage.py export_erd` after model changes, validate with `--check`, and append every iteration to `docs/ITERATIONS.md`.
7. Add permission and workflow tests in the relevant app. Existing integration regression tests remain under `core`.

The message extractor scans templates and Python across all five local apps. Translation catalogues remain shared under `locale/`; moving a screen does not require retranslating its existing messages.

## Verification

Run from the `fixitjozi` application folder:

```powershell
..\.venv\Scripts\python.exe manage.py export_erd --check
..\.venv\Scripts\python.exe manage.py check
..\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
..\.venv\Scripts\python.exe manage.py test
..\.venv\Scripts\python.exe tools\browser_smoke.py
..\.venv\Scripts\python.exe tools\team_smoke.py
..\.venv\Scripts\python.exe tools\production_smoke.py
```

Portal tests cover canonical/legacy sign-in, resident access, worker/admin boundaries, assigned-only updates and canonical JWT sign-out. Browser checks cover resident reporting and administrator-to-worker assignment/repair workflows. These use isolated databases and media directories.

## Data relationships

[ERD.md](ERD.md) contains the model-generated diagrams and full data dictionary. [Reporting and roles SVG](erd/reporting.svg) and [authentication and operations SVG](erd/access.svg) open without a Mermaid renderer. The schema manifest contains no database rows or credentials.

## Neighbour observations and worker jobs

`core/verification.py` owns observation permissions, repair-version validation,
expiry and transactional writes. `residents/verification_views.py` and the JSON
API share it. `CommunityVerification` belongs to the shared domain, separate
from `Vote` and `ResolutionFeedback`. Aggregate annotations in `core/queries.py`
serve report cards, administrator review and worker job summaries.

The worker app owns the assigned-only job view and its map assets. It calls the
shared presentation helpers and report mutation handlers. Canonical worker
updates return to the job screen, including validation errors; legacy report
actions continue using shared report detail. Embedded map datasets contain only
the current worker's filtered page of assignments, and map popups use text nodes.

## Analytics and asset ownership

`administration/analytics.py` owns metric definitions and database aggregation.
`administration/insight_views.py` supplies authenticated administrator analytics,
asset forms and QR/label views. `core/asset_views.py` owns the public asset page.
`core/assets.py` supplies registry defaults, transactional snapshot binding and
local QR generation. The shared report form validates `asset_token`; resident
views and the JSON API still call the same report creation service.

`RegisteredAsset` is a shared domain table. Reports optionally reference it and
retain identity/location snapshots. Analytics add no duplicated report table.
The QR decoder is a development-only browser-test dependency; the website only
uses the local QR generator. New pages use role navigation and shared map,
validation, evidence and permission components.

## Offline draft ownership

Browser draft transactions live in `core/static/js/offline-store.js`; account
context and service-worker registration live in `offline-client.js`. The resident
`drafts.js` module coordinates media snapshots and a reviewed-submission outbox.
`residents/offline_views.py` serves a generic token-free shell and public static
manifest. The service worker does not cache authenticated pages, APIs or uploads.

The shared create service retains UUID submission keys. Owner edits add an
atomic `ReportEditReceipt`, and `core/api.py` provides authenticated receipt
lookups. The server stores acknowledgements, not browser draft contents. See
[OFFLINE_DRAFTS.md](OFFLINE_DRAFTS.md) for states, stores and limitations.
