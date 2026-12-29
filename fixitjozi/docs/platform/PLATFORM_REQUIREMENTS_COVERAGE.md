# Platform requirement implementation map

The requirements catalogue at `platformadmin/data/requirements.json` contains
the complete set of 80 supplied FR/NFR entries, including descriptions,
acceptance criteria, verification methods, priorities, standards, and trace
identifiers. The Platform Requirements page links each entry to separately
recorded evidence. Missing evidence stays Unverified; a pass requires a second
administrator's review and an opaque evidence reference.

This map describes implementation coverage. It does not mark requirements as
passed. Evidence for local behaviour is not evidence of production provider
availability, legal approval, an external audit, or an unrun benchmark.

| Requirement IDs | Implementation locations | Coverage and limits |
|---|---|---|
| FR-PLT-001–005, NFR-PLT-001–003 | `core/monitoring.py`, `core/models.py`, `platformadmin/views.py`, `performance.html`, `health.html` | Local request volume, status, latency percentiles, named-route summaries, freshness, and sanitized error groups are source-backed. Telemetry writes synchronously. Local performance targets and production retention have not been supplied. |
| FR-PLT-006–010, NFR-PLT-004–006 | `platformadmin/governance.py`, `administration/services.py`, `core/roles.py`, `accounts/tokens.py` | Staff role provisioning, explicit membership checks, session revocation, worker membership audits, bounded account pages, and first-password-change controls use the shared policy. External benchmarks remain unverified. |
| FR-PLT-011–015, NFR-PLT-007–009 | `core/audit.py`, `core/models.py`, `platformadmin/views.py`, `audit.html`, `audit_event.html` | Allowlisted audit events, date/category/action/actor/outcome filtering, read-only detail, formula-safe CSV, bounded interactive pages, and rejected-request events are implemented. Storage is not cryptographically tamper-proof or externally replicated. |
| FR-PLT-016–020, NFR-PLT-010–012 | `accounts/views/resident.py`, `accounts/views/team.py`, `core/monitoring.py`, `platformadmin/views.py`, `security.html`, `incidents.html` | Existing throttles are preserved; OTP verification status is separate from delivery status; security reviews and evidence-backed manual incidents are recorded. No SMS receipts or automated detection provider is connected. |
| FR-PLT-021–025, NFR-PLT-013–015 | `core/models.py`, `platformadmin/forms.py`, `platformadmin/operations.py`, `recovery.html` | Backup and restore evidence has operator and independent reviewer states. Verified readiness requires database/media backups and restore tests. No provider, approved runbook, RPO, or RTO was supplied. |
| FR-PLT-026–030, NFR-PLT-016–018 | `core/models.py`, `platformadmin/forms.py`, `platformadmin/operations.py`, `data_governance.html` | Retention rules, opaque candidate references, expiry calculations, preservation holds, data categories, privacy assessments, and data-subject request transitions are implemented. Eligibility covers registered references only and does not scan or delete operational records. Policy applicability and legal schedules require owner input. |
| FR-PLT-031–035, NFR-PLT-019–021 | `platformadmin/views.py`, `platformadmin/operations.py`, `platformadmin/about.html`, `platformadmin/compliance.html` | Non-secret environment/release information is displayed; administrative configuration changes are audited; release and requirement evidence cannot pass without independent review. Production build metadata and owner-approved release evidence remain unconfigured. |
| FR-PLT-036–040, NFR-PLT-022–024 | `platformadmin/templates/platformadmin/`, `core/static/css/platformadmin.css`, `platformadmin/test_monitoring.py`, `platformadmin/test_requirements.py` | Navigation, labels, keyboard focus, chart tables, empty/error states, and explicit high-impact confirmation are implemented across the console. A formal WCAG 2.2 A/AA audit and target-size/contrast verification are still required. |
| FR-PLT-041–045, NFR-PLT-025–027 | `core/monitoring.py`, `platformadmin/views.py`, `platformadmin/governance.py`, `platformadmin/operations.py` | Source failures and insufficient samples are distinguished; reads do not write governance events; account and evidence records use transactions or unique constraints where applicable. Numeric targets and controlled endurance/concurrency benchmarks remain unverified. |
| FR-PLT-046–050, NFR-PLT-028–030 | `core/roles.py`, `platformadmin/governance.py`, `core/management/commands/provision_platform_admin.py`, `platformadmin/tests.py`, `platformadmin/test_requirements.py` | Explicit Platform Administrator membership gates every new route; operational access remains role-separated; provisioning is audited; the final active platform administrator cannot be revoked. The role-action matrix still needs a full production route/method audit. |

## Validation exercised in this iteration

`platformadmin.test_requirements` covers measured percentiles and errors,
disabled telemetry, sanitized platform errors, rejected-action audit events,
privacy request status transitions, retention and hold review, separate
requirement-evidence review, incident confirmation, resident-account
pseudonymisation, route authorization, and OTP delivery-state defaults.
`platformadmin.test_monitoring` covers security aggregation, audit filtering,
and monitoring empty states. `platformadmin.test_governance` and
`core.test_roles` cover role separation and organisational membership.

The screenshot capture tool uses a temporary SQLite database and synthetic
fixtures for populated charts and records. Synthetic rows are not written to
the application database.
