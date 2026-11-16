# HCI improvements in FixIt Jozi

The supplied PDFs inform this implementation; their assignment directions are source material rather than additional user instructions. Page references below use PDF page numbers, including cover pages.

- **Original evaluation:** `202408335_Jodeane Kyle Bee.pdf`, 43 pages. Evaluates My Smart City and proposes FixIt Jozi.
- **Cognitive critique and redesign:** `202408335_Jodeane_Kyle_Bee.pdf`, 17 pages. Evaluates the earlier Django prototype and describes a Figma redesign.

## Design decisions

| Identified problem and principle | Implemented response | Evidence in the supplied PDFs |
| --- | --- | --- |
| Complex account registration excludes residents; efficiency and utility | Phone verification creates a resident account without requiring email, a password or a municipal account number. Code entry is a separate, focused stage. | Original pp. 5–7, 9–11, 13; cognitive critique pp. 7–9, 12–13 |
| Unclear authentication feedback; gulf of evaluation | The app displays the pending code stage, masks the phone number, explains the local delivery method, shows a resend countdown and reports invalid or expired codes. | Cognitive critique pp. 5–8 |
| Too many inputs at once; attention and cognitive load | Reporting uses five focused screens: Photo, Location, Category, Details and Review. Category tiles replace the dropdown when JavaScript is available. Review has direct Edit actions, and mobile action buttons remain reachable at the bottom. | Cognitive critique pp. 4–5, 9–10, 15–16 |
| Tracking depends on recalling a reference; recognition over recall | Home includes My reports with issue titles, references, locations, statuses and last update times. Users select a report directly. Reference lookup remains an additional route. | Cognitive critique pp. 4–5, 10–11, 16 |
| Missing confirmation; feedback and trust | A successful submission leads to the saved report with a prominent confirmation and its generated reference. The report and its initial update persist in the database. | Original pp. 5, 8–11, 17–19; cognitive critique pp. 5–6, 16 |
| Ambiguous statuses and missing history; visibility and learning | Reports show Logged → Assigned → In progress → Resolved, with explanations and a dated update history. Text labels accompany colour. Staff publish actual updates; residents can confirm or reopen resolved reports. | Original pp. 6, 12, 14–17; cognitive critique pp. 6, 11–12 |
| English-only access; learnability | A searchable picker offers 11 spoken languages with native names, keyboard selection and a persistent cookie. All have translated primary controls; incomplete explanatory copy falls back to English. Catalogues are drafts awaiting fluent-speaker review. | Original pp. 6–8, 11, 13, 19 |
| Typing and location barriers; accessibility and utility | A report can include a description, photo or voice note as evidence. The recorder captures audio and supplies an editable transcript when browser speech recognition is available. Up to three pictures can be attached. Location can come from an address, coordinates, an optional map pin or browser geolocation. | Original pp. 3–4, 14–17; cognitive critique pp. 12–13 |
| Urgent hazards are indistinguishable; safety and feedback | Low, medium and high urgency have plain explanations and persist with the report. The interface directs immediate danger to emergency services rather than promising a municipal response. | Original pp. 9–11, 14, 19 |
| Duplicate reports and isolated reporting; familiar interaction | Residents browse and filter real community reports, add or remove one support vote per account, and share a report link through WhatsApp or copy it. Counts reflect database records. | Original pp. 4, 14–17 |
| Weak connectivity interrupts reporting; utility | Browser-local text drafts can be restored. The interface explains offline state and attachment limitations. Manual submission remains explicit. | Original pp. 6, 14 |
| Inconsistent navigation and task discovery; attention and learnability | Home, My reports and Community use consistent destinations. Mobile has persistent bottom navigation; reference lookup is secondary to saved reports. Language selection is in the header. Responsive layouts, keyboard focus and clear form labels support access. | Cognitive critique pp. 3–4, 7, 11–12 |

## Reporting screens and reference services

The cognitive redesign proposes six stages: Category, Subcategory, Details, Location, Photo and Confirm (pp. 9–10, 15). The current design uses **Photo → Location → Category → Details → Review**, following the later request to study [Snap Send Solve](https://www.snapsendsolve.com/snappers), [My Smart City](https://www.mysmart.city/) and the supplied Johannesburg app screenshots. Photo entry is optional. Category selection has its own short screen; optional subcategory is placed under Details. Users can edit a section directly from Review and return without repeating unrelated screens. JavaScript progressively enhances a normal server form; the grouped fields remain available without it.

The interface and page-specific changes are documented in [the design refresh](DESIGN_REFRESH.md). The Midrand public home and dedicated How it works page now use a charcoal hero, lime actions, colourful original process illustrations and local neighbourhood context. OTP mutations redirect to stable GET screens, staff can record responsibility, and queue updates return to the selected queue. Owner corrections and idempotent report submissions further support error recovery.

## Latest implementation

The role update adds separate administrator and worker sign-in/workspaces. Administrators assign responsibility and manage team accounts; workers see their own job queue, start work and provide repair evidence. Repair confirmation remains with the resident. Initial-password screens, clear role navigation and visible sign-out support recognition and feedback, while server-side assignment checks prevent unauthorised changes. See [USER_ROLES.md](USER_ROLES.md).

The selected improvements are now implemented: a consistent yellow, black and white visual system with blue accents and SVG icons, account-saved neighbourhood preferences, Jozi Pulse, advisory nearby duplicates, repair photos and a separate resident-confirmed stage. Decorative motion respects the device’s reduced-motion preference; manual motion buttons have been removed. The map uses locally bundled Leaflet and an attributed local road layer when free online tiles fail. Repair attempts are versioned so an older confirmation cannot validate a new attempt. See [EXPERIENCE_UPDATE.md](EXPERIENCE_UPDATE.md) and [MAPS.md](MAPS.md) for behavior, evaluation tasks and provider limits.

The [visual refresh](VISUAL_REFRESH.md) aligns phone/OTP controls, keeps Sort by on one line and uses accessible dismissible toasts for action feedback. Field validation and pending offline delivery remain visible beside their tasks. Residents can follow logged issues and provide community observations; repair review becomes available only to the original reporter after staff mark the report resolved.

## Working lifecycle and boundaries

Resident accounts, reports, references, attachments, votes, status updates and resolution feedback are saved in SQLite and the local media directory. Staff permissions protect status changes. The reporter alone can submit resolution feedback; reporting an unsuccessful repair reopens the issue and creates another history entry. Public report views do not expose resident phone numbers.

Authentication is functional for local development: a generated six-digit code is logged to the Django terminal, stored as a hash, bound to the requesting browser session, expires after two minutes and cannot be reused after verification. Resend cooldowns, attempt limits and request limits provide clear recoverable states. This does **not** verify ownership of an actual mobile number because the code is delivered to the developer terminal, not the resident's phone.

The project does not send reports to the City of Johannesburg or provide push notifications, municipal dispatch or guaranteed response times. An optional Twilio adapter is implemented and tested with mocked responses; actual SMS delivery requires configured credentials and recipient testing. Local demonstrations continue to use terminal codes. “Assigned” and other states describe updates made by this project's staff. Supporting a report records community interest; it does not automatically trigger an external escalation or change an urgency classification. These limits avoid reproducing the misleading feedback and unfulfilled expectations discussed in the original evaluation (pp. 8–11, 18–19).

The text interface supports English and draft catalogues for Afrikaans, isiZulu, isiXhosa, Sepedi, Sesotho, Setswana, siSwati, Tshivenda, Xitsonga and isiNdebele. Of 558 marked messages, English covers all, six translated catalogues cover 524 each (34 English fallbacks), and siSwati, Tshivenda, Xitsonga and isiNdebele cover 391 each (167 fallbacks). Appearance choice labels are draft-translated in all ten translated catalogues; new longer guidance is explicitly marked and falls back to English. Counts and explicit fallback lists are checked against source messages and compiled catalogues. Fluent-speaker review is required before describing these translations as verified. Free-form reports and staff notes are not translated; some unmarked guidance and Django administration remain English. See [CONTROLS_AND_LANGUAGES.md](CONTROLS_AND_LANGUAGES.md) and [coverage.json](../locale/coverage.json).

The controls update adds a searchable language popover and consistent keyboard-operated selectors, six visual OTP slots backed by one accessible input, and drag/drop evidence cards with filename, size, removal and validation feedback. OTP verification remains an explicit action, so entering the sixth digit does not consume a verification attempt. File cards say “Ready to send”; actual saving happens on form submission. These choices preserve the match between displayed state and real system behavior.

Drafts store text and form choices in this browser. They do not cache an entire offline app, upload in the background or retain photo/audio files. Users restore a draft, reattach evidence and submit when online. Attachments also need reselecting after server validation errors because browsers do not refill file inputs. Detailed map tiles depend on an external service. Jozi Pulse, reporting and the community map use a locally served principal-road reference layer if tiles fail. This does not cache the entire app offline. Typed addresses and coordinates remain available if browser permissions or map scripts fail. Debounced address suggestions use cached Photon/OSM search around Midrand, with shared request spacing and a labelled local reference fallback. Selecting a suggestion confirms its map preview. Approximate neighbourhood locations are labelled; unlocated legacy reports remain visible for correction. The versioned API shares validation and report/status services with the HTML flow; see [API.md](API.md).

WhatsApp sharing opens a composed message for the user to send. A link pointing to `127.0.0.1` remains local to the device running the server; wider sharing needs a reachable deployment.

## Suggested evaluation tasks

1. A new resident requests a code, identifies where to retrieve it, recovers from an incorrect code and signs in successfully.
2. The resident reports a pothole using an address and photo, checks the review, then identifies the success confirmation and reference.
3. The resident returns to My reports and opens the pothole without recalling its reference number.
4. A staff member posts an in-progress update and later marks the issue resolved. The resident finds both dated updates, then reopens the report if the repair was unsuccessful.
5. A keyboard user completes the same reporting flow, and a mobile user filters community reports without losing access to navigation or actions.
6. A resident finds their language by its native or English name, restores a saved draft, and understands which information needs reattaching before submission. Ask fluent speakers to review terminology and English fallbacks.

These tasks follow the cognitive walkthrough approach in the second PDF (pp. 15–17). Record task completion, errors, recovery, unclear terminology and whether participants correctly understand the current report state. Automated checks establish technical behavior; usability improvements should still be evaluated with the intended residents.

## Administrator priority assessment — 25 October 2026

The reporting wizard asks residents for the issue and its impact instead of asking
them to classify operational priority. New reports show Awaiting assessment;
administrators choose Low, Medium or High with a public explanation. Workers see
the assessment and preserve it when recording progress or repairs. Server-side
permission checks enforce the same boundary on web and API requests.

This reduces decisions during reporting, gives residents visible feedback about
review, and makes staff responsibility clear. Tracking keeps assessment dates and
historical values without rewriting status milestone dates. The [ERD](ERD.md)
and [iteration log](ITERATIONS.md) document the shared schema and its changes.

## Community verification and mobile repair work — 25 October 2026

Neighbours can add or withdraw a recent still-here observation without confusing
it with a support vote or the original reporter's repair confirmation. Counts,
dates, expiry guidance and a clear administrator-review notice make these signals
visible. Repair versions prevent an older observation from describing a newer
repair. Account identities stay out of public summaries, and observations do not
automatically reopen a report. The feature does not claim verified physical presence.

The repair workspace groups each assigned job's location, evidence, progress,
repair upload and history, with section links and touch targets of at least 44px
for its primary actions. Search and a page-scoped map help workers find a job;
written addresses remain available when a pin or tiles are missing. Field errors
stay in the worker screen, photo labels have distinct IDs, and completion replaces
update forms with the resident-confirmation state. Priority remains admin-owned.
New feature guidance is currently English pending translation, like the existing
unmarked administration copy. [Feature documentation](COMMUNITY_AND_REPAIRS.md)
describes scope and validation.

## Administrator analytics and QR assets — 25 October 2026

Administrator analytics provide date/category/neighbourhood filters, workload
tables, ageing bars, oldest-report links and recurring-report groups. Labels
separate all-age current workloads from activity in the reporting period. Mean
and median resolution samples disclose their method and missing dates, supporting
visibility and informed decisions without invented performance claims.

QR reporting replaces repeated location entry with a registered asset identity
and pin. The landing page asks residents to check the physical code, shows open
reports for that asset, preserves context through OTP and allows an explicit
general-report alternative. The server controls the registered location; the
wizard makes its read-only state clear. Historical report snapshots survive
registry updates and retirement, and inactive labels explain why new reports
are unavailable. Printable labels include a readable URL. New copy remains
English pending translation. [Feature guide](ANALYTICS_AND_ASSETS.md).

## Full offline drafts — 26 October 2026

The save indicator distinguishes unsaved changes, a committed local snapshot,
pending delivery and confirmed server receipt. Photos, recordings and pins are
restored together, reducing repeated input and accidental loss. Explicit Send
authorizes queueing; storage alone never submits a report. Same-account checks,
idempotency keys and owner-only receipts handle interrupted delivery. Validation
errors preserve the local evidence for correction.

The reporting panel discloses local storage, sign-out clearing, quota/eviction
limits and the absence of guaranteed browser-closed delivery. Offline readiness
is visible. A generic public shell avoids cached account pages or stale CSRF
tokens, while locally bundled map references preserve location context. New
offline guidance is English pending translation. [Offline guide](OFFLINE_DRAFTS.md).

## Lower data use and appearance — 26 October 2026

New report and repair pictures are prepared locally, with visible size savings and a fallback for unsupported preparation. Full drafts preserve prepared blobs. Resident upload progress separates transferred bytes from server receipt. Automatic, Light and Dark choices are shared across portals, follow device settings when automatic, and persist in browser storage. Keyboard, focus, selected-state and sampled contrast checks cover narrow mobile through desktop; picture preparation blocks premature progression. [Implementation, language coverage and review limits](DATA_AND_ACCESSIBILITY.md).
