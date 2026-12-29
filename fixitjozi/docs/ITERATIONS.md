# FixIt Jozi iteration history

Keep one entry per completed iteration. Record the behavior, schema changes and
actual validation. Regenerate [ERD.md](ERD.md) when models change, then run
`python manage.py export_erd --check`. Iterations without a schema change still
get a log entry; the ERD remains unchanged when it already matches the models.

## 001 â€” Administrator priority assessment â€” 25 October 2026

- Residents describe the issue and its impact. They no longer select priority.
  New reports await assessment; administrators choose Low, Medium or High in
  their queue or report detail. Workers see the assessment but cannot change it.
- The report stores its latest assessment, assessor and date. Update history
  retains each assessed value. Resident corrections and worker progress preserve
  the assessment, including an assessment made during resident form validation.
- Migration `0010` adds assessment metadata, priority update history and the
  `unreviewed` default, plus a database constraint on valid report priorities.
  Migration `0011` returns older open reports without an administrator assessment
  to the assessment queue, preserving their previous value in history. Completed
  historical reports are retained.
- Baseline ERD documents the reporting, roles, authentication and operational
  tables. `export_erd` generates Markdown, Mermaid, SVG previews and a schema
  manifest directly from the models; `--check` detects missing or stale artifacts.
- Validation: all 165 automated tests pass, including 15 priority-policy tests
  and two ERD freshness/export checks. Resident browser smoke checks pass; team
  checks confirm administrator assessment, worker read-only priority, assignment,
  repair and account access at desktop, tablet, 375px and 320px. Production-mode
  Waitress/static-file smoke checks pass. Migrations are applied, the schema has
  no ungenerated migrations, ERD freshness and translation audits pass, and both
  SVG diagrams were visually reviewed. Live hosting and external delivery were
  outside these local checks.

## 002 â€” Community verification and repair-team workspace â€” 25 October 2026

- Neighbours can record, refresh or withdraw a recent still-here observation,
  independently of report support and the reporter's repair confirmation.
  Current observations count for 30 days and the current repair version;
  repaired issues with observations are flagged for administrator review.
- The worker portal gains searchable jobs, an assigned-job map and a dedicated
  mobile job screen with location, evidence, progress, repair upload and history.
  Assignment and role checks apply to both page access and saved updates.
- Migration `0012` creates `CommunityVerification`, unique on report, resident
  and repair version. The ERD, Mermaid/SVG diagrams and schema manifest include
  the new relationships. Existing users, reports and repair feedback are kept.
- Implementation and scope: [COMMUNITY_AND_REPAIRS.md](COMMUNITY_AND_REPAIRS.md).
- Validation: all 189 automated tests pass, including 16 community-observation
  tests and eight new worker-workspace tests. Resident lifecycle browser checks
  pass. Expanded team checks cover neighbour terminal-OTP sign-in, observation
  submission/withdrawal, administrator review, the assigned-job map with external
  tiles blocked, evidence/repair submission, assignment and account boundaries,
  and desktop, tablet, 375px and 320px layouts. Production-mode Waitress/static
  smoke and translation audits pass. The migration is applied; Django reports no
  pending model changes and the generated ERD matches the schema. Worker screens
  and the updated reporting SVG were visually reviewed. New guidance is English
  pending translation; offline uploads and physical-location verification are
  outside this iteration.

## 003 â€” Administrator analytics and QR assets â€” 25 October 2026

- Administrator-only analytics show current workloads, backlog age, oldest open
  reports, repeated reporting patterns and recorded mean/median resolution times.
  Reporting-period activity is distinguished from all-age current workloads;
  timing excludes missing/inconsistent dates and reopened reports.
- Administrators register and retire streetlights, bins and facilities, pick
  their map location, download locally generated QR SVGs and print asset labels.
  Public scans open the asset page; OTP preserves the asset context, and an
  explicit report submission uses its registered identity and coordinates.
- Reports keep their asset identity/location snapshot when registry details
  change. Existing priority, evidence, support and repair-feedback rules remain
  in the shared reporting workflow.
- Migration `0013` adds the registry, report relationship/snapshot and coordinate
  constraint. The generated ERD and schema manifest include these relationships.
- Implementation and limits: [ANALYTICS_AND_ASSETS.md](ANALYTICS_AND_ASSETS.md).
- Validation: all 215 automated tests pass, including 11 analytics tests and
  15 asset-reporting tests. Browser checks independently decode the actual QR
  image, follow its URL through terminal OTP and submission, verify the saved
  asset coordinates, download an SVG and generate a printable PDF. Analytics,
  registry and asset pages pass desktop/tablet/375px/320px layout checks. Existing
  resident and repair-team browser flows, production-mode smoke, translation
  audit and dependency checks pass. The migration is applied, no model migration
  is missing, and generated ERDs match the schema. Analytics, QR reporting and
  the updated reporting diagram were visually reviewed. Physical on-site labels
  and live deployment were outside these local checks.

## 004 â€” Full offline drafts â€” 26 October 2026

- Browser drafts now preserve text, location, three pictures and recordings,
  including saved evidence used during owner edits. A generic cached reporting
  screen can reopen offline after preparation; no authenticated pages, API
  replies, uploaded-media responses or CSRF tokens are cached.
- Reviewed Send creates a durable pending snapshot. Same-account checks, fresh
  CSRF, UUID idempotency and owner-only receipts recover unknown delivery outcomes.
  Offline edits have atomic acknowledgements, preventing repeated history/writes.
- Storage errors, readiness, local-only state, account changes and sign-out
  clearing are visible. Browser-closed delivery and permanent storage are not
  guaranteed. New explanatory copy is English pending translation.
- Migration `0014` adds `ReportEditReceipt`. The ERD includes its report/user
  relationships; the offline guide documents IndexedDB stores separately.
- Workflow and limits: [OFFLINE_DRAFTS.md](OFFLINE_DRAFTS.md).
- Validation: all 226 automated tests pass, including 11 offline receipt/shell
  checks. Offline browser checks restore three photos, a recording and exact
  coordinates after a real offline reload; recover a committed create whose
  response was lost without a second POST; preserve offline edit evidence and
  replacement/removal; prevent sending under missing/different sign-in; expose
  storage quota failures; and clear draft blobs plus other open tabs on sign-out.
  The UUID fallback is exercised by the browser check. Existing resident,
  repair-team, QR and analytics browser checks pass. Production-mode smoke
  verifies the public shell, worker manifest and every precached asset under
  versioned static storage. The migration is applied; schema/ERD, translation
  audit and whitespace checks pass. Mobile pending-send UI and the updated
  reporting ERD were visually reviewed. Physical devices, private-mode storage
  guarantees and browser-closed delivery remain outside these checks.

## 005 â€” Johannesburg palette and clearer feedback â€” 26 October 2026

- Public and role portals share yellow, black and white with blue accents.
  Application SVG illustrations and shared controls follow the palette; labels
  and icons accompany status colours. Primary actions use dark text on yellow.
  Category/helper panels, charts, map markers and legends share the same tokens;
  JavaScript map previews read the CSS palette. Technical Django administration
  and printable asset labels also load the shared theme. Error/upload states
  use burgundy with readable text on light and dark surfaces.
- Removed the Pause motion/Enable motion controls and their saved preference.
  Finite decorative animations automatically respect device reduced motion.
- Phone input, six OTP cells and sign-in actions share aligned edges and spacing
  from 320px to desktop. The South African phone chip preserves accepted input
  formats. Code entry retains paste, keyboard editing and autofill support.
  Community Sort by stays on one line.
- Server action messages and sign-in errors use dismissible toasts. Informational
  and successful messages time out with hover/focus/hidden-tab pauses; errors stay
  until dismissed. Field errors, recording and pending offline delivery remain
  beside their controls. Offline precaching includes the new shared styles/script.
- Open-report guidance distinguishes progress tracking/community observations
  from owner-only repair feedback after resolution. Added regression coverage
  for early direct submissions and a different resident's review attempt.
- No schema changes or migrations. The generated ERD matches the models.
  Implementation details: [VISUAL_REFRESH.md](VISUAL_REFRESH.md).
- Validation: all 228 automated tests pass. Resident Edge checks verify aligned
  phone/OTP controls and single-line sorting at 320, 375, 820 and 1440px, error
  toast dismissal, OTP paste/recovery, reduced motion and the reporting lifecycle.
  Staff/community verification, analytics/QR, offline recovery and production
  static/worker-manifest browser checks pass. Translation coverage is audited
  against the 521 current marked messages; seven languages cover all keys and
  four cover 388, with 133 documented English fallbacks each. Unmarked new copy
  remains English. No pending model changes or whitespace errors were found.
  Sign-in, home and community screenshots were visually reviewed. These are
  local browser checks; physical devices and live deployment were not tested.
  The final cross-site palette pass also passes `tools/theme_smoke.py`: computed
  action/map colours across every portal, technical administration in light/dark,
  escaped notification text, and readable deletion text/buttons. The related
  31 control, repair-experience and ERD tests pass again after the admin skin.

## 006 â€” Lower data use, accessible controls and remembered themes â€” 26 October 2026

- New resident and repair pictures are prepared locally before upload: sources
  up to 20 MB, a 1600px long edge and a smaller quality-80 JPEG where useful.
  Smaller originals are retained. The existing 5 MB submitted-file limit and
  server validation remain authoritative. Saved evidence and queued payloads
  are preserved; new replacements use preparation.
- Gallery and repair controls show preparation, ready state, sizes and savings.
  Preparing pictures blocks premature progression, retains the three-picture
  limit and does not overwrite previous pictures when a selection is invalid.
  Prepared picture blobs and original-size metadata survive offline restoration.
- Resident upload progress measures bytes sent and separately announces waiting
  for server receipt. Existing UUID/receipt recovery still checks unknown
  outcomes before repeating a POST. Native repair submissions announce sending
  without a simulated percentage.
- Automatic, Light and Dark modes share a browser preference across portals and
  tabs. Automatic follows device changes. The initial choice applies before
  styles paint; unavailable storage permits a current-page choice. Theme changes
  preserve form contents, pictures and map pins. Technical administration uses
  the same control; QR labels retain print-friendly light backgrounds.
- Semantic surfaces/foregrounds adapt cards, fields, notices, charts, uploads and
  local map layers. Improved control boundaries, focus, yellow selected states,
  dark worker navigation and native radio keyboard interaction. New explanatory
  copy is marked for translation. All ten translated catalogues have draft theme
  labels; missing guidance has explicit English fallbacks.
- No schema changes or migration. The generated ERD matches the models.
  Scope, implementation and review limits: [DATA_AND_ACCESSIBILITY.md](DATA_AND_ACCESSIBILITY.md).
- Validation: all 228 automated tests pass. Resident, staff/community, analytics,
  QR, offline recovery, theme and production static/worker-manifest checks pass.
  `tools/data_accessibility_smoke.py` verifies device/explicit choices, keyboard
  and Escape, reload/cross-tab persistence, blocked storage, forced-colour focus,
  sampled 4.5:1 text contrast and layouts at 320/375/820/1440px. It also verifies
  resident and repair-photo preparation, unchanged small originals, camera
  rotation, canvas fallback, offline prepared blobs, preparation gating and real
  transfer/awaiting-receipt feedback followed by one persisted report. A noisy
  large fixture was approximately 94% smaller; actual savings vary. Dark resident
  and worker screens were visually reviewed. Translation coverage matches all
  558 marked messages: English 558; six catalogues 524 each (34 fallbacks), four
  391 each (167 fallbacks). Schema/ERD, translation audit and whitespace checks
  pass. Fluent-speaker, physical-device and assistive-technology reviews remain
  outside these local browser checks; no full WCAG conformance is claimed.

## 007 â€” Dark-mode visual correction â€” 26 October 2026

- Replaced large olive panels and harsh card outlines with neutral charcoal
  surfaces. Page, cards, raised menus and inset fields/uploads have distinct
  levels; decorative borders are separate from stronger control boundaries.
- Reduced yellow to actions, small icons, selected states and route highlights.
  Public process cards/illustration areas, draft and verification panels, worker
  navigation, tables, toasts and charts now follow the same dark hierarchy.
- Fixed unreadable toast-dismiss hover, inactive-assignee text and dark chart
  fills. Restored semantic toast edges and upload-preparation/drag highlights.
- Restored the mobile sign-out glyph where both icon and label were hidden.
  Narrow appearance menus stay inside the viewport and above worker navigation;
  the focused skip link keeps dark text on yellow.
- No schema change or migration. The generated ERD matches the models.
- Validation: new `tools/dark_mode_smoke.py` passes neutral-surface and contrast
  checks across public/resident/admin/worker screens at 320/375/820/1440px. It
  exercises mobile menu bounds and radio hit targets, sign-out visibility,
  skip-link focus, secondary hover, selected categories, select options, error
  toasts, populated/error OTP and return to light mode. No overflow or JavaScript
  errors. Existing theme and data/accessibility browser checks pass, including
  remembered preferences, prepared pictures, offline restoration and submission.
  Production static/shell smoke, Django checks, translation audit, whitespace and
  ERD checks pass. Home, How it works, reporting and role screenshots were visually
  reviewed. No backend behavior changed; the full unit suite was not repeated
  for this styling correction.

## 008 â€” Clearer sign-in, location and reporting stages â€” 27 October 2026

- Removed the terminal-delivery notice and request-success toast from the OTP
  screen, and kept the team sign-in link off the code-entry stage. Added a
  prominent resend action with the existing 60-second cooldown. Codes expire
  after 120 seconds on the server; the page counts down to that same expiry,
  including after reload. SMS text uses the configured expiry. Resending still
  invalidates earlier codes and retains existing send/attempt limits.
- Pin clicks and GPS selections populate the address input immediately with
  coordinates, then request a nearby street label. Reverse lookup never moves
  the selected pin. Missing street data/offline use retain the coordinate
  fallback. New pins, manual typing and leaving Location cancel stale lookups.
  Forward and reverse requests share the provider gate and caching.
- Address search uses neighbourhood context and ranks query/house-number
  matches. Local search now includes all 461 MultiLineString road features
  previously skipped, and accepts road abbreviations and neighbourhood suffixes.
  Local street and area reference points remain explicitly approximate.
- Replaced cartoon artwork on Home and How it works with shared SVG icon
  compositions and brief entrance/check animations. Reduced-motion preferences
  suppress the animations. Both themes retain the same visual hierarchy.
- Report form stages show checks only after passing validation; editing clears
  affected completion states. The current stage has a dashed ring. Submitted
  reports show a full-width connected progress trail on desktop and a vertical
  version on mobile, with recorded dates and distinct resident confirmation.
- All eight categories supply their own heading, icon, impact prompt and field
  examples. Category changes preserve entered text. The guidance is embedded in
  the offline shell as well as the signed-in form.
- No schema change or migration. ERD check matches the models. Updated endpoint
  documentation and catalogue audit: 600 marked messages; English 600; six draft
  catalogues 516 each (84 English fallbacks), four 387 each (213 fallbacks).
  New guidance awaits translation and fluent-speaker review.
- Validation: all 238 Django tests passed, including expiry boundary, resend,
  address ranking, reverse lookup/authentication/throttle, local-road and offline
  guidance tests. Dedicated reporting-flow browser checks passed for resend,
  pin/address synchronization, stale-response protection, category changes and
  progress at 320/375/1440px in both themes. Offline recovery and dark-component
  browser checks passed, including reduced-motion and active-step contrast.
  The full browser smoke passed for OTP alignment/paste, reporting/evidence,
  tracking/repair feedback, map pins, languages and sign-out.
  Production HTTP/versioned-static smoke checks passed. System, ERD, translation
  and whitespace checks passed. External geocoding coverage and live SMS delivery
  are not exercised by the isolated provider/browser fixtures.

## 009 â€” Visible illustration animations â€” 27 October 2026

- Replaced the easy-to-miss load-time fades with moving icon compositions:
  floating cards and orbit icons, pin bounce, camera motion, ripple rings,
  sequential reporting milestones and animated checks. Each decorative sequence
  settles within five seconds and can replay when the illustration re-enters
  the viewport, on pointer entry or when a containing action receives focus.
- Start motion when illustrations become visible, so below-the-fold artwork
  does not finish before it is seen. How it works now loads the shared motion
  controller as Home already does. Hidden pages stop decorative motion; device
  reduced-motion changes immediately suppress it. No motion buttons were added.
- No schema change or migration. Validation: the isolated reporting-flow browser
  check passed in both themes, including measured movement over time, settled
  animation state, hover replay, scroll entry on Home and How it works, and
  immediate reduced-motion suppression. Existing responsive reporting, OTP,
  category and map-flow checks in that script also passed. Django system checks,
  ERD check and whitespace checks passed. The full unit suite was not repeated
  for this CSS/JavaScript presentation change.

## 010 â€” Illustrated reporting scenes â€” 27 October 2026

- Replaced the repeated floating icon card with four original vector scenes,
  informed by the My Smart City and Snap Send Solve references: neighbourhood
  reporting, a phone capturing road damage, a route/pin on a map, and a worker
  repairing the road. Home and How it works share the distinct process scenes.
- The hero phone cycles through capture, location and completion. The photo
  scene scans/captures and displays a thumbnail; the map draws a route and lands
  a pin; the repair scene moves the tool, fills the damage and reveals a check.
  Scene timelines loop while visible instead of stopping after an entrance.
- Off-screen and hidden-tab scenes pause. Device reduced motion leaves readable
  static illustrations and immediately disables active timelines. Existing
  reporting progress/check controls keep their brief transition animations.
- Separated illustration markup into `core/templates/core/scenes/` and palette/
  animation styles into `css/civic-scenes.css`. Removed obsolete icon-composition
  CSS. Both public pages load the new stylesheet after theme styles; it is not
  part of an old offline worker's cached static allowlist. No remote animation
  assets, videos or libraries are required. Existing colour themes are retained.
- No schema change or migration. Validation: reporting-flow browser smoke passed
  with distinct-scene checks, measured movement, continued playback after five
  seconds, all three hero phases, off-screen pause and reduced-motion suppression.
  Mobile/desktop light/dark screenshots were reviewed. Production HTTP and
  versioned-static smoke passed. Django system, ERD, translation and whitespace
  checks passed. No new translatable copy; coverage remains 600 marked messages.
  Full unit tests were not repeated for this presentation-only iteration.

## 011 â€” Explicit Platform Administrator access â€” 14 November 2026

- Added a separate technical workspace at `/platform/` with local database and
  configured-storage checks, privacy-safe security activity counts, read-only
  account and platform-access audit views, and explicit unavailable states for
  backups, uptime, background jobs and the missing NFR catalogue. Release details
  use an allowlist of non-secret settings. The existing `/admin/` and
  `/administration/` permissions remain in place for Django superusers and COJ
  operational administrators.
- Platform membership is never inferred from Django `is_superuser` or `is_staff`.
  A controlled `provision_platform_admin` command requires an explicit bootstrap
  by an active Django superuser for the first grant, then a marked Platform
  Administrator actor. The command verifies the named operator with a
  non-echoing interactive password prompt; the password is not accepted on the
  command line or logged. It prevents removal of the last active member and
  records grant/revocation actor, subject, action and time without secrets.
- The COJ overview has database-backed KPIs with current-backlog versus period
  scopes, and the analytics page adds category/status/geography/team charts,
  resolution-time trend, combined filters, and a privacy-reviewed CSV export.
  The queue adds combined search, status/category/priority/neighbourhood/team/
  allocation/date filters and priority sorting. Internal follow-up counts are
  explicitly not SLA breaches. The operational portal uses the COJ Administrator
  label and states that this demonstration is not connected to COJ dispatch.
- Migrations `0015` and `0016` create explicit membership/audit tables and change
  only the displayed team-role choice label. They perform no role backfill and
  do not alter existing account, report or demonstration rows. Analytics and UI
  work added no other schema changes. The measured marked-message catalogue is
  now 599 keys; the language coverage document reflects its current counts.
- Validation: all 254 Django tests passed. Team workflow, insights/QR and
  Platform workspace browser smokes passed. Platform pages were checked at 320,
  375, 820 and 1440px in light and dark themes. Django system check,
  `makemigrations --check --dry-run`, translation audit, ERD freshness check and
  `git diff --check` passed. The translation catalogues remain drafts pending
  fluent-speaker review. Official geographic boundaries, configurable department
  routing, internal due-date targets, backups, uptime monitoring and external COJ
  integrations remain unavailable or unconfigured; no official claims are made.

## 012 â€” Department routing and operational configuration â€” 14 November 2026

- Added configurable service departments and category responsibility, optional
  department links for workers and reports, and an administrator routing action
  with category and worker-eligibility checks. Department changes and report
  routing retain actor history. Queue and analytics filters can scope by service
  department.
- Added configurable geographic areas and extension-to-ward intersections,
  source/verification metadata, and report classification records. Coordinate
  matching supports polygons and multipolygons and distinguishes unknown,
  ambiguous, provisional and source-checked outcomes. No official boundaries or
  approved extension taxonomy were supplied, so absent or demonstration data is
  explicitly provisional.
- Added editable internal follow-up rules and an open-report status view. These
  are internal review targets, not municipal SLAs. Added staff-entered external
  handoff references with actor history; no external dispatch or integration is
  contacted. New department, geography, follow-up and handoff screens are linked
  from the COJ Administrator workspace.
- Migration `0017` adds the operational domain tables and nullable report/team
  department links. It has no data backfill and preserves existing reports,
  accounts, permissions and demonstration rows. ERD source and generated files
  were refreshed for the migration. No later schema change was made.
- Validation: `manage.py check`, `makemigrations --check --dry-run` and
  `manage.py export_erd --check` passed. Focused role, routing, geography,
  follow-up and admin operations tests passed after correcting a test fixture to
  use the model's supported handoff state. All 263 Django tests passed. The team
  browser smoke passed through account creation, assignment, worker activity,
  repair review and deactivation across desktop, tablet and narrow mobile widths.
  The Platform browser smoke also passed for all eight technical pages at 320,
  375, 820 and 1440px in light and dark themes. Translation catalogues remain
  drafts awaiting fluent-speaker review; no official geography, SLA or dispatch
  integration is asserted.

## 013 â€” Separate COJ operations from system administration â€” 14 November 2026

- Split the workspaces and server permissions. COJ Administrators retain report
  assessment, prioritisation, assignment, operational analytics and read-only
  department, team and worker directories. Account, department, team, worker
  membership, geography and follow-up configuration is managed in the explicit
  System Administrator workspace. A System Administrator marker alone grants
  no report operations; Django superusers retain their operational role and
  native admin entry but do not acquire System Administrator access by status.
- Added explicit System Administrator checks to provisioning, account/team
  services, operational endpoints, APIs and native Django model administration.
  Provisioning and revocation require an authenticated, password-confirmed
  operator; actor, account, timestamp and action are audited without passwords
  or tokens. The initial controlled bootstrap uses an existing active
  superuser; later grants require a marked System Administrator. No user role
  is assigned by migration.
- Added the `Team` registry and linked existing team membership through a
  nullable foreign key while preserving legacy team text and report assignments.
  Migrations `0018` and `0019` create this registry/link and update displayed
  System Administrator labels. Existing user, report, permission and demo data
  are not reset or replaced. The data migration only seeds team registry entries
  from existing team identifiers and fills the new nullable relation.
- Refreshed the marked-message catalog for the two new team-assignment labels;
  both use the documented English fallback until localization review. The
  audited source catalog contains 599 keys.
- Validation: all 268 Django tests passed. The team browser smoke passed account
  creation, COJ report dispatch, assigned-worker repair, repair review and access
  revocation; the Platform browser smoke passed all eight technical pages at
  320, 375, 820 and 1440px in light and dark themes. `manage.py check`,
  `makemigrations --check --dry-run`, `manage.py export_erd --check`, translation
  audit and `git diff --check` passed. The test database applied both migrations;
  the configured development database was not migrated or modified.

## 014 â€” System Administrator workspace redesign â€” 15 November 2026

- Reorganized the explicit System Administrator workspace into five destinations:
  Overview, People & Access, Organisation, System & Security, and Settings. The
  persistent sidebar supports collapse on desktop and a keyboard-operable mobile
  drawer with Escape handling, focus management, and responsive layouts.
- Split account creation from the searchable, filterable account directory and
  added focused account, department, and team detail pages. Team membership and
  expertise remain distinct from report assignment. High-impact account, team,
  and department changes require server-side confirmation; deactivation keeps
  existing records and report assignments intact.
- Overview metrics use existing account, audit, login-attempt, and database
  checks. Unavailable integration, backup, uptime, performance, and error data
  is labeled unavailable rather than presented as live monitoring. No role or
  operational permission behavior was expanded.
- No schema change and no migration. Existing accounts, reports, permissions,
  migrations, and demonstration data were preserved. The ERD matches the model
  state.
- Validation: all 271 Django tests passed; `manage.py check`,
  `makemigrations --check --dry-run`, `manage.py export_erd --check`,
  translation audit, and `git diff --check` passed. The existing translation
  audit reports English fallbacks in the draft non-English catalogues. Platform
  browser smoke passed at 320, 375, 768,
  1024, 1440, and 1920px and verified collapsed navigation, mobile keyboard
  behavior, light/dark themes, and screenshots. The worker/resident workflow
  smoke passed account creation, first-login password change, worker job
  completion, resident confirmation, and administrator deactivation.

## 015 â€” System Administrator implementation audit â€” 15 November 2026

- Added a dedicated audit page documenting the System Administrator role
  boundary, five-section navigation, page inventory, governance safeguards,
  honest monitoring states, responsive layout, and validation evidence. Added
  a link from the existing build audit.
- No application behavior, schema, or migration changed. No account, report,
  permission, or demonstration data was read into or copied into the audit.
- Validation: reviewed the audit statements against the current routes, shared
  role policy, governance views, and workspace template. Confirmed the linked
  audit document and screenshot-artifact directory exist. `git diff --check`
  passed. Application tests were not rerun for this documentation-only update;
  the stated test and browser-smoke results are from iteration 014.

## 016 â€” Remove redundant System Administrator sidebar menu â€” 16 November 2026

- Removed the **Account & appearance** disclosure from the System Administrator
  sidebar and deleted its unused popover styles. The theme control remains in
  the top bar; account identity and sign-out remain in the sidebar. Password
  change and Help & privacy remain available in the site footer.
- No schema, role, or account behavior changed. Updated the workspace audit
  document to match the visible layout.
- Validation: template and stylesheet references checked; `git diff --check`
  passed. Browser and Django tests were not rerun for this small navigation-only
  change.

## 017 â€” Give monitoring entries dedicated pages â€” 16 November 2026

- Removed Performance and Application errors status panels from the System
  health page. Their System & Security navigation entries now open dedicated
  pages with the truthful monitoring status and source explanation. System
  health retains its health checks and a concise note about their scope.
- No schema, role, or data changes. Updated the System Administrator audit page
  with the new page destinations and shorter health-page structure.
- Validation: checked route/template/nav references, `manage.py check`,
  `manage.py export_erd --check`, and `git diff --check`. Django/browser tests
  were not run for this presentation and routing change.

## 018 â€” Remove duplicate audit navigation link â€” 16 November 2026

- Removed the duplicate **Account activity** link from People & Access. The
  single Audit logs destination remains under System & Security and continues
  to show access, account, and organisation events. Account-specific activity
  remains available on the relevant account detail page.
- No schema, permission, or audit behavior changed. Updated the workspace audit
  page inventory to show the single navigation destination.
- Validation: confirmed the sidebar contains one Audit logs link and no
  Account activity link; `git diff --check` passed. Django and browser tests
  were not run for this navigation-only change.

## 019 â€” Source-backed System & Security investigation â€” 16 November 2026

- Renamed the `/platform/health/` destination to Technical Operations. Added a
  point-in-time observation time, connected-source table, component checks, and
  clear operational coverage gaps. Database/storage probes are not described
  as uptime.
- Added real date/category/outcome filters and daily count charts with table
  equivalents to Security Events, using only `TeamLoginAttempt` and `OTP`
  records. Added date, actor, action, and text filters plus independent
  pagination and daily counts to both existing Audit Logs sources. Audit
  summaries are no longer rendered or searched. Narrow table regions are
  keyboard focusable and identify horizontal scrolling; security chart bars
  separate the two recorded categories.
- Added an Incidents route with an honest no-register state and documented the
  proposed additive incident/timeline schema that requires approval. Improved
  Performance, Application Errors, and Backups & Recovery to explain their
  missing sources and safe setup requirements; no fake statistics or actions
  are offered.
- Added the design reference mapping and operational source/formula/security
  documentation in `docs/platform/`. Extended the isolated screenshot tool to
  select page slugs and include the incidents route.
- No model or migration change. The ERD was not regenerated because the schema
  did not change; `manage.py export_erd --check` passed.
- Validation: baseline `manage.py check` passed and baseline platform/role/ERD
  tests passed (38 tests). Post-change `manage.py check` and
  `manage.py export_erd --check` passed; `manage.py test platformadmin
  core.test_roles` passed (40 tests); `git diff --check` exited successfully
  (Git reported only existing LF-to-CRLF working-copy notices). Generated 281
  synthetic screenshots for the seven System & Security pages plus the
  capture tool's documented missing-governance reference at desktop, tablet,
  375 px, and 320 px in light/dark themes, with populated, loading, injected
  error, permission-denied, and empty states. Representative screenshots were
  visually reviewed. No schema change; the ERD matches current models.

## 020 â€” Improve monitoring visualization and text layout â€” 16 November 2026

- Added a source-backed coverage distribution bar to Technical Operations and
  wrapped its source details into the available panel width. Small-screen rows
  now stack as readable cards.
- Added labeled empty-state graph panels for request volume, p50/p95 response
  time, 5xx rate, and sanitized error occurrences. These show units, source,
  observation window, and formulas where relevant without plotting fabricated
  measurements. Existing Security Events and Audit Logs graphs remain based on
  their recorded rows.
- Added clear runbook/lifecycle diagrams to Backups & Recovery and Incidents.
  Refined text measure and graph-panel spacing across the platform theme.
- No model, migration, role, API, or database change.
- Validation: `manage.py test platformadmin.test_monitoring` passed (4 tests);
  `manage.py check` passed; `manage.py export_erd --check` passed;
  `git diff --check` exited successfully with existing LF-to-CRLF notices.
  Refreshed the 281-image synthetic capture matrix at desktop, tablet, 375 px,
  and 320 px in light/dark themes, including populated, loading, injected-error,
  permission-denied, and empty states. Reviewed final desktop and 320 px
  captures; source labels wrap as readable mobile rows and graph panels fit
  without horizontal clipping.

## 021 â€” Render security activity as a real graph â€” 16 November 2026

- Replaced the fragile flex-bar rendering on Security Events with a responsive
  SVG grouped bar chart. It plots daily failed staff sign-ins and OTP challenges
  from the filtered database records, with a count axis, dates, tooltips, legend,
  and the daily table equivalent.
- Added varied seven-day synthetic failed-sign-in and OTP records only to the
  isolated screenshot capture fixture, so the graph can be reviewed with
  multiple nonzero data points. The fixture database is temporary and deleted
  at capture exit; no demo rows are inserted into the application's database.
- No production data, model, migration, or permission change.
- Validation: `manage.py test platformadmin.test_monitoring` passed (4 tests);
  `manage.py check` passed; `manage.py export_erd --check` passed;
  `git diff --check` exited successfully (with a line-ending notice only).
  Refreshed 40 synthetic Security Events screenshots at desktop, tablet, 375 px,
  and 320 px in light/dark themes, covering populated, loading, injected-error,
  permission-denied, and empty states. The capture tool also generated its
  governance missing-route
  screenshot.
  Reviewed desktop and 320 px populated
  captures; the count axis and responsive chart are readable, with horizontal
  scrolling available for the full small-screen date range.

## 022 — Implement platform reliability and security requirements — 17 November 2026

- Added privacy-limited request metrics, grouped server-error records, safe
  rejection logging, freshness and health views, route-level percentiles, and
  real request-volume, latency, and HTTP 5xx charts with exact-value tables.
  Fixed the performance plots to display all time buckets at desktop and narrow
  mobile widths; latency p50 and p95 now use separate visible series.
- Added administrator workflows for access review, incident registration,
  security event review, recovery evidence, privacy requests and assessments,
  data-category registration, retention schedules and holds, release evidence,
  and the specialist requirements register. Evidence begins unverified and
  requires an independent reviewer; retention candidates are not deleted.
- Added privacy-safe resident pseudonyms in platform views, audit details, and
  exports. OTP verification and delivery states are separate; delivery remains
  unknown without provider receipts. No synthetic telemetry was inserted into
  the application's database.
- Added an 80-item FR/NFR traceability register and implementation coverage
  guide. Updated the isolated screenshot fixture so synthetic examples exist
  only in its temporary SQLite database.
- Added migrations `0020` through `0023` for telemetry/governance records,
  OTP states, required incident evidence references, and positive retention
  durations, and applied them to the local database with `manage.py migrate`.
  Regenerated and reviewed `docs/ERD.md` and `docs/erd/`.
- Validation: `manage.py test platformadmin.test_monitoring
  platformadmin.test_governance platformadmin.test_requirements core.test_roles`
  passed (38 tests); `manage.py check` reported no issues;
  `manage.py makemigrations --check --dry-run` reported no changes;
  `manage.py export_erd --check` matched current models; and `git diff --check`
  exited successfully (Git reported LF-to-CRLF working-copy notices).
  Captured 72 synthetic screenshots across governance, access review, data
  governance, requirements, performance, errors, security, incidents, and
  recovery at desktop and 320 px mobile in both themes. Final performance
  captures were reviewed after the chart layout fix.

## 023 — Add page references and reduce administrative page crowding — 17 November 2026

- Added direct public reference-image links and page-specific layout patterns for all 29 System Administration URL routes in [ADMIN_PAGE_VISUAL_REFERENCES.md](platform/ADMIN_PAGE_VISUAL_REFERENCES.md).
- Kept governance records visible while making secondary entry and row-action forms expandable. Added a narrow-screen table cue and keyboard-focusable table regions. Simplified the requirements catalogue to four visible columns with acceptance, verification, trace, and standards details available per row.
- Corrected separator characters in account and access-review text.
- No model or schema change; no migration was needed. The generated ERD remains current.
- Validation: 38 focused Django tests passed; `manage.py check` reported no issues; `makemigrations --check --dry-run` found no changes; `export_erd --check` matched the models; and `git diff --check` exited successfully. Reviewed four synthetic populated screenshots of Privacy & Retention and Requirements at desktop and 320 px mobile widths. The temporary capture data stayed outside the repository.
