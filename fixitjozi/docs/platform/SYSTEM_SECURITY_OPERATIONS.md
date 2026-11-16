# System & Security operations

## Current monitoring sources

The System & Security console intentionally distinguishes a measured zero from
an unavailable source. The current code has no request-performance store,
sanitized application-error store, incident register, backup inventory, restore
evidence, external uptime provider, background-job monitor, or OTP delivery
receipt source.

| Page | Current source | Meaning |
|---|---|---|
| Technical Operations | Database `SELECT 1`, configured storage `exists()` check, source inventory | Database/storage are point-in-time probes. They do not establish uptime, capacity, backup state, or job health. |
| Performance | No source | Request volume, p50/p95, 5xx rate and slow routes are not measured. |
| Application Errors | Django console logging only | There is no retained, searchable, grouped safe error event. |
| Security Events | `TeamLoginAttempt`, `OTP` | Counts are aggregated by date. OTP challenges do not mean an SMS was delivered. |
| Audit Logs | `PlatformAdministratorAudit`, `TeamAudit` | Search and date/action filters are applied to these records; free-form audit summaries are not displayed or searched. |
| Incidents | No source | No incident record is fabricated from unavailable monitors. |
| Backups & Recovery | No source | No backup success or restore readiness is claimed. |

The Technical Operations coverage bar counts the inventory entries marked
available, unavailable, and unknown. It summarizes the current source
configuration; it is not a time series or uptime percentage. Performance and
application-error pages show labeled chart frames without plotted values while
their sources are absent. Their axes state the requested units and time period.
Audit and security graphs plot only filtered database records. Recovery and
incident diagrams show process steps; they do not imply completed events.
The browser-capture tool seeds a varied seven-day security series in its
temporary SQLite database to exercise the SVG graph. That fixture is synthetic,
is deleted at capture exit, and is never added to the application's database.

## Privacy and access

Every `/platform/` view, including monitoring pages, requires explicit active
`PlatformAdministrator` membership. A Django staff/superuser flag alone is not
enough. The role does not grant COJ report dispatch or worker repair access.
Authentication hashes, OTP phone/code fields, request bodies, tokens, audit
summaries, and report data are not rendered in these pages. Audit usernames are
limited to authorized administration views.

Date filters default to the last seven local dates, normalize inverted ranges,
and cap one query to 91 dates. Audit sources paginate independently at 20 rows
per page. Security event views show daily aggregate tables and charts; they do
not reveal event identifiers or identity/network hashes.

## Required setup before enabling telemetry

1. Select an internal aggregation design or external monitoring provider.
2. Approve event fields, route allowlist, sampling/aggregation, retention,
   access controls, and whether information may leave the deployment.
3. Instrument request status class and monotonic elapsed duration without
   storing URL parameters, request bodies, IP addresses, report identifiers,
   phone numbers, or credentials. Avoid synchronous per-request SQLite writes.
4. Validate percentile and error-rate calculations on synthetic requests. Use
   `p95 = duration at the nearest-rank ceil(0.95 × n) position after sorting`
   and `5xx rate = measured 5xx responses / all measured requests × 100`.
   Publish an insufficient-sample state until the owner approves a minimum.
5. Add an error collector only after sanitization rules and retention are
   reviewed. Persist classifications, safe component/route identifiers,
   timestamps, and counts, not traceback locals or request content.
6. Configure real backup metadata and restore-drill evidence from protected
   operations tooling. Do not create a browser action that overwrites production.

## Schema approval request: incident management

Persistent incidents cannot be implemented using current models. Approval is
required before any protected database structure is altered. The proposed
additive change is:

- `PlatformIncident`: title (bounded), severity choice, component choice,
  sanitized description, status choice (`open`, `investigating`, `resolved`),
  nullable owner foreign key with `SET_NULL`, required resolution summary when
  resolved, and created/updated/resolved timestamps.
- `PlatformIncidentEvent`: foreign key to incident, nullable actor foreign key
  with `SET_NULL`, allowlisted event type, bounded sanitized note and timestamp;
  rows are append-only in the application and exposed read-only in the console.
- One new additive migration, admin POST forms/views protected by the existing
  explicit Platform Administrator policy, and tests for role denial, status
  transitions, audit event persistence, and unsafe-content exclusion.
- New directory and detail routes under `/platform/incidents/`; no automatic
  incident creation from missing monitoring providers.

No incident model or migration was created in this iteration. Performance and
application-error persistence likewise need an approved source/schema decision.

## Validation commands

Run from `fixitjozi/`:

```powershell
..\.venv\Scripts\python.exe manage.py check
..\.venv\Scripts\python.exe manage.py test platformadmin core.test_roles
..\.venv\Scripts\python.exe manage.py export_erd --check
```

The screenshot capture tool uses an isolated temporary SQLite database and
synthetic records. Set an output directory outside `docs/screenshots/platform/current`
to preserve existing captures.

