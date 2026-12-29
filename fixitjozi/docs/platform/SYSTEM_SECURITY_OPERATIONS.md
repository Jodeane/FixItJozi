# System & Security operations

## Monitoring and error observations

`RequestObservationMiddleware` stores one privacy-limited measurement for each
eligible request while `PLATFORM_TELEMETRY_ENABLED` is enabled. It records a
named route, method, response status, elapsed milliseconds, and timestamp. It
does not store request paths, query strings, bodies, IP addresses, user IDs,
report references, phone numbers, or credentials. Health, performance, and
application-error pages are excluded to avoid measuring their own refreshes.

Performance views use stored samples for the selected 24-hour, 7-day, or
30-day window. Overall and per-route p50 use the median; p95 uses the nearest
rank. Error rate is measured 5xx responses divided by all recorded requests.
Charts include equivalent data tables. With no denominator, the page reports
Insufficient data rather than a zero error rate. Route summaries show route
names and never raw URLs.

Unexpected errors on `/platform/` return a generic response even when Django
debug mode is on. The error store contains route name, exception class, status,
timestamp, and a grouping fingerprint; it excludes exception messages, stack
traces, and request data. Normal 403 and 404 responses retain their status.

This is local synchronous database instrumentation. The deployment owner must
run the specified local load and endurance benchmarks before production use.
The project has not been given an approved retention period for these
observations, so the retention owner must set and review one before production
retention is considered complete. External uptime, background-job, and error
aggregation providers are not connected.

## Security and audit records

Security Events aggregates existing failed staff sign-in records, OTP challenge
states, and recorded authentication throttle or availability events. OTP
verification and delivery are separate: legacy challenge outcomes are marked
Unknown because the old boolean could not distinguish verification from
invalidation; message delivery remains Unknown without provider receipt data.
Security views never render OTP values, phone numbers, identity hashes, network
hashes, or request content.

Privileged account, organisation, recovery, privacy, incident, audit, and
release actions write allowlisted `PlatformAuditEvent` rows. Rejected or failed
privileged POST requests record a route identifier and outcome without copying
the submitted form. Historical sources remain visible with generic summaries.
Audit records have no ordinary edit or delete controls. They are
application-level append-oriented records, not cryptographically tamper-proof
and not forwarded to a separate audit service.

Resident phone-based account names are pseudonymised in directory, audit, and
export views. Resident names and account contact fields are not copied into
security metrics or platform audit summaries.

## Account and role changes

System Administrator access requires active explicit `PlatformAdministrator`
membership. Django staff and superuser flags alone do not grant platform
governance access. Platform Administrators do not receive COJ report triage,
dispatch, or repair authority.

Staff account changes remain server-authorised and CSRF-protected. Role or
active-state changes revoke the user's issued JWT sessions. Worker team and
department changes are audited separately from report assignments. Platform
membership grants and revocations use the interactive provisioning command;
the last active System Administrator cannot be removed.

## Incidents and recovery

The incident register accepts human assessments only. Each entry needs an
opaque evidence reference; a Confirmed classification also needs explicit
confirmation. Authentication events and missing monitoring providers do not
create incidents automatically. Automated detection and an externally managed
incident workflow are not configured.

Recovery entries distinguish backup activity from restore tests. Operators can
record evidence, but a different administrator must review it before the
console labels it verified. Readiness requires reviewed database and media
backup evidence plus database and media restore-test evidence. No backup
provider, approved recovery runbook, RPO, or RTO was supplied, so deployment
readiness remains unverified until those inputs are recorded.

## Privacy, retention, and release evidence

The data-governance page holds retention rules, data categories, privacy
assessments, and data-subject request workflow records without storing request
contents or the underlying person's contact details. A request starts in
Received and follows explicit status transitions; completed and declined
requests are final in this workflow.

Retention eligibility is calculated only for opaque record references that an
administrator registers against an approved rule. The result checks the rule's
authority, approval, effective date, retention duration, and recorded
preservation holds. Records dated before the schedule's effective date remain
Unknown until applicability is established. Eligibility is advisory: the
console does not scan or delete underlying records. Hold release requires a
different administrator and an evidence reference. No statutory retention
schedule or privacy notification policy was supplied.

The requirements catalogue contains all 80 supplied functional and
non-functional requirements, their acceptance criteria, verification method,
priority, standard, and trace. Requirement and release evidence starts
Unverified. A separate administrator and an opaque evidence reference are
required before a result can be shown as Passed. A catalogue entry alone is
not proof that its acceptance criterion passed.

## Remaining external inputs

- Approved record categories, retention periods, policy authority, and hold
  rules for the deployment.
- SMS delivery provider and independently verifiable delivery receipts.
- Production uptime and background-job monitoring sources.
- Protected database and media backup sources, recovery procedure, RPO, and RTO.
- Deployment version/build metadata and release owner approval.
- Numeric local benchmark thresholds and a controlled endurance-test profile.
- A formal WCAG 2.2 Level A/AA audit across the specified pages and states.

Until these inputs exist, the console uses Unknown, Unavailable, or
Insufficient data states and does not claim production readiness or formal
compliance.

## Validation commands

Run from `fixitjozi/`:

```powershell
..\.venv\Scripts\python.exe manage.py check
..\.venv\Scripts\python.exe manage.py test platformadmin core.test_roles
..\.venv\Scripts\python.exe manage.py export_erd --check
```

The platform screenshot tool creates an isolated temporary SQLite database and
uses synthetic fixtures only. Its temporary database and generated runtime
credentials are removed when capture ends; no fixture rows are added to the
application database.
