# Midrand experience update

Implemented in the existing Django app, using saved records and the existing authentication flow.

| Requested improvement | Working behavior | HCI connection |
| --- | --- | --- |
| Consistent visual design | Shared yellow, black and white colours with blue accents, consistent cards and controls, original SVG icons throughout; no emoji controls. | Consistency and recognition |
| Personalised home | Account-saved neighbourhood selection, own open reports, repairs awaiting review, local issues and dated updates on the resident's own reports. Preference changes affect only that account. | Relevance, recognition over recall |
| Jozi Pulse | Dedicated Midrand map with filters, grouped nearby pins, report links, counts, accessible list and refresh. Locally bundled Leaflet and an attributed vector reference layer support tile-service failures. | Visibility, accessibility and graceful recovery |
| Nearby duplicates | At Category, suggest open reports in the same category within 150 metres of a pin. Without coordinates, match the selected neighbourhood and explicitly state that distance is unknown. Support/open an existing report or continue with a separate report. Suggestions never create or merge tickets. | Error prevention and user control |
| Proof of Repair | Staff attach a validated after-photo and explanation. The report shows before/after evidence, an audit entry and a pending resident confirmation. Owners can confirm or reopen. | Evidence and meaningful feedback |
| Clearer tracking | Five displayed milestones: saved, assigned, in progress, marked resolved and resident confirmed. Only recorded/reached stages receive dates; skipped stages are not invented. Repair attempts have separate versions, so older confirmation cannot validate new evidence. | Accurate system status and trust |
| Home animations | Finite illustration/route/icon animations, one-time section reveals and small hover responses. Motion automatically respects the device's reduced-motion setting; no manual motion controls are displayed. Content remains available without animation. | User control and accessibility |

## Try the additions

1. Sign in locally using the terminal OTP and open Home. Save a Midrand neighbourhood, refresh and confirm the choice remains.
2. Open Jozi Pulse, change the area/category/status and select a pin or **Show on map**. Explore with street tiles blocked to check the reference layer and retry control.
3. Begin a report near an existing open report in the same category. At Category, either support/open that issue or continue. Full offline drafts retain text, location, pictures and recordings on the same device; see [OFFLINE_DRAFTS.md](OFFLINE_DRAFTS.md).
4. As staff, open a report and use **Record the completed repair** with an after-photo and explanation. As the reporting resident, compare the evidence and confirm or reopen it.
5. Record another repair attempt. The previous evidence stays in history and fresh resident confirmation is needed. A status-only resolution remains clearly distinguished from one with a repair photo.
6. On the public home, use the device's reduced-motion preference. The same links and content remain available.

Actual municipal receipt, repair dispatch and promised deadlines are not implied. Marked-resolved states are project staff records; only the reporting resident can provide resident confirmation. Real SMS and public deployment retain the requirements documented in [DEPLOYMENT.md](DEPLOYMENT.md).

See [MAPS.md](MAPS.md) for free-service usage and availability limits, and [API.md](API.md) for machine-readable map, duplicate and repair data.
