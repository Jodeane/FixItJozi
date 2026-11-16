# FixIt Jozi entity relationship diagram

Generated from the Django models. Do not edit generated files by hand.

Schema fingerprint: `f2bd7d5c684a14089cf5e5f007a94dbef272bcc3e2d0c016be585c9d795a0e7e`.

## Scope and update process

All application-owned tables in `core` and the shared Django authentication user are included. Role apps share these tables; they do not duplicate users or reports. Django framework groups, permissions, sessions and admin-log tables are outside this application diagram. `User.password` and `OTP.code` contain hashes; `JWTSession` stores revocation metadata, not token text. This export contains schema only, never account data.

Run `python manage.py export_erd` after a model change and `python manage.py export_erd --check` during validation. Append every iteration, including changes without a new table, to [ITERATIONS.md](ITERATIONS.md). Version the diagrams, manifest and migrations together. SVG previews show keys and workflow fields; the Mermaid diagrams and dictionary below contain every concrete field.

## FixIt Jozi · reporting and roles

![FixIt Jozi · reporting and roles](erd/reporting.svg)

[Open SVG](erd/reporting.svg) · [Mermaid source](erd/reporting.mmd)

```mermaid
erDiagram
    User |o--o| UserProfile : "auth_user"
    User ||--o| TeamMember : "user"
    Team |o--o{ TeamMember : "team_record"
    ServiceDepartment |o--o{ TeamMember : "department"
    User |o--o{ Report : "priority_assessed_by"
    UserProfile |o--o{ Report : "user"
    User |o--o{ Report : "assigned_to"
    ServiceDepartment |o--o{ Report : "department"
    RegisteredAsset |o--o{ Report : "asset"
    Report ||--o{ ReportPhoto : "report"
    Report ||--o{ ReportUpdate : "report"
    User |o--o{ ReportUpdate : "actor"
    Report ||--o{ ResolutionFeedback : "report"
    UserProfile ||--o{ ResolutionFeedback : "user"
    Report ||--o{ Vote : "report"
    UserProfile ||--o{ Vote : "user"
    Report ||--o{ CommunityVerification : "report"
    UserProfile ||--o{ CommunityVerification : "user"
    User |o--o{ RegisteredAsset : "created_by"
    User |o--o{ RegisteredAsset : "updated_by"
    Report ||--o{ ReportEditReceipt : "report"
    User ||--o{ ReportEditReceipt : "user"
    Report ||--o{ DepartmentAssignmentAudit : "report"
    User |o--o{ DepartmentAssignmentAudit : "actor"
    ServiceDepartment |o--o{ DepartmentAssignmentAudit : "previous_department"
    ServiceDepartment |o--o{ DepartmentAssignmentAudit : "department"
    ServiceDepartment ||--o{ DepartmentCategory : "department"
    GeographicArea ||--o{ ExtensionWardIntersection : "extension"
    GeographicArea ||--o{ ExtensionWardIntersection : "ward"
    Report ||--o{ ExternalHandoff : "report"
    User |o--o{ ExternalHandoff : "created_by"
    User |o--o{ ExternalHandoff : "updated_by"
    GeographicArea |o--o{ GeographicArea : "parent"
    User ||--o| PlatformAdministrator : "user"
    User |o--o{ PlatformAdministrator : "granted_by"
    User |o--o{ PlatformAdministratorAudit : "actor"
    User |o--o{ PlatformAdministratorAudit : "subject"
    Report ||--o{ ReportAreaClassification : "report"
    GeographicArea ||--o{ ReportAreaClassification : "area"
    User |o--o{ ReportAreaClassification : "classified_by"
    ServiceDepartment |o--o{ Team : "department"
    Team ||--o{ TeamCategory : "team"
    TeamMember ||--o{ WorkerExpertise : "member"
    User {
        Auto id PK
        Char password
        DateTime last_login
        Boolean is_superuser
        Char username UK
        Char first_name
        Char last_name
        Char email
        Boolean is_staff
        Boolean is_active
        DateTime date_joined
    }
    UserProfile {
        BigAuto id PK
        OneToOne auth_user_id FK,UK
        Char phone UK
        Char email
        Char neighbourhood
        DateTime created_at
    }
    TeamMember {
        BigAuto id PK
        OneToOne user_id FK,UK
        Char role
        Char team
        ForeignKey team_record_id FK
        ForeignKey department_id FK
        Boolean must_change_password
    }
    Report {
        BigAuto id PK
        Char issue_type
        Char subcategory
        Char title
        Text description
        Float latitude
        Float longitude
        Char address
        Char neighbourhood
        File photo
        File voice_note
        Text voice_transcript
        Char location_accuracy
        Char priority
        ForeignKey priority_assessed_by_id FK
        DateTime priority_assessed_at
        Char status
        Char reference_number UK
        ForeignKey user_id FK
        ForeignKey assigned_to_id FK
        Char assigned_team
        ForeignKey department_id FK
        UUID submission_key UK
        PositiveInteger resolution_version
        DateTime resolved_at
        DateTime created_at
        DateTime updated_at
        ForeignKey asset_id FK
        Char asset_label
    }
    ReportPhoto {
        BigAuto id PK
        ForeignKey report_id FK
        File image
    }
    ReportUpdate {
        BigAuto id PK
        ForeignKey report_id FK
        Char status
        Text note
        Char kind
        Char priority
        File photo
        PositiveInteger resolution_version
        ForeignKey actor_id FK
        DateTime created_at
    }
    ResolutionFeedback {
        BigAuto id PK
        ForeignKey report_id FK
        ForeignKey user_id FK
        Boolean is_resolved
        PositiveInteger resolution_version
        DateTime updated_at
        DateTime created_at
    }
    Vote {
        BigAuto id PK
        ForeignKey report_id FK
        ForeignKey user_id FK
        DateTime created_at
    }
    CommunityVerification {
        BigAuto id PK
        ForeignKey report_id FK
        ForeignKey user_id FK
        PositiveInteger resolution_version
        Boolean is_active
        DateTime observed_at
        DateTime created_at
    }
    RegisteredAsset {
        BigAuto id PK
        UUID public_id UK
        Slug code UK
        Char name
        Char asset_type
        Char category
        Char address
        Char neighbourhood
        Float latitude
        Float longitude
        Boolean is_active
        ForeignKey created_by_id FK
        ForeignKey updated_by_id FK
        DateTime created_at
        DateTime updated_at
    }
    ReportEditReceipt {
        UUID id PK
        ForeignKey report_id FK
        ForeignKey user_id FK
        DateTime created_at
    }
    DepartmentAssignmentAudit {
        BigAuto id PK
        ForeignKey report_id FK
        ForeignKey actor_id FK
        ForeignKey previous_department_id FK
        ForeignKey department_id FK
        DateTime created_at
    }
    DepartmentCategory {
        BigAuto id PK
        ForeignKey department_id FK
        Char category
    }
    ExtensionWardIntersection {
        BigAuto id PK
        ForeignKey extension_id FK
        ForeignKey ward_id FK
    }
    ExternalHandoff {
        BigAuto id PK
        ForeignKey report_id FK
        Char organization_label
        Char external_reference
        Char status
        Char note
        ForeignKey created_by_id FK
        ForeignKey updated_by_id FK
        DateTime created_at
        DateTime updated_at
    }
    GeographicArea {
        BigAuto id PK
        Char name
        Char area_type
        ForeignKey parent_id FK
        JSON boundary_geojson
        Char boundary_source
        Boolean boundary_verified
        Boolean is_demonstration
        Boolean is_active
        DateTime created_at
    }
    InternalFollowUpRule {
        BigAuto id PK
        Char category
        Char priority
        PositiveSmallInteger follow_up_days
        Boolean is_active
        Boolean is_demonstration
        DateTime created_at
    }
    PlatformAdministrator {
        BigAuto id PK
        OneToOne user_id FK,UK
        Boolean is_active
        ForeignKey granted_by_id FK
        DateTime granted_at
        DateTime updated_at
    }
    PlatformAdministratorAudit {
        BigAuto id PK
        ForeignKey actor_id FK
        ForeignKey subject_id FK
        Char action
        DateTime created_at
    }
    ReportAreaClassification {
        BigAuto id PK
        ForeignKey report_id FK
        ForeignKey area_id FK
        Char method
        ForeignKey classified_by_id FK
        DateTime classified_at
    }
    ServiceDepartment {
        BigAuto id PK
        Slug code UK
        Char name
        Char description
        Boolean is_active
        Boolean is_demonstration
        DateTime created_at
        DateTime updated_at
    }
    Team {
        BigAuto id PK
        Char code UK
        Char name
        Char description
        ForeignKey department_id FK
        Boolean is_active
        Boolean is_demonstration
        DateTime created_at
        DateTime updated_at
    }
    TeamCategory {
        BigAuto id PK
        ForeignKey team_id FK
        Char category
    }
    WorkerExpertise {
        BigAuto id PK
        ForeignKey member_id FK
        Char category
    }
```

## FixIt Jozi · authentication and operations

![FixIt Jozi · authentication and operations](erd/access.svg)

[Open SVG](erd/access.svg) · [Mermaid source](erd/access.mmd)

```mermaid
erDiagram
    User ||--o{ JWTSession : "user"
    User |o--o{ TeamAudit : "actor"
    User |o--o{ TeamAudit : "subject"
    User {
        Auto id PK
        Char password
        DateTime last_login
        Boolean is_superuser
        Char username UK
        Char first_name
        Char last_name
        Char email
        Boolean is_staff
        Boolean is_active
        DateTime date_joined
    }
    JWTSession {
        UUID id PK
        ForeignKey user_id FK
        DateTime expires_at
        DateTime revoked_at
        DateTime created_at
    }
    TeamAudit {
        BigAuto id PK
        ForeignKey actor_id FK
        ForeignKey subject_id FK
        Char action
        Char summary
        DateTime created_at
    }
    OTP {
        BigAuto id PK
        Char phone
        Char code
        Char session_key
        PositiveSmallInteger attempts
        Char request_ip_hash
        DateTime created_at
        Boolean is_verified
    }
    TeamLoginAttempt {
        BigAuto id PK
        Char identity_hash
        Char ip_hash
        DateTime created_at
    }
    ServiceGate {
        Char name PK
        DateTime next_allowed_at
    }
```

## Workflow and relationship rules

- Residents describe an issue. New reports have `priority=unreviewed`. Only admins assess Low, Medium or High; the report stores the latest assessor/time and its update stores the assessed value as history.
- COJ operational access follows `is_staff`/`is_superuser` compatibility and `TeamMember.role`; System Administrator access requires the separate `PlatformAdministrator` marker. Account/team governance and report operations are enforced by separate services and endpoints; Django superuser status alone never grants system governance.
- `TeamMember.team` preserves its legacy routing key and `team_record` links it to the configured Team registry. Migration 0018 imports existing team keys into demonstration Team rows without changing report or worker assignments.
- `UserProfile.auth_user` is optional for legacy profiles. Reports retain their history when a resident, assignee or assessor is removed (`SET_NULL`). Evidence, votes and feedback belong to their report (`CASCADE`).
- `Vote` and `ResolutionFeedback` each allow one row per resident/report pair. Feedback's `resolution_version` ties it to the latest repair attempt. The first issue photo is `Report.photo`; extra images are `ReportPhoto`. The maximum of three issue pictures is enforced by form/service validation, not a database count constraint.
- `CommunityVerification` allows one observation per neighbour/report/repair-version triple. Active observations count for 30 days and only for the current repair version. Observations do not change votes, status, priority or the original reporter's repair feedback. A repaired issue with current observations is flagged for administrator review.
- `RegisteredAsset` stores the current project registry entry and an immutable public UUID for QR links. Reports reference the asset optionally and keep `asset_label` plus their saved location as a submission snapshot. Retiring or moving an asset does not rewrite its existing reports. Scanning a code opens an information page; only an explicit authenticated submission creates a report.
- `ReportEditReceipt` acknowledges an owner's edit under a client UUID without storing draft contents. New-report receipts use the existing unique `Report.submission_key`. These receipts let offline clients check delivery and safely retry after losing an HTTP response; browser drafts and blobs stay in IndexedDB.
- `OTP.phone`, `OTP.session_key` and hashed login-attempt identifiers are values, not foreign keys. `ServiceGate` is an independent external-service rate-limit reservation table.

## Full data dictionary

### User — `auth_user`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | AutoField | PK | No | — |
| `password` | CharField(128) | — | No | — |
| `last_login` | DateTimeField | — | Yes | — |
| `is_superuser` | BooleanField | — | No | default `False` |
| `username` | CharField(150) | UNIQUE | No | — |
| `first_name` | CharField(150) | — | No | — |
| `last_name` | CharField(150) | — | No | — |
| `email` | CharField(254) | — | No | — |
| `is_staff` | BooleanField | — | No | default `False` |
| `is_active` | BooleanField | — | No | default `True` |
| `date_joined` | DateTimeField | — | No | default `django.utils.timezone.now` |

### CommunityVerification — `core_communityverification`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `report_id` | ForeignKey | FK → Report; CASCADE | No | — |
| `user_id` | ForeignKey | FK → UserProfile; CASCADE | No | — |
| `resolution_version` | PositiveIntegerField | — | No | default `0` |
| `is_active` | BooleanField | — | No | default `True` |
| `observed_at` | DateTimeField | — | No | — |
| `created_at` | DateTimeField | — | No | creation time |

Constraints:

- `<UniqueConstraint: fields=('report', 'user', 'resolution_version') name='unique_community_observation'>`

### DepartmentAssignmentAudit — `core_departmentassignmentaudit`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `report_id` | ForeignKey | FK → Report; CASCADE | No | — |
| `actor_id` | ForeignKey | FK → User; SET_NULL | Yes | — |
| `previous_department_id` | ForeignKey | FK → ServiceDepartment; SET_NULL | Yes | — |
| `department_id` | ForeignKey | FK → ServiceDepartment; SET_NULL | Yes | — |
| `created_at` | DateTimeField | — | No | creation time |

### DepartmentCategory — `core_departmentcategory`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `department_id` | ForeignKey | FK → ServiceDepartment; CASCADE | No | — |
| `category` | CharField(50) | — | No | `electricity` / `gas` / `parks` / `roads` / `traffic` / `transport` / `waste` / `water` |

Constraints:

- `<UniqueConstraint: fields=('department', 'category') name='unique_department_category'>`

### ExtensionWardIntersection — `core_extensionwardintersection`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `extension_id` | ForeignKey | FK → GeographicArea; CASCADE | No | — |
| `ward_id` | ForeignKey | FK → GeographicArea; CASCADE | No | — |

Constraints:

- `<UniqueConstraint: fields=('extension', 'ward') name='unique_extension_ward_intersection'>`

### ExternalHandoff — `core_externalhandoff`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `report_id` | ForeignKey | FK → Report; CASCADE | No | — |
| `organization_label` | CharField(120) | — | No | — |
| `external_reference` | CharField(120) | — | No | — |
| `status` | CharField(16) | — | No | default `prepared`; `prepared` / `sent` / `acknowledged` / `closed` |
| `note` | CharField(500) | — | No | — |
| `created_by_id` | ForeignKey | FK → User; SET_NULL | Yes | — |
| `updated_by_id` | ForeignKey | FK → User; SET_NULL | Yes | — |
| `created_at` | DateTimeField | — | No | creation time |
| `updated_at` | DateTimeField | — | No | auto-updated time |

### GeographicArea — `core_geographicarea`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `name` | CharField(120) | — | No | — |
| `area_type` | CharField(20) | — | No | `region` / `ward` / `local_area` / `extension` |
| `parent_id` | ForeignKey | FK → GeographicArea; SET_NULL | Yes | — |
| `boundary_geojson` | JSONField | — | Yes | — |
| `boundary_source` | CharField(200) | — | No | — |
| `boundary_verified` | BooleanField | — | No | default `False` |
| `is_demonstration` | BooleanField | — | No | default `True` |
| `is_active` | BooleanField | — | No | default `True` |
| `created_at` | DateTimeField | — | No | creation time |

Constraints:

- `<UniqueConstraint: fields=('area_type', 'name', 'parent') name='unique_geographic_area_parent'>`

### InternalFollowUpRule — `core_internalfollowuprule`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `category` | CharField(50) | — | No | `electricity` / `gas` / `parks` / `roads` / `traffic` / `transport` / `waste` / `water` |
| `priority` | CharField(10) | — | No | `unreviewed` / `low` / `medium` / `high` |
| `follow_up_days` | PositiveSmallIntegerField | — | No | — |
| `is_active` | BooleanField | — | No | default `True` |
| `is_demonstration` | BooleanField | — | No | default `True` |
| `created_at` | DateTimeField | — | No | creation time |

Constraints:

- `<UniqueConstraint: fields=('category', 'priority') name='unique_internal_follow_up_rule'>`
- `<CheckConstraint: condition=(AND: ('follow_up_days__gt', 0)) name='positive_internal_follow_up_days'>`

### JWTSession — `core_jwtsession`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | UUIDField(32) | PK | No | default `uuid.uuid4` |
| `user_id` | ForeignKey | FK → User; CASCADE | No | — |
| `expires_at` | DateTimeField | — | No | — |
| `revoked_at` | DateTimeField | — | Yes | — |
| `created_at` | DateTimeField | — | No | creation time |

### OTP — `core_otp`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `phone` | CharField(15) | — | No | — |
| `code` | CharField(128) | — | No | — |
| `session_key` | CharField(40) | — | No | — |
| `attempts` | PositiveSmallIntegerField | — | No | default `0` |
| `request_ip_hash` | CharField(64) | — | No | — |
| `created_at` | DateTimeField | — | No | creation time |
| `is_verified` | BooleanField | — | No | default `False` |

### PlatformAdministrator — `core_platformadministrator`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `user_id` | OneToOneField | UNIQUE; FK → User; CASCADE; one-to-one | No | — |
| `is_active` | BooleanField | — | No | default `True` |
| `granted_by_id` | ForeignKey | FK → User; SET_NULL | Yes | — |
| `granted_at` | DateTimeField | — | No | creation time |
| `updated_at` | DateTimeField | — | No | auto-updated time |

### PlatformAdministratorAudit — `core_platformadministratoraudit`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `actor_id` | ForeignKey | FK → User; SET_NULL | Yes | — |
| `subject_id` | ForeignKey | FK → User; SET_NULL | Yes | — |
| `action` | CharField(12) | — | No | `granted` / `revoked` |
| `created_at` | DateTimeField | — | No | creation time |

### RegisteredAsset — `core_registeredasset`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `public_id` | UUIDField(32) | UNIQUE | No | default `uuid.uuid4` |
| `code` | SlugField(40) | UNIQUE | No | — |
| `name` | CharField(120) | — | No | — |
| `asset_type` | CharField(16) | — | No | `streetlight` / `bin` / `facility` |
| `category` | CharField(50) | — | No | `electricity` / `gas` / `parks` / `roads` / `traffic` / `transport` / `waste` / `water` |
| `address` | CharField(255) | — | No | — |
| `neighbourhood` | CharField(80) | — | No | `Halfway House` / `Halfway Gardens` / `Vorna Valley` / `Noordwyk` / `Carlswald` / `Rabie Ridge` / `Kaalfontein` / `Ivory Park` / `Ebony Park` / `Waterfall` / `Other Midrand area` |
| `latitude` | FloatField | — | No | — |
| `longitude` | FloatField | — | No | — |
| `is_active` | BooleanField | — | No | default `True` |
| `created_by_id` | ForeignKey | FK → User; SET_NULL | Yes | — |
| `updated_by_id` | ForeignKey | FK → User; SET_NULL | Yes | — |
| `created_at` | DateTimeField | — | No | creation time |
| `updated_at` | DateTimeField | — | No | auto-updated time |

Constraints:

- `<CheckConstraint: condition=(AND: ('latitude__gte', -90), ('latitude__lte', 90), ('longitude__gte', -180), ('longitude__lte', 180)) name='valid_asset_coordinates'>`

### Report — `core_report`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `issue_type` | CharField(50) | — | No | `electricity` / `gas` / `parks` / `roads` / `traffic` / `transport` / `waste` / `water` |
| `subcategory` | CharField(100) | — | No | — |
| `title` | CharField(120) | — | No | — |
| `description` | TextField | — | No | — |
| `latitude` | FloatField | — | Yes | — |
| `longitude` | FloatField | — | Yes | — |
| `address` | CharField(255) | — | No | — |
| `neighbourhood` | CharField(80) | — | No | `Halfway House` / `Halfway Gardens` / `Vorna Valley` / `Noordwyk` / `Carlswald` / `Rabie Ridge` / `Kaalfontein` / `Ivory Park` / `Ebony Park` / `Waterfall` / `Other Midrand area` |
| `photo` | FileField(100) | — | Yes | — |
| `voice_note` | FileField(100) | — | Yes | — |
| `voice_transcript` | TextField(5000) | — | No | — |
| `location_accuracy` | CharField(16) | — | No | default `pin`; `pin` / `area` |
| `priority` | CharField(10) | — | No | default `unreviewed`; `unreviewed` / `low` / `medium` / `high` |
| `priority_assessed_by_id` | ForeignKey | FK → User; SET_NULL | Yes | — |
| `priority_assessed_at` | DateTimeField | — | Yes | — |
| `status` | CharField(20) | — | No | default `logged`; `logged` / `assigned` / `in_progress` / `resolved` |
| `reference_number` | CharField(40) | UNIQUE | No | default `core.models.report_reference` |
| `user_id` | ForeignKey | FK → UserProfile; SET_NULL | Yes | — |
| `assigned_to_id` | ForeignKey | FK → User; SET_NULL | Yes | — |
| `assigned_team` | CharField(25) | — | No | `roads` / `water` / `electricity` / `waste` / `parks` / `transport` / `general` |
| `department_id` | ForeignKey | FK → ServiceDepartment; SET_NULL | Yes | — |
| `submission_key` | UUIDField(32) | UNIQUE | Yes | — |
| `resolution_version` | PositiveIntegerField | — | No | default `0` |
| `resolved_at` | DateTimeField | — | Yes | — |
| `created_at` | DateTimeField | — | No | creation time |
| `updated_at` | DateTimeField | — | No | auto-updated time |
| `asset_id` | ForeignKey | FK → RegisteredAsset; SET_NULL | Yes | — |
| `asset_label` | CharField(200) | — | No | — |

Constraints:

- `<CheckConstraint: condition=(AND: ('priority__in', ['unreviewed', 'low', 'medium', 'high'])) name='valid_report_priority'>`

### ReportAreaClassification — `core_reportareaclassification`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `report_id` | ForeignKey | FK → Report; CASCADE | No | — |
| `area_id` | ForeignKey | FK → GeographicArea; PROTECT | No | — |
| `method` | CharField(16) | — | No | `coordinate` / `manual` / `provisional` |
| `classified_by_id` | ForeignKey | FK → User; SET_NULL | Yes | — |
| `classified_at` | DateTimeField | — | No | creation time |

Constraints:

- `<UniqueConstraint: fields=('report', 'area') name='unique_report_area_classification'>`

### ReportEditReceipt — `core_reporteditreceipt`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | UUIDField(32) | PK | No | default `uuid.uuid4` |
| `report_id` | ForeignKey | FK → Report; CASCADE | No | — |
| `user_id` | ForeignKey | FK → User; CASCADE | No | — |
| `created_at` | DateTimeField | — | No | creation time |

### ReportPhoto — `core_reportphoto`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `report_id` | ForeignKey | FK → Report; CASCADE | No | — |
| `image` | FileField(100) | — | No | — |

### ReportUpdate — `core_reportupdate`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `report_id` | ForeignKey | FK → Report; CASCADE | No | — |
| `status` | CharField(20) | — | No | `logged` / `assigned` / `in_progress` / `resolved` |
| `note` | TextField | — | No | — |
| `kind` | CharField(20) | — | No | default `status`; `status` / `repair` / `confirmation` / `reopened` / `edit` / `priority` |
| `priority` | CharField(10) | — | No | `unreviewed` / `low` / `medium` / `high` |
| `photo` | FileField(100) | — | Yes | — |
| `resolution_version` | PositiveIntegerField | — | No | default `0` |
| `actor_id` | ForeignKey | FK → User; SET_NULL | Yes | — |
| `created_at` | DateTimeField | — | No | creation time |

### ResolutionFeedback — `core_resolutionfeedback`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `report_id` | ForeignKey | FK → Report; CASCADE | No | — |
| `user_id` | ForeignKey | FK → UserProfile; CASCADE | No | — |
| `is_resolved` | BooleanField | — | No | — |
| `resolution_version` | PositiveIntegerField | — | No | default `0` |
| `updated_at` | DateTimeField | — | No | auto-updated time |
| `created_at` | DateTimeField | — | No | creation time |

Constraints:

- `<UniqueConstraint: fields=('report', 'user') name='unique_resolution_feedback'>`

### ServiceDepartment — `core_servicedepartment`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `code` | SlugField(40) | UNIQUE | No | — |
| `name` | CharField(100) | — | No | — |
| `description` | CharField(300) | — | No | — |
| `is_active` | BooleanField | — | No | default `True` |
| `is_demonstration` | BooleanField | — | No | default `True` |
| `created_at` | DateTimeField | — | No | creation time |
| `updated_at` | DateTimeField | — | No | auto-updated time |

### ServiceGate — `core_servicegate`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `name` | CharField(40) | PK | No | — |
| `next_allowed_at` | DateTimeField | — | No | — |

### Team — `core_team`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `code` | CharField(25) | UNIQUE | No | — |
| `name` | CharField(100) | — | No | — |
| `description` | CharField(300) | — | No | — |
| `department_id` | ForeignKey | FK → ServiceDepartment; SET_NULL | Yes | — |
| `is_active` | BooleanField | — | No | default `True` |
| `is_demonstration` | BooleanField | — | No | default `True` |
| `created_at` | DateTimeField | — | No | creation time |
| `updated_at` | DateTimeField | — | No | auto-updated time |

### TeamAudit — `core_teamaudit`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `actor_id` | ForeignKey | FK → User; SET_NULL | Yes | — |
| `subject_id` | ForeignKey | FK → User; SET_NULL | Yes | — |
| `action` | CharField(30) | — | No | — |
| `summary` | CharField(255) | — | No | — |
| `created_at` | DateTimeField | — | No | creation time |

### TeamCategory — `core_teamcategory`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `team_id` | ForeignKey | FK → Team; CASCADE | No | — |
| `category` | CharField(50) | — | No | `electricity` / `gas` / `parks` / `roads` / `traffic` / `transport` / `waste` / `water` |

Constraints:

- `<UniqueConstraint: fields=('team', 'category') name='unique_team_category'>`

### TeamLoginAttempt — `core_teamloginattempt`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `identity_hash` | CharField(64) | — | No | — |
| `ip_hash` | CharField(64) | — | No | — |
| `created_at` | DateTimeField | — | No | creation time |

### TeamMember — `core_teammember`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `user_id` | OneToOneField | UNIQUE; FK → User; CASCADE; one-to-one | No | — |
| `role` | CharField(12) | — | No | `admin` / `worker` |
| `team` | CharField(25) | — | No | `roads` / `water` / `electricity` / `waste` / `parks` / `transport` / `general` |
| `team_record_id` | ForeignKey | FK → Team; SET_NULL | Yes | — |
| `department_id` | ForeignKey | FK → ServiceDepartment; SET_NULL | Yes | — |
| `must_change_password` | BooleanField | — | No | default `False` |

### UserProfile — `core_userprofile`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `auth_user_id` | OneToOneField | UNIQUE; FK → User; CASCADE; one-to-one | Yes | — |
| `phone` | CharField(15) | UNIQUE | No | — |
| `email` | CharField(254) | — | Yes | — |
| `neighbourhood` | CharField(80) | — | No | `Halfway House` / `Halfway Gardens` / `Vorna Valley` / `Noordwyk` / `Carlswald` / `Rabie Ridge` / `Kaalfontein` / `Ivory Park` / `Ebony Park` / `Waterfall` / `Other Midrand area` |
| `created_at` | DateTimeField | — | No | creation time |

### Vote — `core_vote`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `report_id` | ForeignKey | FK → Report; CASCADE | No | — |
| `user_id` | ForeignKey | FK → UserProfile; CASCADE | No | — |
| `created_at` | DateTimeField | — | No | creation time |

Constraints:

- `<UniqueConstraint: fields=('report', 'user') name='unique_report_vote'>`

### WorkerExpertise — `core_workerexpertise`

| Column | Type | Keys / relationship | Null | Default / choices |
| --- | --- | --- | --- | --- |
| `id` | BigAutoField | PK | No | — |
| `member_id` | ForeignKey | FK → TeamMember; CASCADE | No | — |
| `category` | CharField(50) | — | No | `electricity` / `gas` / `parks` / `roads` / `traffic` / `transport` / `waste` / `water` |

Constraints:

- `<UniqueConstraint: fields=('member', 'category') name='unique_worker_expertise'>`
