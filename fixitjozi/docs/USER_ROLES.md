# FixIt Jozi application roles

FixIt Jozi has four distinct application roles. Residents describe issues; COJ Administrators coordinate service-delivery work; Workers act on assigned reports; System Administrators govern user accounts and organisational structure.

Team accounts use `/accounts/team/login/`. Resident accounts use phone OTP sign-in.

| Role | Workspace and responsibilities |
| --- | --- |
| Resident | Report an issue, track owned reports, support public reports, and confirm or reopen a repair. Cannot assess priority, allocate work, post staff updates, or manage accounts. |
| COJ Administrator | `/administration/`: view/filter reports, assess priority, allocate reports to existing departments/teams/workers, update status, review field evidence, use service analytics and assets, and view read-only department/team/worker directories. Cannot create or change accounts, permanent team memberships, departments, teams, roles or permissions. |
| Worker | `/worker/`: see assigned reports, post progress, and submit repair evidence. Cannot change priority, reassign work, manage users or team membership, or update another worker’s report. |
| System Administrator | `/platform/`: create/edit/deactivate staff accounts, reset passwords, assign/revoke COJ Administrator and Worker roles, manage departments/teams/worker expertise, and review account/security/system audit information. Does not receive report-dispatch authority from System Administrator membership. |

The COJ Administrator’s report allocation changes one report’s assignment. The System Administrator’s team-membership controls change a worker’s permanent organisational membership. Those are separate operations with separate pages and permission checks.

## System Administrator provisioning

Existing Django superusers retain their existing COJ operational behavior and native `/admin/` access, but superuser status alone does not grant System Administrator access. Sensitive account and team models in Django admin are restricted to an explicitly marked System Administrator. Application account and team changes use the governed `/platform/` screens.

To create a separate initial System Administrator account from `fixitjozi/`, an active Django superuser can run:

```powershell
python manage.py provision_system_admin create system-operator --actor existing-superuser --bootstrap
```

The command prompts for the actor password and the new account password twice without echoing them. It creates a non-staff, non-superuser account, grants explicit System Administrator membership, and records an audit event. Later grants and revocations require an active System Administrator actor and are also prompted for that actor’s password. The last active System Administrator cannot be revoked. The older `provision_platform_admin` command name remains a compatibility alias.

A System Administrator account is not automatically a COJ Administrator or Worker. A COJ Administrator’s report queue does not provide account creation, password reset, department editing or team-membership mutation. Both portals have direct-route and API permission checks; hiding a navigation item is not the authorization boundary.

System health reports only measurements available to this installation. Uptime, application error monitoring, API latency, backups and external dependencies show unavailable/unknown states when no real monitor is configured. No synthetic measurements are presented.
## Priority ownership

Residents explain the issue, its effects and hazards; they do not choose Low,
Medium or High. New reports show **Awaiting assessment**. Administrators assess
priority in **Report queue** or the report's staff update form and add a public
reason. Low is routine maintenance, Medium is disruption, and High is a serious
hazard. Assessment does not imply a municipal response-time guarantee.

The current priority, administrator and assessment date are stored on the report;
each assessed value is retained in update history. Public tracking shows the
priority and assessment date without exposing staff account identities. Workers
and residents can read the assessment but cannot change it through a form or API.
Older open reports without an administrator assessment return to the assessment
queue; their previous priority is preserved in history. Completed historical
reports keep their original value.

See the [ERD](ERD.md) for relationships and [iteration history](ITERATIONS.md) for
schema changes and validation.

## Community verification and repair workspace

Community verification adds a separate action for residents other than the
reporter to record a recent still-here observation. Administrators can review
observations made after a repair through their queue filter. Workers can see
observations but cannot submit them or reopen completed work. `/worker/` now has
search and an assigned-job map, while `/worker/reports/{reference}/` provides a
dedicated job view. It is restricted to the currently assigned worker; progress
and repair submissions recheck the assignment. See [COMMUNITY_AND_REPAIRS.md](COMMUNITY_AND_REPAIRS.md).

## Local accounts already created

`manage.py setup_team` created these development accounts in this checkout:

- `fixit-admin` — COJ Administrator, including existing Django superuser access for local setup. It has no System Administrator membership unless separately provisioned.
- `fixit-worker` — Worker, initially assigned to the roads team.

Generated initial passwords are in the ignored `test-results/team-accounts.txt` file at the repository root. Do not paste those values into source, documentation or chat. Each account must change its initial password at first sign-in.

Open `http://127.0.0.1:8000/accounts/team/login/` to sign in as the COJ Administrator or Worker. For a separate System Administrator, use the audited `provision_system_admin create ... --bootstrap` command described above. System Administrators create additional COJ Administrator/Worker accounts from **Users & roles** in `/platform/`; COJ Administrators allocate reports but cannot create or change those accounts.

Running `setup_team` again preserves existing accounts and passwords and does not reassign reports. It refuses to run with `DEBUG=False`. For a new production installation, bootstrap the System Administrator through the controlled provisioning command, then create ordinary staff accounts through `/platform/`. The application does not email credentials.
## Account lifecycle

System Administrators create staff accounts with Django password validation. New team accounts and administrator password resets require the account holder to change the initial password before using pages or APIs. The first-password guard applies to direct URLs as well as navigation. Changing a password ends existing JWT sessions and returns to team sign-in.

Role and active-state changes revoke existing JWT sessions. Workers cannot alter their own role through request fields. System Administrators cannot deactivate or change their own identity through the account form. Django superuser accounts are protected from web account edits and require the documented recovery process. Account creation, edits and password changes/resets produce an administrator-visible audit record without password contents.

Deactivating an account blocks sign-in; existing assignments remain visible in the administrator queue and should be reassigned to an active worker. Completing a worker repair does not create resident confirmation. A resident reopening an unsuccessful repair returns it to the assigned worker's open jobs.

Team sign-in limits failed attempts per username and IP over fifteen minutes. Cookie-authenticated writes keep CSRF protection. Team JWT logins cannot fall back to the Django session after token revocation. The existing native Django administrator sign-in remains available; deployment should also rate-limit administrative routes at the hosting layer.

`TeamMember` stores role, team and the initial-password flag. `TeamAudit` stores account events. `TeamLoginAttempt` stores hashed identifiers for sign-in throttling. Existing Django superusers retain report-operational and native `/admin/` access for compatibility, but account, team, audit and security models are hidden there unless explicit System Administrator membership is active. Worker accounts have `is_staff=False`. Operational account changes go through `/platform/`.

The new team screens currently use English; resident translation coverage remains documented in [CONTROLS_AND_LANGUAGES.md](CONTROLS_AND_LANGUAGES.md).

## Verification

```powershell
..\.venv\Scripts\python.exe manage.py test
..\.venv\Scripts\python.exe tools\team_smoke.py
```

The role browser check creates isolated accounts, assigns a job, requires a first password change, signs in with JWT, records a repair and checks deactivation. It also checks desktop, tablet, 375px and 320px layouts. It uses temporary database/media directories and never reads or resets the real development passwords. The resident browser workflow and production smoke check remain separate checks.

## Portal code ownership

Role screens now live in separate `residents`, `administration` and `workers` Django apps. Shared sign-in lives in `accounts`; shared domain models and report services remain in `core`. This is one project and database. Older role URLs remain compatible. See [ARCHITECTURE.md](ARCHITECTURE.md).

## Administrator analytics and assets

Administrators can read `/administration/analytics/`, register/edit/retire civic
assets at `/administration/assets/`, and download/print QR labels. Residents and
workers cannot manage registry records or read administrator metrics. Asset
information pages are public and reveal identity/location, not staff account
metadata. Residents use the existing OTP and explicit reporting flow to submit
against an asset. Workers see the saved asset label on their assigned job.
See [ANALYTICS_AND_ASSETS.md](ANALYTICS_AND_ASSETS.md) for metric definitions and
the scan-to-report flow.
