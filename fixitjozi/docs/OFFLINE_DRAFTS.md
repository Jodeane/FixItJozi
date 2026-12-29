# Full offline drafts and submission recovery

Open **New report** while connected and wait for **Offline reporting screen
prepared for this browser**. The report panel saves text, up to three pictures,
the recording/transcript and the selected address/pin in IndexedDB. **Save draft
now** waits for the write to finish. A saved indicator appears only after the
browser commits the data; quota or storage errors are visible.
Finish a recording before saving its audio. An in-progress recording is not a
durable clip, and the save panel asks you to stop recording before it confirms
that snapshot.

## Using a draft

- Return online and choose **Restore saved draft**, or reopen the reporting URL
  offline to use the prepared generic screen. Your saved files and location are
  restored. A previously submitted queue entry opens read-only for delivery
  recovery. Ordinary drafts remain editable.
- The resident home lists drafts stored in this browser. The report panel also
  links to local drafts. **Save full draft & exit** waits for saving before
  navigating. Language changes also wait for the saved draft when needed.
- A registered-asset draft has a separate key and keeps its asset context/pin.
  Its live registry entry is rechecked when sending. An unknown QR asset must
  first be opened online. General, asset and report-edit drafts stay separate.
- An edit draft preserves downloaded original pictures/recording alongside new
  files. Removing/replacing a saved picture retains its server key for edit
  validation. Saved asset identity/location remain governed by existing rules.

Drafts belong to the locally active account. They are not synced between devices
or browsers. They contain user text and media, not OTPs, passwords, JWTs or CSRF
tokens. Signing out clears local drafts. Switching accounts cannot automatically
submit an earlier account's queue, and account changes pause older open tabs.
This is device storage, not encryption against someone with access to the same
browser profile or developer tools. Keep the device secure when storing photos.

**Protect local storage** requests persistent storage where supported. Permission
may be declined, and clearing site data still removes drafts. Browser eviction,
private-mode restrictions, unavailable storage or closing before a write commits
can lose unsaved work. Keep original important photos. A browser without local
storage support can still use the normal connected reporting form; it explicitly
does not promise offline saving.

## Sending and recovery

Press **Send report** after review to create an explicit, durable pending send.
Saving a draft alone never authorizes submission. While the reporting screen is
open, a pending send checks connectivity, the currently signed-in account and its
receipt before posting the saved snapshot. Sign-in and CSRF data are obtained
fresh online rather than persisted with the draft.

```mermaid
flowchart TD
  Edit[Edit draft] --> Save[Browser commits full snapshot]
  Save --> Send[User presses Send]
  Send --> Queue[Pending send kept on device]
  Queue --> Account[Check connection and account]
  Account -->|Same signed-in account| Receipt[Check server receipt]
  Account -->|Offline or signed out| Wait[Keep draft and request reconnection or sign-in]
  Wait --> Account
  Receipt -->|Already received| Done[Show saved report and clear local draft]
  Receipt -->|No receipt| Post[Send same snapshot and UUID]
  Post -->|Confirmed response| Done
  Post -->|Response lost or temporary failure| Queue
  Post -->|Rejected fields or access| Correct[Keep files and show error for correction]
  Correct --> Edit
```

A lost response does not imply that the server failed. The receipt is checked
before retrying; the same UUID is reused, and queued contents stay fixed while
delivery is uncertain. Repeated attempts therefore acknowledge the original
report rather than creating a second one. A short browser-side lease reduces
overlapping attempts from different tabs. The server remains the authority.

Pending sends resume on reconnection or when their reporting screen is reopened.
Retries use bounded delays and a visible **Check delivery & retry** action. They
do not depend on Background Sync and do not guarantee sending while the browser
is closed. A new-report receipt uses `Report.submission_key`; a committed owner
edit records `ReportEditReceipt` in the same transaction as the edit/history.
Replayed edits return the receipt without applying their changes again, even
when the team has since assigned the report.

Validation, retired assets, permission failures and evidence errors keep the
local files for correction. Receipt checks are authenticated, owner-only and
never cached. Discarding a local copy or signing out does not withdraw a report
already received by the server.

## Offline screen and maps

The service worker caches an explicit list of public static files and a generic
English reporting screen. It never caches authenticated HTML, account pages,
API replies or uploaded media. Media in a draft is stored separately in
IndexedDB. There is no cached administrator/worker workspace or cached sign-in.

Only reporting/edit navigation and the resident home can fall back to that
generic screen when the network fails. Real HTTP access errors and redirects
remain authoritative. The cached screen contains no account-specific content or
CSRF token. Client code selects only the locally active account's draft and
checks the actual signed-in account again before submission.

Offline page loading needs a supporting secure context: HTTPS or local development
on localhost/loopback. See the [Service Worker documentation](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API).
IndexedDB stores structured data and blobs; see [Using IndexedDB](https://developer.mozilla.org/en-US/docs/Web/API/IndexedDB_API/Using_IndexedDB).
Address lookup, sign-in and server transcription still require a connection.
The local Midrand road reference layer remains available after preparation;
there is no bulk tile download or complete offline street-map package. GPS
availability depends on the device/browser, and a saved pin can be used directly.

## Storage and code ownership

| Store/table | Contents |
| --- | --- |
| IndexedDB `drafts` | Account-scoped key, text/location, file blobs and names, saved-photo keys, asset context, stable submission UUID, draft/delivery state, revision and temporary lease. |
| IndexedDB `meta` | Locally active account key/role and a non-secret logout marker. |
| Cache Storage | Generic public shell and fixed static assets, versioned with the service worker. |
| `ReportEditReceipt` | UUID, owning user, report and receipt timestamp; no draft content or credentials. |

`core/static/js/offline-store.js` owns transactional device storage and
cross-tab account-clear messages. `offline-client.js` prepares the service
worker, account context and home draft list. `residents/static/residents/js/drafts.js`
owns snapshots, restore, queue states and delivery. Photo/recorder components
provide blob export/restore methods. `residents/offline_views.py` renders only
the public shell and service-worker manifest. The reporting wizard still owns
its existing validation and review steps.

Migration `0014_reporteditreceipt` adds edit acknowledgements. The updated
[ERD](ERD.md) documents the server relationship; browser stores are described
above because they are not Django database tables. Record future changes in
[ITERATIONS.md](ITERATIONS.md), regenerate ERDs after model changes and run
`manage.py export_erd --check`.

## Verification

```powershell
..\.venv\Scripts\python.exe manage.py test core.test_offline
..\.venv\Scripts\python.exe tools\offline_smoke.py
```

The browser check uses an isolated database/media directory. It tests real
offline reload with three photos, a recording and coordinates; an accepted POST
whose response is deliberately lost; receipt recovery without another create
POST; offline edits with saved-photo replacement; missing/different accounts;
storage quota errors; sign-out clearing; and the public-only cache allowlist.
No physical device, private browsing guarantee or browser-closed delivery is
claimed by these checks. New offline guidance is English pending translation.
