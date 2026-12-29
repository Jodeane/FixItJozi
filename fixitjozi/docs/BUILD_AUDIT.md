# FixIt Jozi build audit â€” Slice 0

**Audit date:** 14 November 2026  
**Scope:** repository and browser-visible feature inventory in the supplied build request. This is an audit only; no feature code, routes, models, migrations, tests, or existing documentation were changed for this slice.  
**Baseline:** the current working tree, including pre-existing modifications and untracked files. This checkout is not clean. Existing working-tree changes were left untouched.

## Baseline validation

Commands ran from `fixitjozi/` using `.venv/Scripts/python.exe`:

| Check | Result |
| --- | --- |
| `manage.py test` | PASS â€” 238 tests, 107.162 seconds; Django system check reported no issues. Test output included expected mocked OTP delivery failure and CSRF rejection messages. |
| `tools/team_smoke.py` | PASS â€” team account creation, first-password guard, assigned-only work, repair evidence, resident observation/withdrawal, responsive job/map views, and deactivation. |
| `tools/offline_smoke.py` | PASS â€” offline reload and media/location persistence, lost-response receipt recovery, offline edit recovery, account checks, storage errors, and sign-out clearing. |
| `tools/insights_smoke.py` | PASS â€” analytics filters and calculations, local asset/QR/PDF flow, scan-to-report, retired labels, and narrow layouts. |
| `manage.py export_erd --check` | PASS â€” â€œERD matches the models.â€ |

These are checks of the already-modified checkout, not a clean-branch comparison. The task asks that Slice 0 have no implementation changes; therefore `docs/ITERATIONS.md` is not updated for this audit-only slice. The projectâ€™s iteration log should be updated for implementation slices.

## Protected items confirmed

For this audit and any later slice, treat the existing URL routes, model fields and migrations through `0014`, API v1 request/response contracts, shared role policies, first-password guard, JWT cookie and revocation behavior, CSRF behavior, offline draft/submission-recovery flow, design tokens, and shared layout shell as protected. Existing tests will not be edited. Any discovered defect that requires changing one of these is a stop-and-ask item under the supplied prime directive. Later additive work must use new routes/files and safe-default fields/migrations where possible; never rewrite migrations `0001`â€“`0014`.

## Inventory and gap table

**Status meanings:** DONE = the requested core behavior is evidenced in this checkout; leave it alone. PARTIAL = a useful implementation exists, but the requested behavior is incomplete; extend additively. MISSING = no corresponding implementation/evidence was found. A status does not claim formal WCAG conformance or real-world deployment readiness.

### Public, unauthenticated pages

| Item / status | Evidence and URL | Roles / data | Gap and proposed work |
| --- | --- | --- | --- |
| Home â€” DONE | `core/views.py:landing`, `core/templates/core/landing.html`; `/` (`landing`) | Public; local report/community summaries and static product content | Leave unchanged. |
| Community view â€” DONE | `core/views.py:community`, `core/queries.py`, `core/templates/core/community.html`; `/community/` (`community`) | Public; report location/status/category/neighbourhood and support totals | Search and filters are present. Leave unchanged. |
| Jozi Pulse map, counts, local fallback â€” DONE | `core/views.py:pulse`, `core/pulse.py`, `core/static/js/pulse.js`, `core/static/js/maps.js`; `/pulse/` (`pulse`) | Public; saved report coordinates/status/category and local road/place data | Local map/list fallback and unlocated-report handling exist. External map/address providers are best-effort, not core data. Leave unchanged. |
| Report browse/search/filter/sort â€” DONE | `/community/` and `/pulse/`; `core/queries.py`, corresponding templates | Public; saved public reports | Search/category/status/neighbourhood and sort are present. Leave unchanged. |
| Report detail â€” DONE | `core/views.py:report_detail`, `core/templates/core/report_detail.html`; `/reports/{reference}/` (`report_detail`) | Public; report, public updates, evidence, support/observation and repair feedback | Public detail/history exists. Resident-specific new timeline and next-step explanation belong in a separate authenticated enhancement. Do not alter current public contract. |
| Track by reference â€” DONE | `core/views.py:track`, `track_lookup_api`; `/track/`, `/track/lookup/` | Public lookup; reference and public status/update history | Leave lookup behavior and API shape unchanged. |
| Asset information â€” DONE | `core/asset_views.py`, `core/templates/core/asset_detail.html`; `/assets/{public_id}/` (`asset_detail`) | Public; registered asset identity/location and recent reports | Staff identities are not public. Leave unchanged. |
| Sign-in entry points â€” DONE | `accounts/views/resident.py`, `accounts/views/team.py`, `core/templates/core/base.html`; `/accounts/login/`, `/accounts/team/login/` | Residents use OTP; team users use password/JWT | Existing entry points and return flow are tested. Leave unchanged. |
| 404/403/500 â€” DONE | `fixitjozi/urls.py` handlers; `core/errors.py`, `core/templates/core/error.html` | Public/error context; no private report/account data | Custom handlers/template exist. Leave unchanged. |
| Language, theme, accessibility controls â€” PARTIAL | `core/templates/core/base.html`, `_theme_picker.html`, `core/static/js/controls.js`, `theme.js`, `core/languages.py`; `/i18n/setlang/` | All users; session/cookie/browser preferences | Language and theme controls exist, plus skip link and accessible control patterns. A user-facing accessibility settings/control page and whole-site WCAG 2.2 AA audit are not evidenced. Add only new shared controls/pages after checking the shell constraint; otherwise report issues without changing it. |
| Help / how it works â€” DONE | `core/views.py:help_view,how_it_works`; `core/templates/core/help.html,how_it_works.html`; `/help/`, `/how-it-works/` | Public; project-process and privacy copy | Leave current pages unchanged. |

### Resident pages and flows

| Item / status | Evidence and URL | Roles / data | Gap and proposed work |
| --- | --- | --- | --- |
| OTP sign-in and verification â€” DONE | `accounts/views/resident.py`, `core/verification.py`, `accounts/templates/accounts/login.html`; `/accounts/login/` | Resident; phone challenge, hashed request metadata, profile | Preserve OTP and rate-limit behavior. Existing account tests cover routes and shared token sign-out. |
| Resident home, own reports, local drafts, summary â€” DONE | `residents/views.py:home,dashboard`, `residents/templates/residents/home.html,_offline_drafts.html`; `/resident/` (`residents:home`) | Authenticated resident; owned reports, neighbourhood, browser-local draft metadata, own updates | Existing privacy scoping and offline draft panel are present. Leave flow intact. |
| New-report wizard â€” DONE | `residents/views.py:report`, `residents/templates/residents/report.html`, `core/forms.py`, reporting JS; `/resident/report/` | Resident; eight categories, location, up to three photos, optional recording/transcript, review and explicit send | Evidence, review and validation paths exist; offline and QR paths are covered by browser smoke. Leave current wizard and recovery logic unchanged. |
| My reports list â€” DONE | `/resident/`, `residents/templates/residents/home.html` | Resident; own saved reports | Home includes own reports and counts. Leave unchanged. |
| Resident report detail, status timeline, â€œwhat happens nextâ€ â€” DONE | Shared detail at `/reports/{reference}/`; `core/presentation.py:detail_context`, `core/templates/core/_report_details.html`; timeline and lifecycle tests in `core/test_experience.py` | Public status/history; authenticated owner-only edit and resolution feedback | Current lifecycle timeline explains the project teamâ€™s next step and resident review. Leave it alone. |
| Edit while Logged â€” DONE | `residents/views.py:edit_report`, `residents/tests.py`, API owner edit path | Owner only; report content while status is `logged`; edit receipt | Logged-only lock and idempotent receipt behavior are covered. Protected; leave untouched. |
| Confirm repair or reopen with reason â€” PARTIAL | `residents/views.py:report_feedback`; `/resident/reports/{reference}/feedback/` | Owner resident; current resolution version and yes/no feedback | Confirm/reopen exists and is version-checked; an explicit resident reason is not evidenced. If added, use a new optional field/model or separate feedback record and migration, without changing existing fields or request contracts. |
| Support and â€œstill presentâ€ â€” DONE | `residents/views.py:vote_report`, `verification_views.py`; `/resident/reports/{reference}/support/`, `/verify/` | Authenticated resident; vote and versioned observation | Add/remove support and observation/withdrawal are covered by tests and smoke. Leave unchanged. |
| Offline draft/recovery screens â€” DONE | `residents/offline_views.py`, `residents/templates/residents/offline_base.html,_offline_drafts.html`, IndexedDB scripts; `/offline/report/` | Resident browser; local drafts and server receipts | Extensive recovery smoke passes. Protected; do not alter. |
| Notification preferences and in-app notifications â€” PARTIAL | `residents/views.py:home` shows up to five recent updates; `core/models.py:ReportUpdate`; no notification preference/inbox route found | Resident; owned report updates/preferences | Add a dedicated inbox and optional preferences using owner-scoped report updates; avoid SMS/push or new external services. No notification model currently exists. |
| Profile/privacy, stored-data view, POPIA export/deletion â€” MISSING | No profile/privacy route or request model found; `UserProfile` stores phone, optional email and neighbourhood | Authenticated resident; own profile/reports/evidence and request log | Propose a privacy page and explicit export/deletion request workflow with auditability and retention rules. Do not perform silent account/report deletion or expose phone data publicly. The applicable operational/legal retention policy needs a project decision before destructive fulfillment is implemented. |
| Sign-out with local-draft warning â€” PARTIAL | POST `/accounts/logout/`; `core/static/js/offline-client.js`, `_offline_drafts.html` document that sign-out clears drafts | Resident; local browser draft state and shared JWT session | Local drafts are cleared on sign-out but an explicit pre-clear warning/choice is not evidenced. Add warning only around sign-out UI; preserve server logout/token revocation semantics. |

### COJ Administrator pages and flows

| Item / status | Evidence and URL | Roles / data | Gap and proposed work |
| --- | --- | --- | --- |
| Command-centre dashboard and community/sub-area hierarchy â€” PARTIAL | `administration/views.py:dashboard`, `administration/templates/administration/dashboard.html`; `/administration/` | Administrator; saved reports/status/community counts | Queue exists, but no communityâ†’extension hierarchy, full command-centre totals, or â€œneeds attention todayâ€ panel is evidenced. Add read-only aggregates only from stored project data. No sub-area field/source was found. |
| Queue saved filters, bulk assignment, keyboard shortcuts â€” PARTIAL | `/administration/`; current status/community-review filters and pagination | Administrator; report status, assignment, category and neighbourhood | Basic status queue exists; saved filters, bulk operations, shortcuts, richer search/filter and queue export are absent. Add new endpoints/forms and server-side admin checks; do not change existing route behavior. |
| Priority assessment â€” DONE | Existing report queue and shared `core/report_actions.py`, policy/services; priority tests and `/administration/reports/{reference}/status/` | Administrator only; report priority and assessment history | Implemented and repeatedly tested; workers/residents cannot assess. Protected; leave unchanged. |
| Report detail workspace: map/history/duplicates/recurrence hints â€” PARTIAL | Public detail at `/reports/{reference}/`; staff update/repair routes; `administration/analytics.py` recurrence aggregates | Administrator; report history/location, saved reports and asset references | Shared detail/history and aggregate recurrence hints exist, but no complete admin workspace with map and contextual duplicate candidates is evidenced. Add an admin-specific workspace view, read-only candidate hints, and safe links. |
| Team/department management and worker capacity â€” PARTIAL | `administration/views.py:users,edit_user`, `administration/services.py`, `/administration/users/`; `TeamMember.team` | Administrator; team accounts, team label, assignments | Account lifecycle is implemented; departments are fixed team choices and capacity/profile management is absent. Extend additively only if the routing design is approved; no staff identity should become public. |
| Overdue logic labelled internal targets â€” MISSING | Analytics has backlog age bands; `docs/ANALYTICS_AND_ASSETS.md` explicitly avoids deadline promises | Administrator; report creation/status/assignment timestamps | No due date/internal target or overdue rule exists. Propose an explicit configurable internal target and label. Do not describe targets as resident SLAs or infer due dates from current data. Requires policy values before build. |
| Analytics â€” DONE | `administration/insight_views.py`, `administration/analytics.py`, `administration/templates/administration/analytics.html`; `/administration/analytics/` | Administrator; saved reports and scoped aggregates | Current analytics and responsive smoke are present. Any requested extension must be additive and retain definitions/filters. |
| Asset registry and QR labels â€” DONE | `administration/insight_views.py`, asset templates, `core/assets.py`; `/administration/assets/` | Administrator; registered assets, QR SVG and printable label | Local QR/PDF and scan flow are smoke-tested. Leave unchanged. |
| User and team accounts â€” DONE | `administration/views.py`, `administration/services.py`; `/administration/users/` | Administrator, with existing superuser protections; team users and audit | Create/edit/deactivate/reset and audit behavior exist. Preserve first-password, self-lockout, superuser, session revocation and CSRF rules. |
| CSV/print filtered-queue exports â€” MISSING | No administration export route/template found | Administrator; validated current queue filters and report fields | Add a read-only CSV and print view with validated query scope and no resident phone/staff identity leakage. |
| Administrator notifications â€” MISSING | No admin notification centre/model found | Administrator; queue attention events | Add a role-scoped inbox derived from project events, without external delivery or changing report transitions. |

### Worker pages and flows

| Item / status | Evidence and URL | Roles / data | Gap and proposed work |
| --- | --- | --- | --- |
| Today/upcoming jobs, search and status filter â€” PARTIAL | `workers/views.py:dashboard`, `workers/forms.py`, `workers/templates/workers/dashboard.html`; `/worker/` | Worker; only reports assigned to the signed-in worker | Search/status filter and counts exist. No due-date/upcoming scheduling model or â€œtodayâ€ time window exists. Add date grouping only after an internal target/date source is approved. |
| Job workspace â€” DONE | `workers/views.py:job`, `workers/templates/workers/job_detail.html,_map.html`; `/worker/reports/{reference}/` | Assigned worker only; location, report evidence/history, asset snapshot | Assignment-only boundary and mobile smoke are present. Do not change existing workspace or role policy. |
| Start work, progress notes, blocked/admin-help request â€” PARTIAL | `core/report_actions.py`, worker status route; `/worker/reports/{reference}/status/` | Assigned worker; status and public progress note | Start/progress exists. No separate blocked/help request or routing record exists. Add an assigned-job help request routed to admin without changing assignment. |
| Proof of completion (photo + explanation, upload feedback) â€” DONE | Worker job template and repair endpoint; `workers/test_workspace.py`, team smoke | Assigned worker; after-photo and explanation | Required evidence and validation exist. Existing upload behavior is covered; leave unchanged. |
| Completed jobs history â€” DONE | Worker dashboard status filter; `workers/views.py` | Assigned worker; resolved assigned reports | Resolved filter/history is available. Leave unchanged. |
| Department/expertise profile â€” MISSING | `TeamMember.team` is a single team field; no worker profile page or expertise collection | Worker and administrator; team/account metadata | Add a profile view and additive skill/routing fields or relation after defining vocabulary. Keep role changes administrator-controlled. |
| Offline-tolerant notes â€” MISSING | Existing offline code is explicitly reporting-draft scoped; no worker note queue found | Assigned worker; progress note and job identity | Do not reuse or change resident draft/recovery stores. First design a separate idempotent, assignment-rechecked note queue; if that cannot be done without touching protected recovery behavior, stop and ask. |

### Shared system pages and patterns

| Item / status | Evidence and URL | Roles / data | Gap and proposed work |
| --- | --- | --- | --- |
| First-password change â€” DONE | `accounts/views/team.py:team_password`, `accounts/templates/accounts/password.html`; `/accounts/password/` | Team users with `must_change_password`; password/session state | Existing guard applies to pages and API. Preserve it. |
| Session-expiry notice â€” MISSING | JWT expiry/revocation in `accounts/tokens.py`; no dedicated notice route/template found | All authenticated roles; session expiry only | Add an informational return/expiry page or message that does not expose tokens and preserves sign-in `next` safely. |
| Offline banner â€” PARTIAL | `core/static/js/offline-client.js`, `core/templates/core/_control_messages.html`; resident home/report shell | Resident browser connectivity and local draft readiness | Offline states exist in the reporting experience, but a consistent shared banner across relevant pages is not evidenced. Add only where compatible with protected shell and offline recovery. |
| Notification centre â€” MISSING | No notification route/model found | Residents/admins initially, with strict role scoping | Role-specific inboxes proposed in S2/S4; no cross-role content leakage. |
| Consistent empty/error states â€” PARTIAL | `core/templates/core/_toasts.html`, `core/templates/core/error.html`, per-page empty states | All roles; page query/validation state | Shared primitives and several page-specific states exist; loading/offline/permission-denied coverage is not consistent or formally audited. Add states to new pages and report legacy gaps in S6. |
| Global navigation per role â€” DONE | `core/templates/core/base.html`, `core/context_processors.py`, `core/navigation.py`; every portal page | Public/resident/admin/worker | Role-conditioned desktop/mobile navigation exists. Platform nav will need an additive separate branch; do not redesign the shell without approval. |
| Breadcrumb pattern â€” MISSING | No breadcrumb component/template found | Role-specific pages; current route hierarchy | Add a new reusable semantic breadcrumb include for new nested workspaces only; no shell reordering. |
| Footer privacy/accessibility statements â€” PARTIAL | `core/templates/core/base.html` footer links to `/help/` (â€œHelp & privacyâ€) and how-it-works | Public/all roles; static project/privacy scope | Direct privacy and accessibility statements are not clearly labelled in the footer. Add explicit links/copy only as a new additive footer fragment if the protected shell can remain untouched; otherwise flag for approval. |

### Platform Administrator â€” new role and pages

All entries are **MISSING**. Existing `/admin/` is Django technical administration and existing superusers/staff are treated as operational administrators by `core/roles.py`; it is not the requested separated platform console.

| Item / status | Proposed URL and evidence checked | Roles / data | Gap and proposed work |
| --- | --- | --- | --- |
| System health console | New `/platform/health/`; no route/model/metric collector found | Platform Admin only; process health, privacy-safe request metrics, storage/DB status | Add lightweight local aggregation and a dashboard. Define unavailable measures honestly; no resident identifiers, request bodies, URLs containing references, or uploaded contents in metrics. |
| Four-role account/role governance | New `/platform/accounts/`; current `TeamMember`, `UserProfile`, Django `User`, admin account services | Platform Admin only; team/resident account state and session revocation | New cross-role account view and guarded actions; prevent self-lockout, last-platform-admin removal, privilege escalation and superuser management. Reuse password validation, forced reset and session revocation where compatible. |
| Audit log viewer and export | New `/platform/audit/`; current `TeamAudit` is account-event-focused | Platform Admin read-only; actor/action/subject/date; safe export | Current audit trail is not a complete platform event log and stores summaries. Add filter/read-only viewer; avoid secrets and unnecessary resident data. |
| Security events | New `/platform/security/`; `TeamLoginAttempt` stores hashes; OTP request data has hashed IP | Platform Admin read-only; failed team sign-ins, rate limits, denied access | Add privacy-limited event capture/retention; do not expose raw phone, username/IP values or OTP contents. Existing rate limiting remains unchanged. |
| Backup/recovery panel | New `/platform/recovery/`; no backup status or restore-drill record found | Platform Admin; configured backup metadata and operator-entered drill record | App cannot truthfully report host backups without a configured source. Add a clearly labelled status/recording interface only after identifying a real local backup integration or explicit manual evidence. Never claim a backup succeeded without evidence. |
| Requirements compliance dashboard | New `/platform/compliance/`; no NFR-ID register found (`rg` across docs/apps) | Platform Admin; approved NFR IDs, targets and measured values | Need project NFR catalogue/targets before meaningful comparison. Can render unavailable/unmeasured state; do not invent NFR IDs or targets. |
| Configuration/release information | New read-only `/platform/about/`; no platform page found | Platform Admin; safe version/build/configuration metadata | Add read-only release information only; never render secrets or environment values. Configuration editing is out of scope absent explicit approval. |
| Data governance/retention/POPIA request log | New `/platform/governance/`; no retention registry/request log found | Platform Admin; policy metadata and resident request records | Add read-only policy view/request status records after retention and fulfillment rules are agreed. Do not expose report contents unnecessarily or execute deletion from a dashboard without a defined procedure. |

## Proposed additive Platform Administrator role design

1. **Storage:** add `TeamMember.is_platform_admin = BooleanField(default=False)` in a new migration after `0014`. Keep the existing `role` field, choices, and 12-character width unchanged; platform membership is a separate additive marker. A platform account is a non-staff Django `User` with a `TeamMember` row and the marker set. `role` remains `worker` as its compatibility/default team role and must not be used to grant operational report capabilities. This is less disruptive than lengthening/changing the protected `role` field. Add a database/application invariant so platform membership and ordinary admin/worker access cannot overlap accidentally.
2. **Role resolution:** update the shared policy additively to resolve an explicitly marked, non-staff, non-superuser member to `platform_admin` before the ordinary worker fallback. Preserve the current `is_superuser`/`is_staff` â†’ operational `admin` behavior exactly. Existing staff and superusers therefore retain established administrator report access; they do not silently become platform-only users. The platform marker must never set `is_staff`, `is_superuser`, report permissions, or Django admin access.
3. **Boundary enforcement:** add one shared platform policy/decorator for all new read/write views. Platform pages require the platform marker. Explicitly deny platform members from operational administrator/worker endpoints and deny operational administrators from platform endpoints, including direct POST/API paths. Resident access remains unchanged. A Django superuser remains an existing operational administrator; access to the new platform console would require an explicit separate marker rather than an implicit superuser shortcut, subject to the owner decision below.
4. **Governance safeguards:** only platform admins can manage ordinary resident/worker/COJ-admin accounts. No account can remove/deactivate/demote itself; no action can remove/deactivate the last active platform admin; protect Django superusers from platform edits; role changes revoke JWT sessions and apply first-password reset when credentials/role policy requires it. Every mutation is audited. Keep CSRF and password validation.
5. **Migration/reversal:** add a nullable-safe/default-false boolean and any new platform-only audit/metrics tables as new migrations after `0014`; do not edit old migrations. Existing accounts remain ordinary roles after migration. Reversing the migration removes only the new platform capability/data.

**Decision to confirm before Slice 1 implementation:** should existing Django superusers receive platform-console access by explicit opt-in (recommended to preserve the separation), or should a superuser also have an explicit marker by default? The proposed design keeps superuser report administration intact and requires explicit platform membership.

## Enhancement ideas (approval required before implementation)

No enhancement is built in Slice 0. Each is optional and can be declined independently.

| Role | Idea | Effort/reason |
| --- | --- | --- |
| Resident | A short â€œwhat happens nextâ€ card tied to the current report state | Reassures without promising a municipal response; static copy, no new service. |
| Resident | A pre-send completeness nudge for location/evidence, always skippable | Helps catch omissions while preserving user control and existing send flow. |
| Administrator | â€œNeeds attentionâ€ list for unassessed, unallocated, old, or community-flagged reports | Brings existing saved data into one scannable queue; no new target unless defined. |
| Administrator | Keyboard-accessible bulk selection summary with an undo/clear step | Reduces repetitive queue work; only after baseline route/forms are understood. |
| Worker | Large â€œNext assigned jobâ€ action with route/location summary | Reduces search and typing outdoors; uses assigned jobs only. |
| Worker | One-tap â€œNeed admin helpâ€ status with optional short note | Gives a clear recovery path without self-reassignment. |
| Platform Administrator | Health summary using explicit healthy/degraded/unknown labels | Makes missing measurements visible rather than implying certainty. |
| Platform Administrator | Recent security-event digest with privacy-safe counts | Supports review without exposing raw identities or credential material. |

## Slice 1â€“6 page specifications

The following specs apply only to pages proposed for new work. Existing DONE pages above have no new page spec because the prime directive says to leave them alone. All new pages use existing CSS variables/tokens and shared navigation/layout conventions where compatible; no new dependency or external core service is proposed. At 320px and 375px, use a single-column flow, wrap tables into labelled rows or provide contained horizontal scrolling, maintain visible focus, labels, keyboard operation, and generous touch targets. Each page must expose loading, empty, error, success, offline-if-relevant, and permission-denied states. All exports/metrics must be privacy reviewed. For each spec, add page, server-permission, validation, state and keyboard/responsive browser coverage in its implementation slice; capture the screenshot at the stated URL with the specified role and representative non-personal fixture data. No test is added during this audit.

| New/extended page and slice | URL, roles, permission and forbidden actions | Goal, primary action, content and data | HCI/accessibility, mobile, acceptance/tests, screenshot |
| --- | --- | --- | --- |
| Platform health console â€” S1 | `/platform/health/`; platform role only; no report triage, account mutation, or secret/config display | Read health and recent incidents. Local process/request aggregates, DB/storage checks, configured background-job status; no resident personal data. | Status first, unknown distinguished from failure, drill-down second; semantic status text/table and keyboard filters. Single-column at 320/375. Accept only privacy-safe aggregation and clear unknown/error states; test each role denied and metric privacy. Screenshot platform admin with health summary and one synthetic incident. |
| Platform account governance â€” S1 | `/platform/accounts/` and `/platform/accounts/{id}/`; platform role only; protect self, last platform admin, and superusers; cannot change reports | Find account; inspect role/state; create/edit/deactivate, change role, force reset, revoke session. `User`, `TeamMember`, `UserProfile`, `JWTSession`, audit records. | Search then progressive action disclosure; confirm destructive actions; labels/errors adjacent to fields. Mobile list cards and explicit confirmation. Test all four account classes, role boundaries, CSRF, self/last-admin/superuser safeguards, password guard and revocation. Screenshot list and confirmation state. |
| Platform audit viewer/export â€” S1 | `/platform/audit/`; platform read-only; no edits or secret-bearing export | Filter events by actor/action/date/role, paginate and export safe fields. `TeamAudit` plus any approved new event model. | Chunked filters and clear date scope; accessible table/caption, keyboard pagination and export feedback. Test filters, empty/error, forbidden roles, export contents. Screenshot populated filtered log. |
| Platform security events â€” S1 | `/platform/security/`; platform read-only; never reveal raw OTP/phone/IP/token | Review counts and events for failed logins, rate limits, forbidden access. New privacy-limited event records plus existing hashed attempts. | Explain event meaning and retention; signal uses text/icon, not color alone. Responsive event cards/table. Test captures, expiry, redaction and denied roles. Screenshot aggregate with redacted sample. |
| Backup/recovery panel â€” S1 | `/platform/recovery/`; platform role; no restore execution from app without separately approved operational mechanism | Inspect evidence-backed last-backup state and record a restore drill. New metadata/manual evidence model only after source is selected. | Unknown/never-verified state visible; confirmation and closure for recording a drill; accessible timestamps. Test missing source, stale/failure/success states and role denial. Screenshot explicitly labelled sample status. |
| Requirements compliance â€” S1 | `/platform/compliance/`; platform read-only | Compare approved NFR IDs and targets with measured values; show unavailable when catalogue is absent. | Scannable target-vs-measurement rows, text labels, keyboard-accessible details. At 320/375 use cards. Test known/unknown NFRs and prohibit fabricated targets. Screenshot NFR rows after IDs supplied. |
| Release/configuration â€” S1 | `/platform/about/`; platform read-only | View safe release identifier, build time/source and allowlisted non-secret configuration status. No settings edits. | Plain language, copyable build identifier, no secret disclosure. Mobile stacked definition list. Test exact allowlist and role denial. Screenshot release card. |
| Data governance/POPIA requests â€” S1 | `/platform/governance/`; platform read-only in initial page; no request fulfillment/deletion until approved policy exists | Inspect retention-policy metadata and request status/audit. New request/policy records. | Separate policy from status, show dates and ownership, no raw report/phone fields in list. Responsive labelled cards. Test privacy scoping, statuses, empty/error and role denial. Screenshot synthetic request log. |
| Administrator command centre â€” S2 | `/administration/` existing route: protected; if changes are necessary, stop for approval. Prefer a new `/administration/command/` route. COJ admin only; no platform governance | Drill from community to extensions, view saved report counts, ageing and attention queue. Needs community/extension data source plus reports/assignment/status; do not fabricate subareas. | F-pattern summary then drill-down; chunked counts, labelled internal age bands. Keyboard drill-down and mobile cards. Acceptance requires defined community/subarea source; test count totals, filters and all other roles denied. Screenshot COJ admin at chosen community. |
| Administrator enhanced queue/export â€” S2 | New `/administration/queue/`, `/administration/queue/export.csv`, `/administration/queue/print/`; admin only | Search/status/category/community/assignment filters, saved filters, validated bulk assignment, CSV/print. Reports, active team members and assignment audit. | Progressive filter panel and keyboard shortcuts documented; explicit selection count/confirmation. At 320/375 controls stack, rows become cards/scroll. Test CSRF, invalid IDs, mixed valid/invalid selection, export scope/privacy, other-role denial. Screenshot filtered queue before confirmation. |
| Administrator report workspace â€” S2 | New `/administration/reports/{reference}/`; admin only; no platform controls | Map, saved history, asset label and possible duplicate/recurrence links. Reports, updates, location and analytics recurrence inputs. | Group evidence and history, identify candidate hints as unverified, keyboard links, no map-only data. Single-column mobile with text address fallback. Test scoping, unlocated, no-candidate and permission states. Screenshot synthetic report with map and history. |
| Admin department/capacity and notifications â€” S2 | New `/administration/team/` and `/administration/notifications/`; admin only; no public staff directory | Review department/team, assignments and explicitly defined capacity; view attention events. `TeamMember`, report assignments, new optional capacity/notification data only if agreed. | Sortable labelled tables, workload summarized, no identities in public view. Test role boundaries, inactive users, empty state and no fabricated capacity. Screenshot team workload without real data. |
| Worker job search/today extension â€” S3 | Prefer new `/worker/jobs/`; worker only, assigned rows only | Find open/completed assignments and optionally group by date once a real internal date exists. Reports and assigned worker. | Large touch targets, short labels, one-handed, offline/empty/error state. Test assignment scoping under filter and detail links. Screenshot worker job list with synthetic assignment. |
| Worker department/expertise profile â€” S3 | New `/worker/profile/`; worker reads own profile, admin manages routing fields; worker cannot change role/team unless policy allows | View expertise and department routing; report routing candidates. New optional fields/relation, defined vocabulary. | Read-first, progressive edit only for permitted fields. Accessible chips with text labels; mobile stacked. Test own/other profile and role mutation denial. Screenshot worker profile. |
| Worker blocked/admin-help request â€” S3 | New `/worker/reports/{reference}/help/`; assigned worker can create, admin can read/respond; no self-reassignment | Request help with reason/note on assigned job; show acknowledgement/history. New help-request record linked to report and actor. | Clear receipt and next step, reversible draft before send, concise choices. Large outdoors targets, minimal typing. Test assignment recheck, CSRF, duplicate submission, admin routing, wrong-worker denial. Screenshot confirmation on synthetic job. |
| Worker offline notes â€” S3, conditional | New local pending-note UI on worker job route; authenticated assigned worker; cannot alter resident draft stores or write while offline directly | Queue note locally, then recheck assignment and idempotency online. Separate IndexedDB namespace and server receipt if feasible. | Explicit â€œon this device/pendingâ€ status, retry and discard. Test browser restart, account switch, assignment revoked before sync, no duplicate and compatibility with existing offline tests. Screenshot pending/retry states. Stop and seek approval if implementation requires protected resident recovery changes. |
| Resident notifications/preferences â€” S4 | New `/resident/notifications/`, `/resident/preferences/`; authenticated resident; own updates only | Read/update notification preference; no external delivery. `ReportUpdate` and new preference data. | Unread/read feedback and clear no-notifications state; controls keyboard labelled. Mobile inbox cards. Test owner scoping, preferences, CSRF and denied anonymous access. Screenshot synthetic inbox and preference saved state. |
| Resident privacy and request page â€” S4 | New `/resident/privacy/`; authenticated resident only; no cross-account export or immediate destructive delete | Inspect own stored-data categories and request export/deletion; track request. `UserProfile`, owned reports and approved request log; retention policy needed. | Plain language, explain consequences before submit, confirmation/receipt and status. Mobile single-column. Test authentication, ownership, no phone leak, CSRF, request states and non-destructive handling. Screenshot request confirmation using synthetic account. |
| Sign-out draft warning â€” S4 | Existing POST logout route is protected; add a prompt in a new UI component only; no sign-out flow/session semantics changes | Tell resident drafts will clear and allow continue/cancel; read local draft count. IndexedDB metadata only. | Keyboard dialog with focus management, clear/cancel; mobile full-width actions. Test empty/nonempty drafts, cancel retains draft, continue clears then logs out. Screenshot warning dialog at 375px. |
| Shared session/offline/accessibility pages/states â€” S5 | New pages/routes only where needed; role-specific, no protected shell edit without approval | Session-expiry explanation, shared notification centre, accessible offline/error state documentation; existing JWT/session and offline state signals. | Preserve shared shell and tokens; if shell modification is necessary, stop for approval. Meet semantic landmarks, focus restoration, keyboard and text-first state. Test each role, expiry/offline and 320/375. Screenshot per new URL and role. |
| Approved enhancements â€” S5 | URLs follow selected approved proposal; role scoped | Only ideas explicitly approved by user; existing models/data unless a safe new field is approved | Apply all principles above. Acceptance and tests written after approval; screenshot exact state. No enhancement is implicitly approved by this audit. |
| Additive accessibility/responsive review â€” S6 | Review all new URLs and report legacy issues separately; no legacy fixes without approval | Browser/UI state only | Run keyboard, focus visibility, contrast-token and 1440/tablet/375/320 checks on new work. Deliver issue report; fix only newly added code. Capture screenshots for each new/extended page and role. |

## Questions and approval gates

1. **NFRs:** supply the project NFR IDs, targets, measurement windows and owners before compliance comparison is implemented. No NFR catalogue was found in the checked-in docs/apps.
2. **Operational data definitions:** supply/approve the community-extension taxonomy and any standard internal follow-up targets; configurable provisional records are implemented, but no official source data or policy was found.
3. **Retention/POPIA operations:** approve retention periods and who fulfills export/deletion requests before destructive fulfillment is implemented.
4. **Enhancements:** select any ideas above before Slice 5. They are not included in implementation scope without approval.

No code change beyond this audit document was made for Slice 0. The working tree contained the pre-existing changes listed at audit start and was not cleaned, reset, or reverted. The owner later approved the explicit Platform Administrator design, which is implemented in iteration 011; the remaining questions above apply only to capabilities that need those data definitions or policies.
## Decision and implementation addendum â€” 14 November 2026

The owner approved explicit opt-in for Platform Administrator membership.
Existing Django superusers retain their operational and native `/admin/` access;
they do not receive `/platform/` access without a separately provisioned marker.
This policy, the controlled grant/revoke command and audit trail are implemented
in iteration 011 and tested against direct routes and native admin model views.

The requested NFR comparison is present as an unavailable state because the
project has no approved NFR catalogue. No official ward polygons, extension
taxonomy or internal follow-up durations were supplied. Analytics therefore uses
the existing recorded neighbourhoods and labels its internal review count as
follow-up rather than an SLA. No synthetic uptime or backup measurement is
reported. The COJ queue/overview, combined filters, metrics and CSV export were
extended additively, while department routing, geographic boundary management,
internal due-date configuration now have additive administrator screens, models,
and audit history. Since no approved official boundaries, extension taxonomy or
follow-up durations were supplied, the screens support provisional/configured
data only and label the targets as internal; they do not make official claims.
Destructive data-governance fulfillment remains unimplemented pending retention
rules and an authorized fulfillment process. External handoffs are manual notes;
no official COJ dispatch or other external system is connected.

## Corrected administrative role boundary — 14 November 2026

The previous account-governance allocation to COJ Administrators was incorrect.
The current implementation moves user creation/editing, activation, password
resets, role changes, departments, teams, worker membership and expertise into
the System Administrator workspace. The COJ workspace keeps report dispatch,
priority, status, analytics, assets, follow-up review and read-only worker/team/
department directories. Legacy `/administration/users/` GET requests from an
authorized System Administrator redirect to the governed account screen; all
COJ access, including direct POSTs, is denied. Department/team mutation URLs
under the COJ namespace are read-only or denied.

The separate System Administrator identity uses the existing explicit
membership marker. Superuser status alone cannot enter the System workspace or
view native Django user/team/audit models. Existing superuser operational flags
and `/admin/` access are preserved. The new Team registry is additive; migration
0018 imports legacy team keys into demonstration Team rows and attaches nullable
references without rewriting report assignments. A dedicated non-superuser
System Administrator can be created by the authenticated provisioning
command. See [System Administrator access plan](SYSTEM_ADMIN_ACCESS_PLAN.md) for
the safe per-installation superuser inventory and recovery sequence.

## System Administrator implementation and UI audit — 15 November 2026

The completed workspace redesign, its five navigation areas, role matrix,
governance checks, monitoring limits, visual layout, and validation evidence are
documented in [System Administrator workspace audit](SYSTEM_ADMIN_AUDIT.md).

