# Interface and flow refresh

FixIt Jozi now focuses its public introduction and reporting context on Midrand. The later request expanded the original presentation-only pass to include APIs, staff responsibility and deployment preparation.

## References and original assets

- [Snap Send Solve home](https://www.snapsendsolve.com/) and [How it works](https://www.snapsendsolve.com/how-it-works): bold hero typography, a direct reporting action, illustrated process cards and a separate explanatory journey.
- [My Smart City](https://www.mysmart.city/): community context and access to saved reports.
- The supplied City of Johannesburg app screenshots: simple incident choices and persistent mobile navigation.

The app uses original FixIt Jozi branding, an SVG icon set and original phone/report illustrations. Reference screenshots are retained only in ignored QA files. No reference-site artwork, customer testimonials, partner badges, app-store availability or municipal endorsement are represented as this project's assets or achievements.

## Visual language

The public homepage and How it works page use charcoal hero sections, yellow (`#FFD758`) calls to action and pale yellow/blue supporting surfaces. Large headings and original illustrations introduce the task. Midrand neighbourhood names and issue examples ground the content locally. The operational app shares yellow, black and white cards and controls, with clear status labels. System fonts avoid an extra network font dependency. See [VISUAL_REFRESH.md](VISUAL_REFRESH.md) for the shared palette, aligned sign-in and toast notifications.

Desktop public navigation exposes Home, How it works and Community; signed-in navigation prioritises My reports. Mobile keeps five persistent destinations. How it works also remains accessible from the footer. Forms have labels, visible focus, live feedback and a server-rendered fallback.

## Current journeys

| Screen | Presentation and behavior |
| --- | --- |
| Public home | Midrand hero, one main reporting action, three illustrated steps, issue categories, actual recent reports/counts and FAQs. |
| How it works | Spot → Report → Follow explanation; detailed evidence/location/tracking guidance and honest project boundaries. |
| Signed-in home | Action cards and saved reports with open/resolved filters. |
| Sign-in | Focused phone/code stages; send and verification mutations redirect to GET so refresh does not repeat them. |
| Reporting | Photo → Location → Category → Details → Review, category tiles, editable review and reachable mobile controls. Midrand neighbourhood choice, optional address search, GPS, map or manual entry. |
| Submission | Saved reference and direct actions for My reports or another report. UUID keys prevent duplicate creation on a retried submission. |
| Corrections | The owner can edit a logged report and keep its existing evidence. An audit entry records the correction. |
| Community | Search, category/status/neighbourhood filters, support votes and an optional map. |
| Report details | Evidence, current status, recorded history, internal project-team responsibility and resolution feedback. |
| Staff workspace | Queue before statistics; responsible team/member, status and public note; successful updates return to the selected queue. |
| Help and errors | Grouped guidance, privacy information and recovery links. API failures use structured JSON. |
| Developers | Versioned API endpoints, authentication, request examples, validation and provider limits. |

Browser-local text drafts explain their attachment and connectivity limits. Core English/isiZulu interface strings retain their catalog; some explanatory copy and server validation remain English. Additional translations should be reviewed with fluent speakers and intended residents.

## Verification and remaining boundaries

The suite has 88 passing Django tests covering resident/staff permissions, OTP security and refresh recovery, report persistence, edits, idempotency, status history, feedback, API validation and mocked external-service failures. Edge browser checks cover the complete resident/staff journey, both public pages, developer documentation, 1440px desktop and 375px/320px mobile layouts, and unavailable external resources. The production smoke script checks Waitress, versioned static assets, security headers, public/API pages and 404 recovery with temporary data.

Twilio delivery has a configurable adapter and mocked tests; real SMS, live hosting, HTTPS termination and PostgreSQL need configuration and verification. Address search uses an optional public Photon service for modest demonstration use, with documented provider configuration and fallbacks. Reports are not automatically sent to a municipality. No repair deadline is promised. See [DEPLOYMENT.md](DEPLOYMENT.md) and [API.md](API.md).

Nearby matching-report suggestions, versioned repair photos, a resident-confirmed final milestone, neighbourhood preferences and Jozi Pulse are now implemented. The public home has finite icon/illustration animations with automatic reduced-motion handling and no motion buttons. Read [EXPERIENCE_UPDATE.md](EXPERIENCE_UPDATE.md) for details. Additional neighbourhood analytics and later product ideas remain in [PRODUCT_DIRECTION.md](PRODUCT_DIRECTION.md).
