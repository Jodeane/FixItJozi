# User flow review

Reviewed on 24 October 2026 using resident and staff browser sessions with a separate temporary database. This review included refresh, invalid input, returning to saved reports and completing a repair confirmation. Application code was not changed during this review.

The app supports the main database operations, but its navigation, reporting steps and completion states need revision. Earlier successful workflow tests did not establish that the journey was clear or efficient.

## Findings

| Priority | Observed problem | Effect on the user | Required change |
| --- | --- | --- | --- |
| High | Refreshing after requesting an OTP repeats the POST and produces HTTP 429. Refreshing after one incorrect verification increases failed attempts from 1 to 2 without entering another code. | A normal browser action produces an error and can consume verification attempts. | Redirect to a stable GET screen after code requests. Prevent refresh from replaying verification attempts while preserving clear validation feedback. |
| Medium | The first report step shows a category dropdown, eight category buttons, subcategory, urgency, title and description. At a 375px width, Continue starts 1,843px down the page on a 900px viewport. | A nominally guided form still presents a large task at once. | Use one category control, show relevant subcategories and give each step a focused purpose. Keep the next action easy to find. |
| Medium | A four-character title, `Hole`, reaches Review and is rejected only on final submission. The location field says `Address (optional)` even though an address is needed when there is no coordinate pair. | Requirements become apparent after the user has already invested effort. Server validation can also require attaching evidence again. | Validate title length at the details step and explain the address-or-pin requirement directly beside location input. Keep server validation too. |
| Medium | The logo opens `/`, while Home opens `/home/`. The signed-in tracking screen presents reference entry and has no direct list of the resident's reports. | Users have to learn two home destinations and leave tracking to find their own reports. | Give signed-in users one personal starting point. Put My reports in the main navigation and make reference lookup a secondary option. |
| Medium | Review contains no Edit links and its progress indicators cannot be used to return to a completed step. | Correcting an early field requires stepping backwards through unrelated sections. | Add Edit actions for issue details, location and evidence, returning to Review after a correction. |
| Medium | The submission receipt has no main-content link to My reports and offers the owner a Support this report action. After Yes, it's fixed, the same question and both answer buttons remain visible. | The app does not clearly distinguish a finished action from the next available task. | Give receipts explicit View my reports and Report another issue actions. Show a confirmed-resolution state, with an explicit option to change that response if needed. |
| Medium | Staff work is below public statistics on Overview. Saving a queue update opens report details, ignoring the queue's supplied return destination. The model has an Assigned status but no assignee or responsible department. | Staff lose their place between reports, and assignment does not identify who should act. | Provide a dedicated staff queue with search/filtering, responsible-party assignment and return-to-queue behavior. Keep public statistics separate from the work queue. |
| Medium | Language selection is in the footer. Dynamic review labels and multiple validation/action messages remain English. | Users must find the selector after navigating the page, then encounter a mixed-language task. | Put language selection near the start of the experience and translate the complete reporting and recovery journey. |

Source locations: [login and report views](../accounts/views/resident.py), [report form](../core/forms.py), [reporting UI](../residents/templates/residents/report.html), [wizard behavior](../residents/static/residents/js/report.js), [navigation](../core/templates/core/base.html), [tracking](../core/templates/core/track.html), [report details](../core/templates/core/_report_details.html), [staff overview](../administration/templates/administration/dashboard.html).

## Proposed resident journey

1. Public home: explain the service and provide Report an issue and Browse community.
2. Sign in only when needed, with a safe OTP screen and return to the selected task.
3. Signed-in home: show My reports, recent updates and a prominent New report action.
4. Guided reporting: Category, Details, Location, optional Evidence, then Review with Edit actions. Related fields can be combined only if each resulting screen stays short.
5. Submission receipt: show the reference, current status, what happens next and direct links to the saved report and My reports.
6. My reports: select a saved issue without remembering a reference. Keep lookup available for other reports.
7. Repair confirmation: show a clear confirmed state after Yes, or a reopened state after Still needs attention.

## Proposed staff journey

Staff sign in → filtered work queue → inspect report → assign responsibility → record progress → request repair confirmation → close or reopen → return to the same queue position.

Assignment in this proposal is an internal project workflow. It does not imply municipal dispatch or an external integration.

## Evidence and limits

Browser captures and machine-readable observations are in the ignored `test-results/flow-audit` directory. The audit used a 1440px desktop viewport and a 375px mobile viewport. Third-party network requests were blocked, so manual location fallback was exercised; external map availability was not evaluated here. No resident usability study has been conducted, so the proposed navigation should be checked with representative users after implementation.
This document records the earlier prototype audit. The current implementation addresses the reporting wizard, OTP refresh recovery, staff responsibility and return-to-queue issues; see [DESIGN_REFRESH.md](DESIGN_REFRESH.md) for the current behavior and validation. It remains a historical problem inventory, not a claim that every finding is still present.


The later role-portal refactor changes source ownership while preserving the existing workflows and legacy URLs. See [ARCHITECTURE.md](ARCHITECTURE.md).
