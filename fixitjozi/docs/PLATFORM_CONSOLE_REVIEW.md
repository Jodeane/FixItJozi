# FixIt Jozi Platform Administrator console review

**Review date:** 16 November 2026  
**Scope:** current `/platform/` routes and rendered console, operations-console
information architecture, telemetry and audit gaps, privacy, and a staged
design proposal.  
**Review type:** repository inspection, synthetic browser captures, reference
research, and heuristic review. This is not a production assessment, a formal
WCAG conformance audit, a legal opinion, or an infrastructure penetration test.

## Executive summary

The console has a clear starting structure: a persistent, grouped sidebar;
separate People & Access, Organisation, System & Security, and Settings areas;
and an Overview with four real account/security/database indicators. The
explicit Platform Administrator membership is separate from Django superuser
and COJ operational roles. The server checks the membership on platform routes.

The main limitation is observability, not presentation. The current installation
can check a database query and whether configured storage responds. It has no
application performance provider, centralized error feed, uptime monitor,
background-job monitor, verified backup metadata, delivery receipts, or
approved non-functional-requirements catalogue. The dashboard consequently
cannot truthfully answer “is the platform healthy?” end to end. The existing
pages state these gaps rather than inventing measurements; the Overview’s
“Healthy” database card must not be read as a whole-platform health result.

**Recommendation:** keep the grouped side navigation on desktop and its
keyboard-operable drawer on narrow screens. Keep platform governance separate
from COJ report work. Make Overview a signal-quality-aware status summary, and
build real monitoring behind it only after owners select data sources, targets,
retention, recovery objectives, and incident responsibilities. Treat missing
sources or targets as **Unknown**, never healthy.

No application code was changed for this review. The capture script is a
standalone review tool and uses a temporary SQLite database, synthetic records,
and a temporary media folder.

## 1. Current-state inventory

Status meanings: **DONE** means a page/route and its stated current behavior
exist; **PARTIAL** means a screen exists but does not fulfill the Platform
Administrator responsibility described in the brief; **MISSING** means no
route or screen was found. “DONE” is not a claim of production readiness or
compliance.

| Page / status | Current evidence | What it does today | Primary capture |
| --- | --- | --- | --- |
| `/platform/` — PARTIAL | `platformadmin/views.py:dashboard`; `platformadmin/templates/platformadmin/dashboard.html` | Four cards: active accounts, privileged accounts, a request-time database check, and failed staff sign-ins over 24 hours; needs-attention list and merged recent access/TeamAudit activity. It does not measure end-to-end service health. | `overview-desktop-light-populated.png` |
| `/platform/health/` — PARTIAL | `platformadmin/views.py:_health_checks,health`; `platformadmin/templates/platformadmin/health.html` | Executes `SELECT 1`; asks the configured storage backend to answer a read-only `exists` check; labels background jobs and backups Unknown and uptime Unavailable. Checks do not measure capacity, duration history, external health, or recovery. | `health-desktop-light-populated.png` |
| `/platform/performance/` — PARTIAL | `platformadmin/views.py:performance`; `platformadmin/templates/platformadmin/performance.html` | Explicitly says there is no performance provider, graph, or measurement window. No latency, throughput, error-rate, or saturation data is collected for this screen. | `performance-desktop-light-populated.png` |
| `/platform/application-errors/` — PARTIAL | `platformadmin/views.py:application_errors`; `platformadmin/templates/platformadmin/application_errors.html` | Explicitly says no central error event store or occurrence counter is connected. It is a status page, not an error search tool. | `application-errors-desktop-light-populated.png` |
| `/platform/accounts/` — PARTIAL | `platformadmin/governance.py:accounts`; `platformadmin/templates/platformadmin/accounts_manage.html` | Search and filters cover roles, status, department, and team; the list is paginated. Team-account create/edit/reset routes exist. Resident rows are read-only, Django superusers and System Administrator accounts are protected, and Platform Administrator access is provisioned by command. | `accounts-desktop-light-populated.png` |
| `/platform/accounts/create/` — DONE for team accounts | `platformadmin/governance.py:account_create`; `platformadmin/templates/platformadmin/account_create.html` | Creates COJ Administrator or Worker accounts and requires an initial password change. It does not grant Platform Administrator membership. | `account-create-desktop-light-populated.png` |
| `/platform/accounts/<id>/` — PARTIAL | `platformadmin/governance.py:account_edit`; `platformadmin/templates/platformadmin/account_edit.html` | Edits eligible staff roles/status, resets another account’s password, revokes sessions through the service, and shows recent account activity. Residents, superusers, and marked System Administrators are not editable here. | `account-detail-desktop-light-populated.png` |
| `/platform/audit/` — PARTIAL | `platformadmin/views.py:audit`; `platformadmin/templates/platformadmin/audit.html`; `core/models.py:PlatformAdministratorAudit,TeamAudit` | Paginates Platform Administrator grants/revocations (25/page) and displays up to 50 recent account/organisation events. It lacks full event coverage, search/filter/export, retention display, and integrity/forwarding evidence. | `audit-desktop-light-populated.png` |
| `/platform/security/` — PARTIAL | `platformadmin/views.py:security`; `platformadmin/templates/platformadmin/security.html` | Shows aggregate staff login-attempt and resident OTP-challenge counts for a 24-hour window. It does not provide rate-limit-hit counts, provider delivery receipts, alert history, or detailed event investigation. It avoids showing phone/IP hashes, OTPs, and tokens. | `security-desktop-light-populated.png` |
| `/platform/recovery/` — PARTIAL | `platformadmin/templates/platformadmin/recovery.html` | Says no backup provider, verified metadata, or restore-drill record is connected. There is no backup inventory, RPO/RTO, last successful backup, or restore evidence source. | `recovery-desktop-light-populated.png` |
| `/platform/compliance/` — PARTIAL | `platformadmin/templates/platformadmin/compliance.html` | Says no approved NFR identifiers, targets, measurement windows, or owners are configured. No target-versus-measured assessment is possible. | `compliance-desktop-light-populated.png` |
| `/platform/about/` — PARTIAL | `platformadmin/views.py:about`; `platformadmin/templates/platformadmin/about.html` | Shows allowlisted release/build/environment/database/debug values with fallbacks. It is not an editable deployment configuration, release history, or change record. Secret settings are not exposed. | `configuration-desktop-light-populated.png` |
| `/platform/governance/` — MISSING | No matching route in `platformadmin/urls.py`; capture confirms the missing route | Governance work is spread across account, department, team, membership, geography, follow-up, audit, and settings pages. There is no page at this requested URL. | `governance-desktop-light-missing.png` |
| Organisation routes — DONE as configuration screens | `platformadmin/governance.py`; corresponding templates for departments, teams, memberships, geography, and follow-ups | Manage departments/categories, teams, worker membership/expertise, provisional geography, and internal follow-up targets. Membership is distinct from individual report assignment. These are organization controls rather than technical observability. | `departments-desktop-light-populated.png`, `teams-desktop-light-populated.png`, `memberships-desktop-light-populated.png`, `geography-desktop-light-populated.png`, `follow-ups-desktop-light-populated.png` |

The exact image, route, role, viewport, theme, state, HTTP status, and capture
method for every image are listed in
[`docs/screenshots/platform/current/index.csv`](screenshots/platform/current/index.csv).
The index includes all currently routed platform views, create/detail routes,
four viewport sizes, both themes, and each applicable state. The missing
Governance route is recorded once because it has no page to render.

### Annotated findings from our screenshots

| Finding | Evidence | Observation and impact |
| --- | --- | --- |
| Overview leads with account counts rather than service health | `overview-desktop-light-populated.png`; `overview-mobile-375-dark-populated.png` | The four cards are countable and easy to scan, but three describe account/access state and one is a single request-time database probe. A Platform Administrator looking for service health has to interpret the card’s narrow scope. Add a visible “partial visibility” state and show signal freshness/source beside every operational signal. |
| Health has clear status labels but no freshness context | `health-desktop-light-populated.png`; `health-mobile-320-light-populated.png` | Text labels make statuses understandable without color. “Available” means the check worked during this request; the screen does not show when a last successful check was recorded or whether the signal is stale. Explain that inline and add `checked at` only if a durable timestamp exists. |
| Empty monitoring pages are honest but not actionable | `performance-desktop-light-populated.png`; `application-errors-desktop-light-populated.png` | Both pages clearly say the provider/feed is absent. There is no graph to mislead, but no owner, setup path, or next-step link. Add a concise “not connected” explanation and implementation owner only after an owner/provider is chosen. |
| Account tables prioritize comparison, with mobile density tradeoffs | `accounts-desktop-light-populated.png`; `accounts-mobile-375-light-populated.png`; `accounts-mobile-320-dark-populated.png` | Search/filter/table grouping is appropriate for staff administration. Six columns cannot be comfortably compared at 320 px; the table relies on a contained scroll region. Keep the full comparison table on desktop and provide stacked row cards or a compact column set on mobile. Do not hide status or role. |
| Role filters are not separate role administration pages | `accounts-desktop-light-populated.png` and nav capture | “Staff accounts”, “Roles & permissions”, and inactive-account navigation entries are presets into one directory. This is efficient for expert users but a novice may expect a permission editor. Label the presets as filters or make the target page heading/state clearly reflect the filter. |
| Account lifecycle coverage is narrower than “all four roles” | `account-create-desktop-light-populated.png`; `account-detail-desktop-light-populated.png` | Create/edit workflows are for COJ staff and workers. Residents are read-only and System Administrator membership uses a controlled command. This separation is safer, but the console does not yet provide a complete lifecycle/privacy workflow for every role. Define resident-account responsibilities before expanding edit controls. |
| Audit is split across a strong access log and a bounded recent-change list | `audit-desktop-light-populated.png`; `account-detail-desktop-light-populated.png` | Who/what/when is visible for current recorded events; Platform access rows paginate, while the other table is capped at 50. No retention, log-integrity, export, or central forwarding state is visible. Do not imply this is a complete or tamper-proof audit trail. |
| Security events are aggregate counters, not an investigation queue | `security-desktop-light-populated.png` | The page avoids identifiers and credential values, which is a good privacy default. A count cannot show outcome, cause, event source, alert status, or a safe correlated sequence. Add an event list only from a reviewed allow-listed schema and retention policy. |
| Recovery and NFR pages communicate missing evidence | `recovery-desktop-light-populated.png`; `compliance-desktop-light-populated.png` | “Not configured” / “Unavailable” is more trustworthy than a fabricated success badge. The next decision is organizational: name a backup owner/provider and approve RPO/RTO; define NFR owners/targets before rendering status. |
| Governance route is absent while duties are distributed | `governance-desktop-light-missing.png`; `platformadmin/urls.py` | There is no `/platform/governance/` landing page. A single landing page could summarize ownership and links, but should not duplicate the destination pages or add another long dashboard. |
| Loading and error evidence is deliberately labeled as simulation | `*-loading.png`; `*-error.png`; `index.csv` | The app has no page-specific loading skeletons or provider error states for these routes. Loading captures hold the document response; error captures inject a synthetic HTTP 500. They are test conditions, not screenshots of real product states. The error case demonstrates that a user-facing retry/incident message is not yet established for all failures. |
| Permission-denied evidence must not expose DEBUG request data | `*-permission-denied.png`; `index.csv` | The server returns its actual authorization status to a COJ Administrator request. The capture tool replaces the DEBUG response body with a synthetic privacy-safe denial card so request cookies or headers never appear in screenshots. This is not a claim that the app currently renders that denial card. |
| Color and focus require a separate manual check | All light/dark and mobile captures; `core/static/css/platformadmin.css` | Status badges include text, not color alone. Screenshots cannot prove color contrast, keyboard focus visibility, target size, screen-reader names, or correct focus return. The prior smoke script checked mobile drawer focus/Escape; this review does not claim WCAG conformance. |

### Capture method and limits

`tools/platform_console_capture.py` follows the repository browser-smoke pattern.
It sets `DJANGO_DB_PATH`, media, and static roots to a unique temporary
directory, removes inherited PostgreSQL connection variables for the capture
process, asserts the configured database is the temporary SQLite file, runs
migrations only there, and uses synthetic accounts/events. Generated passwords
are held only in process memory and are never printed or written to the index.
Third-party browser requests are blocked. The temporary database and files are
removed after the server shuts down.

The capture matrix records four widths: desktop 1440, tablet 768, mobile 375,
and mobile 320 CSS pixels; light and dark themes; and populated, empty, loading,
HTTP-error, and permission-denied states for every routed page. Detail pages
have real synthetic parent records and empty related activity in the empty
state. `governance` is a single missing-route capture. The index explains that
loading and error are injected conditions and that the permission-denied body
is sanitized for privacy. No competing vendor screenshot is copied or embedded.

## 2. Reference research and design principles

### Monitoring and incident-console patterns

- **Start with signals that explain user impact.** Google SRE’s four golden
  signals are latency, traffic, errors, and saturation. A request-time `SELECT
  1` is a database reachability check, not a substitute for those service
  signals. Percentiles/histograms help expose slow tails better than averages;
  collection windows and bucket resolution should match the question and
  measurement cost (Beyer et al., 2016; Google SRE, n.d.).
- **Use question-led dashboards and explicit drill-down.** Grafana recommends
  dashboards answer a defined question, use a logical story, limit sprawl, and
  link to the next level. CloudWatch makes `INSUFFICIENT_DATA` a distinct state
  instead of treating lack of data as healthy. Apply the pattern without
  importing vendor screenshots or assuming either product’s backend
  (Grafana Labs, n.d.; AWS, n.d.).
- **Treat audit as an operated data system.** OWASP recommends recording
  enough event context for “when, where, who, what” investigation while
  excluding or masking passwords, access/session tokens, secrets, and sensitive
  personal data. It also warns that logs need access control, integrity,
  monitoring, retention, and safe failure behavior. NIST SP 800-92 covers
  planning and operating log management; NIST has announced work on a revised
  planning guide, so use 800-92 as background rather than a claim of current
  control compliance. NIST SP 800-53 Release 5.2.0 is a control catalogue, not
  a certification badge (OWASP Foundation, n.d.; Kent and Souppaya, 2006; NIST,
  2025).

### Interaction and information architecture

- **Grouped side navigation is recommended over a horizontal tab bar.** This
  console has many infrequent destinations and several workflow groups. Tabs
  would either overflow at 320 px or hide options in a second row, while an
  ungrouped list would make every destination a simultaneous choice. Keep five
  persistent desktop groups with visible, plain-language labels; show their
  relevant sublinks in a predictable expanded group; use a labeled mobile menu
  button and drawer on 320 px. The visible current location and breadcrumb
  reduce recall. Hick’s 1952 choice-reaction result motivates reducing and
  grouping alternatives, but is not a formula for an exact number of menu
  items. NN/g cautions against rigid “three clicks” or “seven choices” rules:
  evaluate breadth, depth, naming, wayfinding, and users’ tasks together
  (Hick, 1952; Laubheimer, 2019).
- **Do not duplicate destinations.** Account activity and Audit logs once
  pointed to the same screen. Keep one navigation destination and retain
  account-scoped activity on the relevant account detail page. Redundant or
  irrelevant controls increase visual clutter and cognitive load (NN/g, 2013).
- **Use semantic tables for comparison and task-specific actions.** Search,
  compare, view/edit a row, and take action are distinct table tasks. Keep
  labeled row actions and filters on desktop; on small screens, convert rows
  to summary cards or expose the most important columns before optional
  details, rather than shrinking type (Laubheimer, 2022).
- **Accessibility is a test requirement, not a color palette claim.** WCAG 2.2
  requires that color not be the only carrier of information (1.4.1), keyboard
  focus be visible (2.4.7), focused components not be entirely hidden
  (2.4.11), and pointer targets meet 24 by 24 CSS px or an exception (2.5.8).
  Use text plus icon/shape for status and inspect focus, contrast, zoom,
  reflow, and hit areas. A WCAG criterion is not met merely because a screenshot
  looks polished (W3C, 2023).
- **Tie measurements to quality requirements.** ISO/IEC 25010:2023 supplies a
  product-quality reference model that can help teams define measurable quality
  requirements. It does not provide FixIt Jozi’s service targets or prove this
  installation conforms. Owners must state the requirement, source, window,
  owner, and acceptance target (ISO/IEC, 2023).
- **POPIA is a governance constraint, not a dashboard badge.** The Act addresses
  lawful processing, security safeguards, retention, and data-subject
  participation. The console should inventory processing and record approved
  policy/evidence, but the review cannot make a legal-compliance finding or
  choose retention periods without the responsible party’s policy and legal
  review (Republic of South Africa, 2013; Information Regulator, 2025).

### Research references (Harvard style)

- AWS (n.d.) *Using Amazon CloudWatch alarms*. Available at:
  <https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch_Alarms.html>
  (Accessed: 16 November 2026).
- Beyer, B., Jones, C., Petoff, J. and Murphy, N.R. (eds.) (2016) *Site
  Reliability Engineering: How Google Runs Production Systems*, “Monitoring
  Distributed Systems”. Available at:
  <https://sre.google/sre-book/monitoring-distributed-systems/> (Accessed: 16
  November 2026).
- Grafana Labs (n.d.) *Grafana dashboard best practices*. Available at:
  <https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/>
  (Accessed: 16 November 2026).
- Hick, W.E. (1952) ‘On the rate of gain of information’, *Quarterly Journal of
  Experimental Psychology*, 4(1), pp. 11–26. doi:
  <https://doi.org/10.1080/17470215208416600> (Accessed: 16 November 2026).
- Information Regulator South Africa (2025) *Annexure A: Security Safeguards
  Guidance*. Available at:
  <https://inforegulator.org.za/wp-content/uploads/2025/05/POPIA-document-gazz.pdf>
  (Accessed: 16 November 2026).
- ISO/IEC (2023) *ISO/IEC 25010:2023 Systems and software engineering — Product
  quality model*. Available at:
  <https://www.iso.org/standard/78176.html> (Accessed: 16 November 2026).
- Kent, K. and Souppaya, M. (2006) *Guide to Computer Security Log Management*.
  NIST SP 800-92. Available at:
  <https://csrc.nist.gov/pubs/sp/800/92/final> (Accessed: 16 November 2026).
- Laubheimer, P. (2019) ‘The 3-Click Rule for Navigation Is False’, Nielsen
  Norman Group. Available at:
  <https://www.nngroup.com/articles/3-click-rule/> (Accessed: 16 November
  2026).
- Laubheimer, P. (2022) ‘Data Tables: Four Major User Tasks’, Nielsen Norman
  Group. Available at:
  <https://www.nngroup.com/articles/data-tables/> (Accessed: 16 November
  2026).
- NIST (2025) *Security and Privacy Controls for Information Systems and
  Organizations*, SP 800-53, Release 5.2.0. Available at:
  <https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final> (Accessed: 16 November
  2026).
- NIST (n.d.) *Log Management*. Available at:
  <https://csrc.nist.gov/projects/log-management> (Accessed: 16 November 2026).
- Nielsen Norman Group (2013) ‘Minimize Cognitive Load to Maximize Usability’.
  Available at:
  <https://www.nngroup.com/articles/minimize-cognitive-load/> (Accessed: 16
  November 2026).
- OWASP Foundation (n.d.) *Logging Cheat Sheet*. Available at:
  <https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html>
  (Accessed: 16 November 2026).
- Republic of South Africa (2013) *Protection of Personal Information Act 4 of
  2013*. Available at:
  <https://www.gov.za/documents/protection-personal-information-act> (Accessed:
  16 November 2026).
- W3C (2023) *Web Content Accessibility Guidelines (WCAG) 2.2*. Available at:
  <https://www.w3.org/TR/WCAG22/> (Accessed: 16 November 2026).

Visual reference policy: the links above are for documented interaction
patterns and standards. No third-party screenshots, layouts, icons, or text are
copied into this review or its wireframes.

## 3. Recommended information architecture

**Recommendation: grouped side navigation on desktop, drawer on narrow mobile.**
At desktop, it keeps the five work areas visible without forcing 12–15 peer tabs
into one row. The group headings reflect the administrator’s mental model:
current state, people, organization, technical/security operations, and
configuration. At 320 px, a labeled drawer is the practical way to retain the
same hierarchy without horizontal scrolling. Keep the menu button at least 44
CSS px as a usability target (WCAG 2.2 AA’s minimum target criterion is 24 px
with exceptions, not 44 px). The drawer must expose names, preserve focus,
close on Escape, restore focus, and close after route selection.

| Section | Administrator’s question | First 3–5 elements, in priority order | Data source | Update/freshness | Who can see it | Priority |
| --- | --- | --- | --- | --- | --- | --- |
| **Overview** | Is the platform working, and what needs action? | 1. Overall visibility state and last-updated time. 2. Degraded/unknown signals with direct links. 3. User-impacting open incidents. 4. Four or fewer key service signals. 5. Recent high-impact changes. | Health probes, telemetry, incident store, release/deploy records, audit event store. Currently only request-time DB/storage checks, account counts, failed login count, and two audit sources. | Show source timestamp and window per card; refresh interval comes from the chosen collector. No fabricated refresh promise. | Platform Administrator; read-only limited summary for on-call if approved. | **Must** |
| **Performance** | Is the service slow, failing, or nearing resource limits? | 1. Request rate. 2. Error ratio. 3. p50/p95 latency by route class. 4. Saturation/capacity. 5. Dependency breakdown/drill-down. | APM/metrics instrumented in app and infrastructure; API/server/database/storage telemetry. No current provider. | Collector cadence and time range shown on screen; initial proposal 1–5 minute rollup, validated against provider cost and incident needs. | Platform Administrator; sanitized aggregate view only for others if authorized. | **Must** after data source is selected |
| **Accounts & roles** | Who can access the platform, and what can they do? | 1. Search and active/inactive state. 2. Four distinct roles and count by role. 3. Recent access/role changes. 4. Invite/create, suspend, reset, and revoke sessions. 5. Separate audited Platform Administrator grant/revoke. | User, team membership, explicit PlatformAdministrator marker, sessions, PlatformAdministratorAudit and TeamAudit. Resident records are phone-based; do not expose phone numbers in directory by default. | Current state on load; access events near-real-time from durable audit source. | Platform Administrator; account-specific self-service for account holder. COJ admin has only own operational duties. | **Must** |
| **Audit trail** | Who changed what, when, and did it succeed? | 1. Searchable event table (time, actor, action, subject class, outcome). 2. Filters by time/action/actor class. 3. Event detail with safe context. 4. Export within approved scope. 5. Retention/integrity/forwarding status. | Append-oriented allow-listed audit schema; application/admin events; protected central log store. Current sources are PlatformAdministratorAudit and TeamAudit only. | Event on write; table shows event time and ingestion lag. | Platform Administrator; separate restricted security/auditor access if approved. | **Must** |
| **Security events** | Is access under attack or are controls failing? | 1. Failed login and lock/rate-limit trends. 2. Authentication/provider failures. 3. Admin privilege changes. 4. CSRF/auth/session anomaly summaries. 5. Safe investigation links and response owner. | Auth/rate-limit events, identity provider/SMS receipts, audit trail, security alert store. Current data is aggregate team-login attempts and OTP challenge count. | Near-real-time where source supports; show event window and delay. | Platform Administrator / designated security operator only. | **Must** |
| **Backup & recovery** | Can we recover, and how recently was recovery proven? | 1. Last successful backup and age. 2. Covered database/media components. 3. Approved RPO/RTO. 4. Last restore drill result. 5. Recovery runbook and owner. | Backup provider metadata and signed restore-drill records. Nothing is configured today. | On backup/restore event; freshness age calculated from provider timestamps. | Platform Administrator and approved continuity owner. | **Must** |
| **Requirements & compliance** | Which approved requirements are met, at risk, or unmeasured? | 1. Requirement ID/owner. 2. Target and measurement window. 3. Source and last evaluation. 4. Result or Unknown. 5. Evidence and review date. | Approved NFR register and links to instrumentation/tests/evidence. Current catalogue has no approved entries. | On evidence update or evaluation schedule, defined by each requirement owner. | Platform Administrator and requirement owners; summary for authorized reviewers. | **Must** |
| **Data governance & POPIA** | What personal data is held, why, where, and for how long? | 1. Data-class inventory and purpose. 2. System/storage/recipient map. 3. Approved retention schedule and disposal evidence. 4. Data-subject request process/status. 5. Access and incident safeguards. | Model/schema inventory, approved privacy notices/records, retention schedule, requests/incident evidence. No retention policy or request workflow is evidenced. | On data-flow/purpose change; retention review cadence set by the accountable information officer. | Platform Administrator and Information Officer / authorized privacy role. | **Must**; policy owner must approve content |
| **Configuration & release** | What version/configuration is running, and what changed? | 1. Release/build identifier. 2. Deployment time and environment. 3. Config drift for allow-listed nonsecret settings. 4. Migration/release history. 5. Rollback/runbook link. | Build/deploy pipeline and sanitized configuration inventory. Current page exposes a few allow-listed runtime settings only. | On deployment/config change; no secrets in UI. | Platform Administrator; deployment owner. | **Should** |
| **Notifications & SMS delivery** | Are sign-in/report notifications being delivered? | 1. Provider availability. 2. Accepted/delivered/failed counts. 3. Retry/backlog state. 4. Provider error category. 5. Time-window and ownership. | SMS provider delivery webhooks/receipts and internal send attempts. Current Twilio/console delivery path has no visible delivery-receipt dashboard. | Provider callback/queue event; show last receipt and data lag. | Platform Administrator / notification operator. No phone-number rows. | **Should** |
| **Storage & media** | Can users upload/read media, and is storage approaching limits? | 1. Storage response. 2. Used vs quota if provider supplies both. 3. Upload failures/size bands. 4. Media processing backlog. 5. Retention/deletion jobs. | Storage provider metrics, upload outcome counters, media task monitor. Current health page checks only backend response. | Provider cadence; display timestamp and quota source. | Platform Administrator; no media content preview by default. | **Should** |
| **Jobs & queues** | Are background tasks running and keeping up? | 1. Queue depth/oldest item. 2. Success/failure/retry counts. 3. Worker heartbeat. 4. Stuck-task list with safe identifiers. 5. Runbook/action. | Queue broker/job runner instrumentation. No background-job monitor is configured. | Near-real-time/queue-native; threshold must be based on observed processing time. | Platform Administrator/on-call. | **Should** if asynchronous processing is deployed |
| **Incidents & changes** | What is being worked on, who owns it, and what changed? | 1. Current incident/impact. 2. Owner and next update. 3. Related release/change. 4. Timeline and mitigation. 5. Post-incident follow-up. | Existing incident/change system or a deliberately lightweight internal register. None is connected. | Event-driven, with explicit last-update time. | Platform Administrator and named incident responders. | **Should** |
| **Capacity & cost** | Is the deployment approaching a hard limit or unplanned spend? | 1. DB/media capacity and growth. 2. Compute/memory constraints. 3. Provider spend trend if available. 4. Forecast assumptions. 5. Quota owner/action. | Hosting/database/storage billing and capacity APIs. No provider/plan is evidenced. | Daily or provider cadence; never extrapolate without a labeled model. | Platform Administrator and budget owner. | **Could** for small team until hosting is known |

### Overview first screen

Recommended hierarchy:

```text
FixIt Jozi / Overview              [Environment] [Last updated: source time]

PLATFORM VISIBILITY: PARTIAL        2 sources missing · 1 source unmeasured

[Availability: UNKNOWN] [Errors: UNKNOWN] [Latency: UNKNOWN] [Backups: UNKNOWN]
  source needed           no feed          no target        no provider

NEEDS ACTION
1. Connect error/latency telemetry        → Performance
2. Configure and prove a restore          → Backup & recovery
3. Assign owners to NFR targets           → Requirements

RECENT HIGH-IMPACT CHANGES
time · actor · role/config action · outcome                 → Audit trail
```

The first row must not say “Healthy” because a database query passed if the
other required signals are unknown. Every card includes label, text status,
source, observation window, and a drill-down. Empty state says monitoring is
not configured and names the missing source; error state identifies the source
failure and retry/owner if available. It must never silently convert missing
data to zero or green.

## 4. Visuals catalogue

Shared state rules for every visual:

- **Healthy:** fresh measurement and within an owner-approved, validated target.
- **Degraded:** fresh measurement outside an approved target or an observed
  check failure.
- **Unknown:** no provider, stale measurement, missing target, or unavailable
  evidence. Unknown is not zero and is not healthy.
- Use a text label plus icon/shape. Use `--sa-green`, `--sa-warning`,
  `--sa-danger`, `--sa-muted`, and `--sa-blue` as supporting cues only. Include
  accessible names and an equivalent table/text summary. Check each color pair
  under WCAG contrast criteria before release.
- Thresholds below are **not current values**. No numeric target is proposed
  without an owner, baseline, measurement window, and acceptance test.

| Metric | Question answered | Recommended visual | Why this type | Threshold and basis | Text/table equivalent | Color token and non-color cue | Privacy check |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Availability / uptime | Could a normal user reach the service over this window? | Status card plus time-series availability and probe history | Shows current state and trend; probe needs end-to-end public path, not `SELECT 1`. | No threshold until an owner approves an availability objective and probe/test. | Probe time, result, latency, evaluation window, source. | `--sa-green`/warning/danger + “Available/Degraded/Unknown” and check icon. | No user identifier, query, or report reference. |
| Response latency p50/p95 | How fast are typical and slow requests? | Line chart or latency histogram by route class | Tail percentiles reveal slow requests hidden by mean. | Target validated by representative load test and agreed user impact; otherwise no band. | Route class, p50, p95, sample count, window, freshness. | Warning/danger token + text and percentile labels. | Aggregate route templates; strip path IDs, query strings, phones, bodies. |
| Request volume | Is demand changing? | Line chart with count/rate and prior comparable window | Time trend answers change; avoid a decorative gauge. | No healthy threshold; alert only against an owned capacity model/baseline. | Requests per interval and source/window. | Neutral blue; anomalies have text annotations. | Aggregate route template/status class; no IP or user ID. |
| Error rate | Are requests failing more often? | Line chart with error ratio and count; table by route/status family | Rate plus denominator avoids treating one event like a sustained outage. | Engineering target to be validated by testing and approved service goal. | Numerator, denominator, route class, status family, window. | `--sa-danger` only for approved breach + “Above target”. | No response body, report reference, token, or personal data. |
| OTP/SMS delivery success | Are challenges/notifications reaching provider/user? | Stacked time series by accepted/delivered/failed/unknown | Distinguishes provider acceptance from delivery receipt. | No threshold until provider receipts exist and delivery objective is approved. | Counts by outcome, provider, window and callback lag. | Text state + icon; unknown delivery receipt distinct from failure. | No phone number, OTP value/hash, message body, or auth token. |
| Database/storage size | Is a hard capacity limit approaching? | Used/free horizontal bar and growth line, only with a known quota | Capacity needs numerator and denominator; no percentage without quota. | Owner/provider quota plus tested alert runway. No arbitrary “80%” default. | Used, available, quota, timestamp, source. | Warning/danger + percentage and explicit “quota unknown”. | No DB rows, filenames, media preview, connection string. |
| Backup freshness | Can the operator restore a recent copy? | Status card + timeline of completed backups and restore drills | Freshness and verified restore are separate signals. | Use approved RPO/RTO and successful restore evidence, not a made-up age. | Last success, covered components, size band if safe, drill outcome. | Text “Fresh/Over target/Unknown” with clock/check/warning icon. | No backup contents or resident records in dashboard. |
| Failed sign-ins / rate-limit hits | Are authentication controls seeing abnormal pressure? | Small trend plus sortable event-category table | Trend highlights spikes; a table supports investigation without identity exposure. | Baseline and response policy approved by security owner; no arbitrary lockout cut-off in dashboard. | Counts by time, role class, result, control; current system only supports aggregate attempt count. | Text “Review”/“No feed” plus warning/shield icon. | No raw IP, identity hash, phone, username list, password, OTP or token. |
| Active accounts by role | How many accounts are enabled in each role? | Stacked horizontal bar plus accessible table | Compares role totals without a pie or ambiguous slice labels. | No healthy target; list definition and timestamp. | Role, active/inactive count, source and date. | Neutral colors with direct role/status labels. | Aggregate only; no phone/email/individual rows on overview. |
| Account changes over time | Are role/access changes occurring unusually? | Bar/line by event type; table for actor/subject/action | Time series shows volume, table provides reviewable event detail. | Alert basis set from access policy/baseline; not every change is inherently bad. | Event type/count/window plus audit row. | Text names action; color only supplements action type. | Redact secrets and personal fields; actor/subject access controlled. |
| Audit events by type | What administrative changes are recorded? | Filterable, paginated semantic table; optional stacked bar summary | Tables support find/compare/inspect/action; aggregate chart is secondary. | No count threshold; monitor missing event ingestion/retention against policy. | When, actor class, action, object class, outcome, event ID. | Status text and icons; preserve sortable textual values. | Allow-listed schema; no request body, token, raw IP, phone, file content. |
| Retention status | Are records disposed only under approved rules? | Table by data class, policy, owner, retention rule, last evidence | Rules differ by data class and must be auditable. | Policy-defined; never invent a universal duration. | Data class, purpose, source, approved schedule, review date, evidence. | Text: “Approved/Review due/No policy”. | No sample values; expose only inventory and policy metadata. |
| NFR target vs measured | Is each requirement met based on real evidence? | Table with target, measured value, source, window, status, owner | Requirements vary; rowwise evidence avoids a single false compliance score. | Approved catalogue only; target owned and testable. | Requirement ID, target, measure, source, timestamp, outcome, evidence. | Text result plus icon; Unknown when target/evidence absent. | Avoid personal/report data in evidence links. |
| Job queue depth/age | Are asynchronous jobs stuck or delayed? | Line for depth/oldest age + table of safe task classes | Shows backlog and actionable classes without payload inspection. | Based on measured service time and expected workload; validate by test. | Queue name, count, oldest age, worker heartbeat. | Text state, queue icon, warning label. | No payload/body; opaque task ID only if needed and protected. |
| Capacity and cost | Is growth likely to exceed a limit or budget? | Resource trend and table by service/period | Trends and comparable costs are clearer than gauges. | Provider quotas/budget owner and labeled forecast model; no invented spend target. | Usage, billing period, limit, estimate method, source time. | Explicit “at/within limit” and neutral/alert cues. | No credentials, invoices, or sensitive account identifiers. |

## 5. Current-versus-recommended gap analysis

Effort estimates assume the current Django app and a small team: **S** = a few
days, **M** = about one or two focused weeks, **L** = multiple weeks or an
external owner/provider. They are planning estimates, not commitments. “Additive”
means compatible with the protected routes, models, API v1, shared shell,
permissions, JWT/CSRF, and offline logic; new telemetry may still require a
reviewed new model, service, or deployment configuration.

| Page/section | What exists (screenshot/evidence) | Gap and severity | Principle/standard | Proposed fix | Additive? | Effort |
| --- | --- | --- | --- | --- | --- | --- |
| Overview | `overview-desktop-light-populated.png` | Account counts dominate; database-only “Healthy” may be misread as platform healthy. **High** | Question-led dashboard; recognition; ISO product quality measurement | Label “partial visibility”; signal freshness/source; prioritize actual outages/unknowns; drill into supporting pages. | Yes; summary only, no role change. | M |
| Health | `health-desktop-light-populated.png` | Point-in-time DB/storage checks lack timestamp history. **High** | SRE golden signals; ISO reliability/performance efficiency | Keep checks but label “checked during this request”; add telemetry only via selected provider and measured source timestamp. | Yes | M–L |
| Performance | `performance-desktop-light-populated.png` | No provider or graph; users can’t diagnose latency/traffic/errors/saturation. **High** | SRE four golden signals; Grafana question-led drilldown | Select instrumentation/provider; define route templates, histograms, privacy filters, sample/retention, first dashboard. | Yes, but external provider/config decision required. | L |
| Application errors | `application-errors-desktop-light-populated.png` | No central error store, occurrence trend, or searchable safe event list. **High** | OWASP logging and NIST log management | Adopt allow-listed sanitized error schema; centralized store and access policy; provide safe error category, count, time, trace correlation without request body. | Yes, with security/privacy review. | L |
| Accounts & roles | `accounts-desktop-light-populated.png`; `account-create-desktop-light-populated.png` | Good staff governance; resident lifecycle is read-only; role presets may imply separate editor. **Medium** | Table tasks; least privilege; plain-language wayfinding | Clarify filter names and scope; decide resident-account correction/deactivation/request process; keep platform grant on controlled path. | Yes, after policy decision. | M |
| Account details | `account-detail-desktop-light-populated.png` | Long stacked page places role change, password reset, and activity below the fold. **Medium** | Progressive disclosure; error prevention; Hick choice/action cost | Use a short account summary with anchored sections or separate tabs only where content is substantial; retain confirmation at action. | Yes | M |
| Audit trail | `audit-desktop-light-populated.png` | Limited event coverage; capped TeamAudit table; no search, retention, or integrity signal. **High** | OWASP, NIST AU family, POPIA security safeguards | Define event taxonomy/retention/owners; add filters/pagination across sources; protect storage; report ingestion health. | Yes, with new additive audit plumbing. | L |
| Security events | `security-desktop-light-populated.png` | 24-hour counters cannot investigate alerts/rate limits/provider failures. **High** | OWASP logging; NIST audit accountability | Instrument event categories/outcomes; aggregate, redact, and link to policy; never show raw IP/phone/token. | Yes, with schema/security review. | M–L |
| Backup and recovery | `recovery-desktop-light-populated.png` | No provider, metadata, RPO/RTO, or drill. **High** | ISO reliability; NIST contingency controls | Select owner/provider; capture backup evidence and restore drills; publish approved RPO/RTO only after tests. | Yes, requires provider/process. | L |
| Requirements/compliance | `compliance-desktop-light-populated.png` | Empty catalogue means no evaluation can occur. **High** | ISO/IEC 25010 measurement; requirements traceability | Approve NFR IDs, target, source, window, owner, test evidence, review cadence. Do not report a composite score until then. | Yes | M |
| Data governance/POPIA | no dedicated route; `/platform/compliance/` is not a data inventory | No data map, retention schedule, request workflow, disposal evidence. **High** | POPIA purpose/retention/security/data-subject participation | Information Officer approves inventory and process; show policy/evidence status, not a legal pass/fail badge. | Yes, after accountable-owner approval. | L |
| Configuration/release | `configuration-desktop-light-populated.png` | Runtime allowlist lacks deployed version history, deployment outcome, drift, rollback. **Medium** | SRE change/incident learning; ISO maintainability | Import release/deploy metadata, show safe allowlisted config, link runbook; never reveal secret settings. | Yes | M |
| Notifications/SMS | `security-desktop-light-populated.png` only counts OTP challenges | No delivery receipt success/failure or queue state. **Medium** | Source-backed metrics; OWASP data minimization | If provider receipts are available, aggregate by outcome and time; no recipient-level table or message body. | Yes, provider dependent. | M |
| Storage/media | `health-desktop-light-populated.png` | Storage check only proves a backend responded; no quota, media failure, or processing backlog. **Medium** | SRE saturation; ISO reliability | Add provider-backed size/quota and upload outcome counters; label capacity unknown until quota exists. | Yes, provider dependent. | M |
| Jobs/queues | `health-desktop-light-populated.png` | “Unknown” and no worker/queue evidence. **Medium** | SRE saturation and queue health | Add heartbeat, depth, oldest age, retries from actual job runner; link runbook. | Yes, only if async jobs exist. | M |
| Incidents/changes | `audit-desktop-light-populated.png` | Audit entries are not incident records; no owner, impact, mitigation, or postmortem. **Medium** | SRE incident response and change visibility | Link a chosen incident/change system or create a minimal internal record after ownership is decided. | Yes | M–L |
| Capacity/cost | no capacity/cost source in current console | Hosting plan, quota, costs, and growth are unknown. **Low now / High if hard limits are near** | SRE saturation; ISO performance efficiency | Confirm hosting/provider; only show usage against actual quotas and cost-period data. | Yes, provider dependent. | M |
| Governance route | `governance-desktop-light-missing.png`; `platformadmin/urls.py` | Requested landing page absent. **Low** | Information scent; avoid duplicating pages | Add a short governance landing page only if owners need one; link account/role policy, audit, retention and ownership without duplicating forms. | Yes, new `/platform/governance/` route. | S |
| Loading/error/denial | `*-loading.png`, `*-error.png`, `*-permission-denied.png` | No app-specific loading/monitoring failure states; denial screenshot is privacy-sanitized capture. **Medium** | WCAG status/focus; resilience and error prevention | Add concise retry/owner/freshness states only to real operations; keep authentication denial generic and non-disclosing. | Yes | S–M |
| Mobile tables and controls | `*-mobile-320-*.png`; capture index | Narrow tables need horizontal scroll; screenshot is not a focus/target-size test. **Medium** | WCAG 2.2 1.4.1, 2.4.7, 2.4.11, 2.5.8; table tasks | Use mobile row cards or prioritized columns; manually inspect 24 px criterion, focus, zoom, and accessible names. | Yes | M |

### Prioritized quick wins

1. **Rename the Overview health claim** to the narrow signal it measures (for
   example “Database check”) and add a “Partial visibility” note while other
   signals are unavailable.
2. **Put source and freshness on every status**; never let “Unknown” look like
   zero or green.
3. **Give Accounts filters explicit labels** and provide a mobile row summary
   with role, status, and the primary action before optional columns.
4. **Add owners and links to unavailable states** once the team identifies who
   configures performance, errors, backup, and NFR sources.
5. **Decide data governance ownership and policies before building destructive
   request controls.**

## 6. Sliced improvement plan

| Slice | Outcome | Main work | Acceptance evidence | Estimate / dependency |
| --- | --- | --- | --- | --- |
| 0 — Approvals and ownership | Console’s target/owner inventory is agreed. | Name Platform owner, Information Officer/privacy owner, security/on-call contact, backup owner, release owner; approve NFR/RPO/RTO/retention decisions. | Signed decision table; no numeric UI target without source and owner. | S; decisions below. |
| 1 — Honest status and navigation polish | Overview distinguishes partial visibility from health; directory and mobile navigation guide users clearly. | Rename narrow health indicator; add source/freshness; refine directory mobile rows; label filter presets; complete keyboard/focus/contrast pass. | Review screenshots at all four widths and themes; manual keyboard/zoom review; no color-only statuses. | S–M; additive UI. |
| 2 — Requirements and data inventory | Owners can review approved NFR and privacy/data inventory without false compliance claims. | Populate NFR catalogue from approved register; inventory data classes, purposes, stores, recipients, retention owner; show unknowns. | Each displayed requirement has ID, owner, target, method, window, evidence; Information Officer signs inventory. | M; policy input required. |
| 3 — Minimal observability | Team can detect real service latency/errors/traffic/saturation. | Select small-team-compatible metrics provider; instrument route templates and dependency probes; aggregate/redact; define alerts after baseline/load tests. | Synthetic load/error tests; no PII/token in telemetry; p50/p95 and rate denominators verified. | L; provider/hosting decision. |
| 4 — Audit/security operations | Admin changes and security events are searchable and retained safely. | Event taxonomy; append/forward storage; search, filters, safe correlation; retention and access control; rate-limit/provider events. | OWASP-style event checklist and privacy review; event ingestion failure behavior verified; unauthorized access denied. | L; security owner and storage. |
| 5 — Recovery and incident operations | Recovery claims are backed by restore evidence and responders know next steps. | Backup source, protected metadata, runbook, restore drill, incident/change log and notification delivery telemetry. | Timed restore exercise; actual RPO/RTO evidence; alerts route to named owner. | L; provider/continuity owner. |
| 6 — Capacity and steady-state review | Dashboard remains useful and affordable for a small team. | Provider quota/cost integration only where available; review alert noise, dashboard use, retention and stale panels. | Monthly review record and sourced limits; retire unused panels. | S–M ongoing. |

## 7. Low-fidelity draw.io wireframes

These six files are original wireframes, not screenshots. Values are explicitly
placeholder labels. Open in diagrams.net / draw.io.

- [Overview — desktop](wireframes/platform/overview-desktop.drawio)
- [Overview — 375 px](wireframes/platform/overview-mobile-375.drawio)
- [Accounts — desktop](wireframes/platform/accounts-desktop.drawio)
- [Accounts — 375 px](wireframes/platform/accounts-mobile-375.drawio)
- [Performance drill-down — desktop](wireframes/platform/performance-desktop.drawio)
- [Performance drill-down — 375 px](wireframes/platform/performance-mobile-375.drawio)

## 8. Decisions requested before implementation

1. **Navigation:** approve grouped side navigation as the standard for desktop,
   with a labeled mobile drawer at 320/375 px; keep the Governance landing route
   out unless its ownership purpose is approved.
2. **Service objectives:** name an owner and approve availability, latency,
   error, delivery, and queue targets plus windows. Until then, status remains
   Unknown.
3. **Monitoring provider:** select a low-overhead source for request metrics,
   application errors, database/storage capacity, and uptime; approve what data
   may leave the deployment.
4. **Backups:** specify the backup provider, included database/media stores,
   RPO/RTO, backup retention, restore owner, and restore-test interval.
5. **POPIA/data governance:** identify the responsible Information Officer,
   data inventory owner, approved retention schedule, data-subject request
   process, and deletion/records exceptions before adding fulfillment actions.
6. **Security/audit:** approve event taxonomy, retention period, integrity
   control, reviewers, escalation thresholds, and whether access is needed by a
   separate auditor role.
7. **Accounts:** decide if Platform Administrators need a resident-account
   lifecycle workflow or whether residents remain self-service/phone based;
   define who can recover resident access.
8. **Notifications/SMS:** confirm provider and whether delivery receipts are
   available; do not show delivery success without a receipt source.
9. **Incidents and changes:** choose an existing incident/change record source
   or approve a small internal register and its owner.
10. **NFR catalogue:** provide requirement IDs, targets, windows, test methods,
    owners, evidence locations, and review cadence. No compliance score can be
    calculated before this exists.

**Approval boundary:** This review, capture script, screenshots, and wireframes
do not alter application behavior. The first implementation change should be a
separate approved slice after decisions 1–10 are resolved or explicitly deferred.
