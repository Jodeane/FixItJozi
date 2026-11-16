# Reporting, location and sign-in update

The report form now uses a three-picture gallery, a recorder with an editable transcript, and address suggestions beside the map. A labelled Sign out button is visible in the header on desktop and mobile. The reporting workspace is wider on desktop; location fields and the map use separate columns, then stack on phones.

## Pictures

Select or drop up to three JPEG, PNG or WebP pictures, at most 5 MB each. The first selection changes the upload panel into a compact add-another control. At three pictures it changes to a full state. Every thumbnail has Replace and Remove actions. Edits count saved and newly selected pictures together; deleting or replacing one picture preserves the others. The saved report and API detail expose the gallery. The server validates and re-encodes every new picture.

The gallery says Ready to send until the report is saved. It does not show a false instant-upload success. Browser-local text drafts do not retain pictures or recordings. Server validation errors require selecting pictures again. Existing primary photos remain compatible with `photo_url` and repair comparisons; additional pictures use `ReportPhoto` records.

## Recording and transcription

The website has no audio-file chooser. Record, stop, listen back, discard or record again. The recorder limits duration to two minutes and file size to 10 MB. Browser SpeechRecognition supplies a live transcript when available, and the reporter can review or edit the text before sending. The transcript is saved with the report and appears on report details. It also survives text-draft restoration.

Transcription support varies by browser and language. A supported browser may send speech to its recognition provider; the recorder explains this before the action. When speech recognition or microphone permission fails, the UI reports that state and accepts a typed transcript or description. Recording can still work when transcription is unavailable. A local server fallback uses Faster Whisper Tiny on the CPU when browser recognition fails; it can also be requested with Transcribe recording. This fallback does not send audio to an external service. It enforces the duration and byte limits before model inference, permits one active transcription at a time and retains CSRF/authentication checks. A cancel action keeps the recording and typed text. Text edited while recognition is running is preserved. Once the model has been downloaded, server inference works without an external transcription service. The website still needs a connection to its server. The tiny model does not provide reliable recognition for every language or accent. See [MDN SpeechRecognition](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition). Automated speech-result checks use a mock recognition service; audio recording itself uses Edge's synthetic microphone. The actual local engine was separately checked with a Windows-generated speech fixture and correctly recognised a pothole outside a clinic. Actual speech accuracy still needs testing on target phones. Install `requirements-transcription.txt`, run `tools/setup_transcription.py` once and restart the server to enable the local fallback on a fresh checkout. The model stays under the ignored `.models` directory. See [Faster Whisper](https://github.com/SYSTRAN/faster-whisper).

## Addresses and map reports

Address suggestions start after four characters and an 850 ms pause. Earlier requests are cancelled and late responses ignored. Arrow keys and Enter select suggestions. The map previews the first match, while selecting a suggestion confirms it. Changing the address clears the previous pin. GPS and manual placement remain available. Pressing Enter in address search searches or selects instead of unexpectedly advancing the wizard.

Search uses cached Photon requests with a shared rate gate and a labelled local OSM road/place fallback. The public provider has no availability guarantee; production traffic needs a suitable provider or hosted Photon. [Photon documentation](https://github.com/komoot/photon).

When a neighbourhood is known but no exact pin is selected, the app can use its local area reference. Approximate pins are labelled and drawn with a dashed outline in Jozi Pulse. Approximate locations use neighbourhood duplicate matching; they never claim an exact distance. The enhanced reporting flow requires a selected pin or a known neighbourhood before continuing. Address-only API and no-JavaScript submissions remain supported and can be explicitly unlocated.

Legacy reports without coordinates caused the empty map. The repair command can add labelled area estimates for recognisable neighbourhoods:

```powershell
..\.venv\Scripts\python.exe manage.py repair_report_locations
```

It leaves unknown locations unresolved rather than inventing a house position. All unlocated reports remain in the Pulse list with a missing-location count. The owner can use Edit report while the report is logged; staff can correct coordinates in administration. The community map includes up to 500 matching pins across list pages. Jozi Pulse retains the Midrand scope for located reports and includes unlocated reports for correction.

## JWT sign-in

Phone OTP verification now issues signed JWTs through PyJWT: a ten-minute access cookie and an absolute seven-day refresh cookie. Both are HttpOnly and SameSite=Lax, and Secure outside development. Expiry, issuer, audience, type and signature are checked using a fixed HS256 algorithm. Claims contain account/session identifiers, not phone numbers. The signing key is derived separately from Django's secret key.

A `JWTSession` record supports immediate revocation. Active account state and the account authentication hash are checked, so deactivation or password changes invalidate access. An expired access cookie is renewed using the refresh cookie without extending the seven-day session. Refresh tokens are reusable within that absolute session lifetime, rather than rotated on every page request; this avoids concurrent-request races. Sign out revokes the session and deletes both cookies. A copied token pair cannot authenticate after revocation. Tokens are never stored in localStorage.

All cookie-authenticated writes retain CSRF checks, including sign-out. The Django admin keeps its staff session login. The JSON API accepts the same JWT cookies; this is not a public OAuth or bearer-token issuance service. Production still needs HTTPS and a configured SMS provider. Implementation follows [PyJWT claim validation](https://pyjwt.readthedocs.io/en/stable/usage.html).

Migration `0008` adds gallery records, transcript text, location accuracy and JWT revocation sessions. Apply migrations before starting an updated checkout. Live SMS, transcription accuracy on real phones and production hosting remain separate verification tasks.
