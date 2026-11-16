# Lower data use, accessibility and appearance

Residents and repair teams prepare pictures on their own device before upload.
JPEG, PNG and WebP sources up to 20 MB are supported by the enhanced controls.
Preparation limits the long edge to 1600 pixels, preserves decoded camera
orientation and tries a quality-80 JPEG on a white canvas. A smaller result is
used; already smaller originals are retained. Source files on the device are
unchanged. Converted copies discard original metadata; server image validation
and sanitising still run independently.

Every submitted picture must remain within the existing 5 MB server limit.
Unsupported types and oversized sources receive actionable feedback. If canvas
preparation is unavailable, an original within the server limit can still be
sent, with an explicit notice. Without enhancement, native uploads retain the
5 MB limit. Existing saved report evidence is retained without recompressing or
resending it; replacement pictures use the same preparation flow. No remote
compression service receives residents' pictures.

Gallery cards show prepared size and percentage/byte savings when smaller.
Preparation has an announced busy state and blocks progression until complete;
replacing/removing a picture and the three-picture maximum still apply. Shared
repair uploads use the same processor and preparation feedback. Compressed blobs
and their original-size metadata are saved in full offline drafts.

Resident submissions show measured transfer progress, followed by a separate
waiting-for-server-confirmation message. Progress never means the report has
been received. The existing durable submission key and receipt check recover
interrupted or unknown outcomes before another upload is attempted. A failed
transfer keeps the draft. Native repair forms announce sending, then use the
server's normal confirmation/error page; they do not display a simulated percent.

## Appearance

The header appearance control offers **Automatic**, **Light** and **Dark**.
Automatic follows the device setting, including changes while the page is open.
An explicit choice is saved in browser storage, restored before styles paint,
and shared between tabs and public/resident/worker/administrator screens.
Blocked storage allows a working current-page choice without persistence.
Preferences are device/browser specific and contain no account data.

Themes share yellow actions and the same status meanings. Surfaces, fields,
links, notices, evidence controls, charts and locally drawn maps adapt through
shared tokens. Map layers update without losing pins when appearance changes.
Uploaded images and third-party street tiles preserve their content. Printable
QR labels keep paper-friendly light backgrounds and black/white codes.
Technical Django administration uses the same preference and control.

`js/theme.js` applies appearance; `css/themes.css` defines dark tokens and
interaction refinements. First-party styles use semantic foreground/surface
fallbacks so light mode remains available without JavaScript.

Dark mode separates neutral page, card, raised-menu and inset-control surfaces.
Large supporting panels use charcoal; yellow is reserved for actions and small
accents. Decorative borders stay subtle while inputs/focus keep stronger
boundaries. `tools/dark_mode_smoke.py` checks ordinary surfaces and actual hover,
selection, menu, error, OTP and mobile navigation states as well as light-mode
recovery. Screenshots are reviewed alongside the measured checks.

## Accessibility and language review

- Appearance uses labelled native radio controls, keyboard operation, an Escape
  return to its trigger and visible focus. Field labels/error descriptions,
  native required state, OTP paste/autofill and reduced-motion support remain.
- Photo controls announce preparation and validation; progress has a visible
  label and a native progress element. Status announcements are throttled to
  roughly ten-percent steps. Field/offline errors stay beside their task.
- Input boundaries and focus rings are stronger. Selected steps keep dark text
  on yellow; dark worker navigation, notices and toast surfaces were reviewed.
  A forced-colour check covers accessible input focus and the appearance control.
- Browser checks sample normal text at a minimum **4.5:1** contrast across primary
  actions, links, labels, headings, badges, worker jump links and active report
  steps. These checks cover 320, 375, 820 and 1440px layouts. They are a targeted
  review, not a full WCAG conformance or screen-reader certification.
- All eleven text-language catalogues are audited against **600** marked messages.
  English covers 600. Afrikaans, isiZulu, isiXhosa, Sepedi, Sesotho and Setswana
  cover 516 each, with 84 explicit English fallbacks. siSwati, Tshivenda, Xitsonga
  and isiNdebele cover 387 each, with 213 fallbacks. Automatic/Light/Dark labels
  have draft translations in all ten translated catalogues. New preparation and
  appearance guidance is marked for translation; missing copy falls back to
  English rather than being counted as translated. Existing unmarked staff and
  offline guidance is outside these catalogue counts.

Fluent-speaker review, intended-resident usability sessions, physical low-memory
phones and assistive-technology testing remain necessary. No actual picture's
data-saving percentage is promised; it depends on its size and content.

## Repeat the checks

From the project directory, run `..\.venv\Scripts\python.exe tools/data_accessibility_smoke.py`.
It uses temporary data and checks theme persistence/cross-tab/device changes,
keyboard operation, blocked storage, sampled contrast, picture preparation,
orientation, native repair evidence, actual offline restoration and real upload
completion. Existing resident, staff, offline, theme and production scripts cover
the surrounding workflows. See [ITERATIONS.md](ITERATIONS.md) for recorded results.

No database migration is required. The shared model and ERD are unchanged.
