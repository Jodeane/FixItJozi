# FixIt Jozi

A Django community reporting app focused on Midrand neighbourhoods. Residents sign in with a phone verification code, submit infrastructure issues, follow their own reports, and support reports from neighbours. Project staff can publish dated status updates and residents can confirm a repair or reopen an unresolved issue.

This is an independent university project. Reports stay in this app; it has no municipal dispatch integration. Local verification codes appear in the server terminal. An optional Twilio adapter supports SMS when configured; real delivery requires a provider account and verification.

## Application structure

One website now contains separate Django apps for **residents**, **administration** and **workers**, with shared **accounts** and **core** apps. The portals are `/resident/`, `/administration/` and `/worker/`. Each has its own views, namespaced URLs and layout while sharing the same reports, database and authentication. Older URLs still work. See [ARCHITECTURE.md](fixitjozi/docs/ARCHITECTURE.md) for ownership and extension rules.

## Run locally on Windows

Use Python 3.12 or newer. From the repository folder, run these PowerShell commands:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r .\fixitjozi\requirements.txt
Set-Location .\fixitjozi
..\.venv\Scripts\python.exe manage.py migrate
..\.venv\Scripts\python.exe manage.py runserver
```

Open **http://127.0.0.1:8000/**. Keep that terminal open to see verification codes. The runtime dependencies are Django 6.0.9, Pillow 12.3.0 and WhiteNoise 6.12.0; Node.js is not required. The public home and `/how-it-works/` pages introduce the Midrand service with original illustrated reporting steps.

On subsequent runs, start from the repository folder:

```powershell
Set-Location .\fixitjozi
..\.venv\Scripts\python.exe manage.py runserver
```

## Try the complete workflow

1. Choose **Sign in**, enter a South African mobile number such as `082 123 4567`, and request a code. Accounts are created after successful verification; an email address and password are not required.
2. Find the six-digit code in the Django terminal, then enter it in the same browser. Codes expire after two minutes. Resending requires a 60-second wait; five incorrect attempts invalidate a code. Phone and IP request limits also apply.
3. Choose **Report an issue**. Follow the Photo, Location, Category, Details and Review screens. A photo is optional; supply a description, photo or voice note and an address or coordinates. Use **Edit** in Review to correct a section, then send the report to receive a reference number.
4. Open **Home → My reports** to select the report without remembering its reference. Tracking by reference, community search, filters, support votes, and share links use saved database records.
5. Use a staff account to assign an internal project team and responsible staff member, mark the report assigned, in progress or resolved and add a public explanation. As the reporting resident, confirm the repair or choose **Still needs attention** to reopen it.

Reports, votes, accounts and updates persist in `fixitjozi/db.sqlite3`. Uploaded evidence is stored in `fixitjozi/media/`. Both are ignored by Git.

## Optional sample reports

From the `fixitjozi` application folder, stop the server or use another terminal:

```powershell
..\.venv\Scripts\python.exe manage.py seed_demo
```

This adds six clearly labelled `[Demo]` Midrand example reports for exploring the community and overview pages. Running it again does not duplicate the examples. It does not create user or staff credentials.

## Local voice transcription

Browser speech recognition can provide live text. For the free local server fallback, run these commands from the `fixitjozi` application folder once:

```powershell
..\.venv\Scripts\python.exe -m pip install -r requirements-transcription.txt
..\.venv\Scripts\python.exe tools\setup_transcription.py
```

This downloads the multilingual Whisper Tiny model into the ignored `.models` directory. Restart Django afterwards. Audio is transcribed locally after recording if browser recognition fails, or when **Transcribe recording** is selected. No paid key is required. Transcripts remain editable; language and accent accuracy require review. See [REPORTING_UPDATE.md](fixitjozi/docs/REPORTING_UPDATE.md).

## Staff access

Administrator and worker accounts sign in at **http://127.0.0.1:8000/accounts/team/login/**. Administrators manage users and assign reports; workers see **My jobs** and can update only their assigned work. Worker repairs require an after photo and a note, followed by resident confirmation. See [USER_ROLES.md](fixitjozi/docs/USER_ROLES.md).

For local demonstration accounts, run from the `fixitjozi` application folder:

```powershell
..\.venv\Scripts\python.exe manage.py setup_team
```

This creates `fixit-admin` and `fixit-worker` once and writes generated initial passwords to the ignored `test-results/team-accounts.txt` at the repository root. Both accounts must change their password at first sign-in. Repeating setup preserves existing accounts and passwords. The command is restricted to development mode.

For your own initial administrator or a production installation, run:

```powershell
..\.venv\Scripts\python.exe manage.py createsuperuser
```

Follow the prompts to choose credentials, then use team sign-in. The administrator workspace is **http://127.0.0.1:8000/administration/** and **Users & team** creates further accounts. Django administration remains available at **http://127.0.0.1:8000/admin/**. Workers cannot enter it. Resident OTP accounts cannot publish staff updates.

The latest [reporting update](fixitjozi/docs/REPORTING_UPDATE.md) adds a changing three-picture gallery, recorder and transcript, address autocomplete, a visible Sign out action and revocable JWT cookies. Run migrations when updating an older checkout.

## Language and access

The searchable header language picker offers the 11 spoken South African languages: English, Afrikaans, isiZulu, isiXhosa, Sepedi, Sesotho, Setswana, siSwati, Tshivenda, Xitsonga and isiNdebele. It remembers the choice in a browser cookie. All have translated navigation and sign-in controls. Some new gallery, recorder and address guidance remains English pending translation. The ten translation catalogues are drafts awaiting fluent-speaker review. Of 600 marked messages, English covers all; Afrikaans, isiZulu, isiXhosa, Sepedi, Sesotho and Setswana cover 516 each (84 English fallbacks), while siSwati, Tshivenda, Xitsonga and isiNdebele cover 387 each (213 fallbacks). New preparation, appearance, category and location guidance is explicitly queued for translation; the three theme choices have draft labels in all ten translated catalogues. [Measured coverage](fixitjozi/locale/coverage.json) records the exact counts. User-written reports and staff notes are not translated; some unmarked guidance and administration screens remain English. See [controls and languages](fixitjozi/docs/CONTROLS_AND_LANGUAGES.md) for scope and review tasks.

The layout supports mobile screens, keyboard navigation, visible focus, labelled fields and status messages. Reporting and tracking have usable server-rendered fallbacks when JavaScript is unavailable. Maps require an internet connection; a typed address or manual coordinates work without a map. Browser location and voice recording depend on browser support and permission, with typed transcripts and descriptions as alternatives. Address suggestions run while typing, and known neighbourhoods can provide labelled approximate pins.

Text drafts are saved on the current browser and device. Restore a draft and submit it while online; background submission is not implemented. Photos and voice recordings must be attached again after restoring a draft or correcting a server validation error. A locally hosted app's share links are reachable only from a device that can access that server.

## Checks and translation updates

From the `fixitjozi` application folder:

```powershell
..\.venv\Scripts\python.exe manage.py check
..\.venv\Scripts\python.exe manage.py test
..\.venv\Scripts\python.exe tools\compile_translations.py
..\.venv\Scripts\python.exe tools\check_translations.py --write
```

The translation compiler uses the Python standard library, so GNU gettext is not required. Edit `locale/<language-code>/LC_MESSAGES/django.po`, compile, audit, then restart the server to load updated catalogues. When adding marked source messages, run `tools/extract_messages.py` and translate or explicitly document missing entries in that language's `omitted.json`. Browser verification may use the optional `requirements-dev.txt` dependencies.

To repeat the browser workflow with an installed Microsoft Edge browser:

```powershell
..\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
..\.venv\Scripts\python.exe tools\browser_smoke.py
```

This checks real terminal-code login, OTP typing and paste, drag/drop file cards, all 11 language choices, reporting, tracking, voting, staff updates, reopening and mobile layouts. It uses a temporary database and upload directory, blocks external services to check fallbacks, and saves screenshots under the ignored `test-results/browser` folder.

## API and deployment

The same reports are available through a versioned JSON API at `/api/v1/`, documented at `/developers/` and in [API.md](fixitjozi/docs/API.md). Session authentication, CSRF protection, input validation, pagination and UUID submission keys protect the shared reporting flow. Public responses omit phone numbers and internal account identifiers. Midrand address search uses an optional, cached Photon/OSM integration, with manual entry available when it fails.

The latest [experience update](fixitjozi/docs/EXPERIENCE_UPDATE.md) adds an account-saved neighbourhood home, [Jozi Pulse](http://127.0.0.1:8000/pulse/), nearby matching reports and before/after repair evidence. Staff mark a repair; the reporting resident confirms it as a separate stage. New repair attempts require fresh confirmation. The public home uses original icon/route animations with automatic reduced-motion support.

The [visual refresh](fixitjozi/docs/VISUAL_REFRESH.md) uses yellow, black and white with blue accents across all portals. Phone/code fields align with their actions, community sorting stays on one line, and action feedback uses dismissible toasts. Field errors and offline delivery state remain beside their controls. Residents can follow logged issues; only the original reporter can review a repair after staff mark it resolved.

`tools/theme_smoke.py` checks the actual shared colours across public and role pages, map pins/legends, notification safety and technical administration. The [data and accessibility update](fixitjozi/docs/DATA_AND_ACCESSIBILITY.md) adds local photo preparation, measured resident-upload progress and remembered Automatic/Light/Dark choices across all portals. `tools/data_accessibility_smoke.py` checks size reduction, camera orientation, prepared offline blobs, keyboard use, stored/device preferences, blocked storage and sampled text contrast at four screen widths.

`tools/dark_mode_smoke.py` checks the neutral dark surface hierarchy and rendered hover, menu, selection, error and OTP states, plus mobile sign-out, keyboard skip links and light-mode recovery.

Maps use locally bundled Leaflet, free OpenStreetMap tiles and a local attributed road reference layer for tile outages. No key is required. See [MAPS.md](fixitjozi/docs/MAPS.md) for availability, data and licensing details. This fallback is not a complete offline app.

Local development defaults to `DJANGO_DEBUG=true` and `OTP_DELIVERY_BACKEND=console`. Production configuration includes secure cookies, HTTPS redirects, a Content Security Policy, WhiteNoise static files, optional PostgreSQL and a Twilio SMS adapter. Install `requirements-prod.txt` for Waitress and PostgreSQL support. See [DEPLOYMENT.md](fixitjozi/docs/DEPLOYMENT.md) and `.env.example` for configuration; environment files are not loaded automatically. Live hosting, HTTPS, real SMS delivery and PostgreSQL still need setup and verification. Console OTP delivery refuses to run with debug disabled.

`tools/production_smoke.py` verifies production templates and static files under Waitress with temporary data. The automated suite currently has 228 passing tests, including administrator-only priority assessment, repair-review permissions and ERD freshness checks; `tools/browser_smoke.py` covers the resident lifecycle and `tools/team_smoke.py` covers administrator assignment and worker repairs, with desktop, tablet and narrow mobile layouts.

Proposed differentiating features are recorded in [PRODUCT_DIRECTION.md](fixitjozi/docs/PRODUCT_DIRECTION.md). Nearby report suggestions and repair evidence are now implemented; the document distinguishes these from future additions.

See [HCI improvements](fixitjozi/docs/HCI_IMPROVEMENTS.md) for the design decisions and their relationship to the supplied reports.

Jodeane Kyle Bee · 202408335

## Priority assessment and database diagrams

Residents describe an issue; administrators assess Low, Medium or High. New
reports start as **Awaiting assessment**. Workers and resident corrections
preserve the assessment. Assessment metadata and history identify when an admin
set it, while public tracking keeps staff account identities private.

The [ERD and full data dictionary](fixitjozi/docs/ERD.md) are generated from the
Django models. Open the [reporting/roles diagram](fixitjozi/docs/erd/reporting.svg)
or [authentication/operations diagram](fixitjozi/docs/erd/access.svg) directly.
From `fixitjozi`, run `python manage.py export_erd` after model changes and
`python manage.py export_erd --check` during validation. Each iteration is
recorded in [ITERATIONS.md](fixitjozi/docs/ITERATIONS.md).

## Community verification and repair-team workspace

Neighbours can now record, refresh or withdraw a recent **still-here** observation
on someone else's report. Observations count once per person and repair attempt
for 30 days. A repaired issue with current observations appears in the admin's
**Neighbour reports after repair** queue. Support votes and reporter confirmation
stay separate; observations do not automatically reopen a report.

The worker portal at `/worker/` has job search, status filters and a map of jobs
on the current page. **Open job** provides location, original evidence, repair
comparison, progress/repair forms and history in one mobile workspace. Workers
can open and update only their current assignments. Maps reuse the local road
fallback and need no new API key.

See [feature scope and workflows](fixitjozi/docs/COMMUNITY_AND_REPAIRS.md), the
[updated ERD](fixitjozi/docs/ERD.md), and [iteration 002](fixitjozi/docs/ITERATIONS.md).

## Administrator analytics and QR assets

Administrator navigation now includes **Analytics** and **Assets & QR**.
Analytics show current team/staff workloads, age bands, oldest reports, recurring
report patterns and recorded mean/median resolution times. The reporting period
does not hide older open work; missing completion dates are explained and excluded
from timing calculations.

Register a public streetlight, bin or facility, select its map location and
download its QR SVG or printable label. Scanning opens the asset page; after OTP,
the report wizard uses the registered identity/location and saves a snapshot.
Retiring an asset keeps its QR page and existing reports available while stopping
new asset reports. Generate permanent labels from the site's public address.

The [feature guide](fixitjozi/docs/ANALYTICS_AND_ASSETS.md) explains definitions,
setup and limits. The [ERD](fixitjozi/docs/ERD.md) and
[iteration 003](fixitjozi/docs/ITERATIONS.md) document the new schema. The browser
check `tools/insights_smoke.py` independently decodes the generated QR and follows
it through sign-in and submission; install `requirements-dev.txt` to repeat it.

## Full offline drafts

The reporting panel saves text, up to three photos, voice recording/transcript
and location in this browser. Wait for the saved indicator and offline-screen
readiness. Restore on return, or reopen the prepared reporting screen offline.
Press Send to queue a reviewed report; pending sends recover when the screen is
open/reopened and connected to the same account. Receipts and stable UUIDs handle
lost responses without duplicate reports or repeated edits.

Local drafts are not server-received reports. Browser storage can be cleared or
lost, and closing the browser does not guarantee background sending. Signing out
clears local drafts. Offline reload needs HTTPS or localhost in a supporting
browser. See [OFFLINE_DRAFTS.md](fixitjozi/docs/OFFLINE_DRAFTS.md) for the workflow,
privacy, storage limits, API and tests. `tools/offline_smoke.py` exercises real
offline reload and lost-response recovery using isolated data.
