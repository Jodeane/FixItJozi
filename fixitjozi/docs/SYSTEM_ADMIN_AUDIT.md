# System Administrator workspace — implementation and UI audit

**Audit date:** 15 November 2026  
**Implementation reviewed:** iteration 014, System Administrator workspace redesign  
**Scope:** the `/platform/` workspace, its role boundaries, navigation, governance
flows, visible system/security status, and the browser validation recorded for
the implementation. This is a repository and browser-smoke audit, not a
production deployment or independent penetration test.

## Executive summary

The System Administrator workspace is now organized around five top-level
areas: **Overview**, **People & Access**, **Organisation**, **System & Security**,
and **Settings**. The interface uses a persistent desktop sidebar, a compact
collapsed mode, and a keyboard-operable mobile drawer. Account and organisation
changes use focused pages instead of combining directory browsing and editing
in one large form.

The central permission boundary is explicit: a Django superuser or staff flag
does not, by itself, grant access to `/platform/`. Platform access requires an
active Platform Administrator membership. Conversely, that membership alone
does not grant COJ report-processing permissions. Existing Django superusers
retain their established operational permissions and native Django admin
access.

The dashboard and technical pages report only checks the installation can
actually perform. Database connectivity and configured storage receive
read-only checks. Background-job monitoring, verified backups, external uptime,
performance instrumentation, and central error aggregation are clearly shown
as unknown, unavailable, or not configured.

## What the interface looks like

On a wide screen, a fixed left sidebar identifies **FixIt Jozi — System
Administration** and keeps the five main areas visible. The page itself has a
small breadcrumb bar, a clear page heading, and content arranged in cards or
labelled tables. The palette is light neutral gray with white panels, dark navy
text, blue actions, and restrained amber notices. A theme control supports the
dark appearance as well.

The Overview page starts with four compact KPI cards. Below them, a two-column
area puts **Needs attention** beside **Recent administrative activity**. Quick
links sit underneath. The page does not use decorative charts or invented
monitoring numbers.

```text
┌──────────────────────┬───────────────────────────────────────────────────────┐
│ FixIt Jozi           │ System Administration / Overview              Theme  │
│ System Administration├───────────────────────────────────────────────────────┤
│                      │ System Overview                                    │
│ Overview             │ [Active accounts] [Privileged] [Database] [Sign-ins]│
│ People & Access      │                                                       │
│ Organisation         │ [Needs attention          ] [Recent activity       ] │
│ System & Security    │                                                       │
│ Settings             │ [Manage people] [Manage organisation] [Security]     │
│                      │                                                       │
│ Signed-in identity   │                                                       │
│ Sign out             │                                                       │
└──────────────────────┴───────────────────────────────────────────────────────┘
```

On tablets the sidebar starts collapsed unless the user has saved a preference.
On mobile it becomes a drawer with a scrim. Opening the drawer moves focus into
it; Tab and Shift+Tab remain inside while it is open; Escape closes it and
returns focus to the menu button. Selecting a link closes the drawer. At narrow
widths, cards and forms stack, while wide tables remain contained in their
scroll region.

The signed-in identity and sign-out action remain at the bottom of the sidebar.
The redundant **Account & appearance** disclosure has been removed. Theme
selection remains in the top bar; password-change and Help & privacy links
remain in the site footer.

## Navigation and page inventory

| Main area | Destination | What is on the page |
| --- | --- | --- |
| Overview | `/platform/` | Up to four operationally grounded KPIs, needs-attention items, recent recorded activity, and quick links. |
| People & Access | `/platform/accounts/` | Searchable account directory with role, status, department, and team filters. “Staff accounts”, “Roles & permissions”, and inactive accounts are directory filter links. |
| People & Access | `/platform/accounts/create/` | Focused team-account creation form. Platform Administrator membership is not assigned here. |
| People & Access | `/platform/accounts/<id>/` | Account details, operational role/team, account status, security actions, and recent activity. High-impact changes need explicit confirmation. |
| Organisation | `/platform/departments/` and detail/create routes | Department directory, handled categories, team and worker counts, open-report counts, status, and focused edit/create pages. |
| Organisation | `/platform/teams/` and detail/create routes | Team directory and focused team pages, with membership/expertise shown separately from report assignment. |
| Organisation | `/platform/memberships/` | Worker membership and expertise management. Moving a worker with open assignments requires confirmation; reports remain assigned to that worker. |
| Organisation | `/platform/geography/` | Configured or provisional geography and routing records. It does not assert that unsupplied boundaries are official. |
| Organisation | `/platform/follow-ups/` | Configurable internal follow-up targets. These are not municipal service-level promises. |
| System & Security | `/platform/health/` | Read-only database/storage checks and their limitations. The page contains only current health checks. |
| System & Security | `/platform/performance/` | Dedicated performance status. It says monitoring is not configured because no APM provider is connected. |
| System & Security | `/platform/application-errors/` | Dedicated application-error status. It says no searchable error feed is available because no aggregation service is configured. |
| System & Security | `/platform/security/` | Recent staff login and OTP challenge counts; this is an event summary, not a token or OTP viewer. |
| System & Security | `/platform/recovery/` | Backup and recovery configuration status, without claiming a backup exists when evidence/provider is absent. |
| System & Security | `/platform/audit/` | Paginated Platform Administrator grants/revocations plus recent account and organisation changes, with actor, affected account/area, action, and timestamp where available. Secret values are not intended for audit summaries. |
| Settings | `/platform/about/` | Environment, release/build metadata, database engine, and debug configuration with “not configured” fallbacks. |
| Settings | `/platform/compliance/` | Requirements catalogue status. The project has no approved NFR catalogue, so missing requirements are not represented as passed. |

## Role and permission boundary

| Identity | System Administrator workspace | COJ report operations | Native Django admin |
| --- | --- | --- | --- |
| Active account with explicit Platform Administrator membership | Yes | No permissions are added by this marker alone | No permissions are added by this marker alone |
| Django superuser without the explicit membership | No | Existing superuser operational access is retained | Existing access is retained |
| COJ Administrator without the explicit membership | No | Yes: operational report review, priority, status, assignment, and related workflows | As determined by its existing Django flags |
| Worker | No | Assigned-work actions only | No |
| Resident | No | No staff operations | No |

If one account independently has both the explicit Platform Administrator
membership and existing Django staff/superuser status, it has both sets of
access because of those separate assignments. The Platform Administrator
marker does not silently add or remove the other role.

All `/platform/` views check the explicit membership on the server. Directory
filters and hidden UI controls are not relied on as security boundaries.
System Administrator membership itself is granted or revoked through the
controlled provisioning command, which records the actor, affected account,
timestamp, and action. Account forms cannot grant that membership. COJ
Administrators cannot manage staff accounts, teams, memberships, or platform
settings through direct requests.

## Governance and data-safety review

- Account role/status changes and password resets have separate confirmation
  gates. Session revocation follows a successful reset.
- Department and team deactivation require confirmation. Existing records are
  retained; deactivation affects future routing.
- A worker move with open reports requires confirmation, and the report
  assignment remains attached to the same worker.
- Worker membership/expertise and report dispatch are separate operations.
- System Administrator access changes have their own grant/revocation audit
  model. Account and organisation changes use the existing team audit history.
- No model, migration, account, report, permission, or demonstration data was
  changed as part of the visual redesign (iteration 014). No credential,
  password, OTP, token, or database row value is included in this audit.

## Monitoring truthfulness and known limits

The health page performs a `SELECT 1` database connectivity check and asks the
configured file-storage backend to respond to a read-only existence check.
Those checks establish responsiveness for that request only. They do not
measure storage capacity, uptime, backup freshness, background-job completion,
API latency, resource use, or external provider health.

No background-job monitor, verified backup provider, uptime service,
performance instrumentation, or central error-event store is configured in
this checkout. Those items are explicitly reported as unknown, unavailable, or
not configured. The security page counts recent staff login attempts and OTP
challenge rows for its stated time window; it does not reveal OTP values or
authentication tokens.

Performance and Application errors are separate navigation destinations. Their
status cards no longer extend the System health page, which keeps that page
focused on health checks.

## Validation evidence

The implementation iteration recorded the following results:

- **Django tests:** 271 passed.
- **Django system check:** passed with no issues.
- **Migration drift:** `makemigrations --check --dry-run` found no changes.
- **ERD:** `export_erd --check` reported that the ERD matches the models.
- **Translations:** audit passed; non-English draft catalogues retain reported
  English fallbacks.
- **Platform browser smoke:** all System Administrator sections rendered at
  320, 375, 768, 1024, 1440, and 1920 px. Sidebar collapse, mobile keyboard
  behavior, light/dark appearance, and screenshots were checked.
- **Worker/resident workflow smoke:** account creation, first-login password
  change, assigned worker activity, resident confirmation, and administrator
  deactivation passed.
- **Whitespace check:** `git diff --check` passed. Git reported existing
  LF-to-CRLF conversion notices for `core/models.py` and
  `fixitjozi/settings.py`; these were not errors.

The browser-smoke screenshot artifacts are retained under
`../../test-results/system-admin-redesign/` (12 files, relative to this page).
They are test artifacts rather than records of real production accounts.

This documentation audit did not rerun the application test suite or change
application code. The validation figures above refer to iteration 014's actual
recorded run.
