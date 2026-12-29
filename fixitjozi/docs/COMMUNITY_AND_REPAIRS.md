# Community verification and repair-team workspace

## Neighbour observations

On a report, a signed-in resident other than its original reporter can choose
**I have seen this issue too**. They can refresh that observation or withdraw it.
The page shows the aggregate count and latest date, without listing identities.
This is independent of support votes and the original reporter's repair feedback.

An observation counts for 30 days and only for the current `resolution_version`.
Recording a new repair starts a new version; old observations remain stored but
do not describe the newer repair. One person counts once per report and version.
The app records an account's observation, without checking physical presence,
requiring GPS, or claiming verified residency. Deactivated accounts do not count.

If a report is marked resolved and has current neighbour observations, the public
page shows the disagreement and the administrator queue flags it for review.
The **Neighbour reports after repair** queue filter shows these cases. An admin
can reopen the report with a public explanation or record a subsequent repair.
Observations never automatically change status, priority, support, or reporter
confirmation. Workers cannot reopen a completed job themselves.

Writes use CSRF protection and shared service validation. The saved repair
version is checked under a report lock so an older page cannot submit an
observation against a newly recorded repair. Role changes and assignments are
checked on the server, including direct requests.

## Mobile repair workspace

`/worker/` shows the signed-in worker's assigned queue, ordered by admin-assessed
priority and then age. Search by title, reference or address, filter job status,
or expand **Show jobs on a map**. The map covers the current page (up to ten jobs),
not the entire search result. Jobs without valid coordinates stay in the list.

**Open job** goes to `/worker/reports/{reference}/`, containing:

- Location map, written address, approximate-pin guidance and an Open map link.
- Original pictures, description, recording/transcript and the latest repair.
- Recent neighbour observations and a repair-review notice when applicable.
- Progress notes and an after-photo repair form, with a rear-camera hint on
  mobile devices. Both use the existing shared report services and validation.
- Job history and a link to the public community report.

The map uses the existing local Leaflet bundle, OpenStreetMap tiles and local
Midrand road fallback. Marker popups use text nodes, not untrusted HTML. No map
key or new external service is required. Network connectivity is still needed
to load the website and save updates; there is no offline upload queue.

Only the currently assigned worker can open a job's workspace; other assignments
return 404. Shared community reports remain public. Update endpoints recheck the
assignment when saving, prohibit worker priority/assignment changes, and require
repair evidence for completion. Invalid submissions retain the worker view and
field errors. Completed jobs show a confirmation state instead of update forms.

## Schema and validation

Migration `0012_communityverification` adds the observation table and its unique
constraint. No separate user or report tables are created for the worker app.
The [ERD](ERD.md) includes the new table. [ITERATIONS.md](ITERATIONS.md) records
the changes and validation; regenerate diagrams with `manage.py export_erd`.

Run `manage.py test core.test_verification workers` for targeted permissions and
workflow checks, and `tools/team_smoke.py` for OTP neighbour observation, admin
review, worker map, assignment and repair flows in Edge. Browser checks block
external services to exercise the local map fallback.
