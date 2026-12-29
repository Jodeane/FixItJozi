# Johannesburg visual refresh

The shared public, resident, administrator and worker screens use yellow, black
and white, with blue accents from the supplied palette. Primary actions use
`#FFD758` and dark text; pale yellow `#FFF2A7` and sky `#BEDEFF` distinguish
supporting surfaces. Dark blue `#126277` keeps small links readable. Burgundy
`#930031` identifies errors. Status names and icons accompany colour cues.
Application SVG illustrations share the palette; third-party map colours retain
their original meaning.

Category cards, charts, status badges, map pins and legends use the same yellow,
sky, ink and grey family. Map preview/vector colours read the loaded CSS tokens
instead of keeping a separate JavaScript palette. Error states use burgundy with
lighter text on dark upload surfaces. Technical Django administration also has
the shared theme in light/dark modes and uses the same notification component;
printable asset labels load the shared tokens while preserving a black/white QR.

`core/static/css/brand.css` owns the shared colour tokens and the responsive
sign-in, filter and notification treatments. It loads after page styles. The
phone field, six OTP slots and primary action share their left/right edges.
The South African country chip is a visual label; accepted phone formats and
server validation are unchanged. OTP still uses one accessible real input for
paste, keyboard entry and autofill, with six decorative cells.

General action confirmations, server errors and sign-in errors use dismissible
notifications through `core/_toasts.html` and `js/toasts.js`. Success/info toasts
close after eight seconds; hovering, keyboard focus and a hidden tab pause the
timer. Errors/warnings require dismissal. Server text is escaped and dynamic
text uses `textContent`. Without JavaScript, server notifications remain visible
in document flow. Field validation and task-specific state, including recording,
approximate map locations and pending offline delivery, remain beside the task.
These messages must remain available while a resident completes or recovers it.

There are no Pause motion or Enable motion buttons. Home and How it works use
four distinct original SVG scenes: a neighbourhood/resident/worker hero, phone
photo capture, map location and road repair. The hero cycles through capture,
location and completion; each process card has its own illustrated action.
The scenes loop while visible, pause off-screen or on a hidden tab, and become
static when the device requests reduced motion, including changes made while
the page is open. These are decorative examples; actual report status still
comes from the report record. Community filters keep Sort by on one line.

Scene markup lives in `core/templates/core/scenes/`, with a shared palette and
timelines in `core/static/css/civic-scenes.css`. The design references are
[My Smart City](https://www.mysmart.city/) and
[Snap Send Solve](https://www.snapsendsolve.com/); their artwork is not bundled.
The site uses inline vectors and CSS, with no video download or remote animation
dependency. The GIF in ignored test results is a review artifact, not a site asset.

Residents can view and track logged reports, support them and record a community
observation. Repair feedback is a separate owner-only action available after
staff mark the report resolved. The owner can then confirm the repair or reopen
it. Open-report pages explain when that review will become available. The server
rejects early and non-owner submissions independently of the visible controls.

No schema migration is required. See [ITERATIONS.md](ITERATIONS.md) for actual
validation and [ERD.md](ERD.md) for the unchanged data model.

The next [data and accessibility update](DATA_AND_ACCESSIBILITY.md) extends the
shared palette to remembered Automatic/Light/Dark modes across all portals and
adds local picture preparation plus measured resident-upload progress.
