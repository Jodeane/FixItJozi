# A distinct purpose for FixIt Jozi

The first priorities below are now implemented as nearby report suggestions, versioned repair evidence and Jozi Pulse. Further neighbourhood-specific analytics and the later ideas remain proposed work. See [EXPERIENCE_UPDATE.md](EXPERIENCE_UPDATE.md) for the current behavior. Use the visual clarity of the reference services while building a reporting experience grounded in Midrand.

**Positioning:** a shared record of Midrand's neighbourhood issues, where residents can see what was reported, support the same problem and check whether a repair helped.

## Implemented foundations

| Priority | Feature | Resident benefit and current scope | HCI principle |
| --- | --- | --- | --- |
| 1 | Already reported nearby? | After selecting category and location, suggest open reports in that category within roughly 150 metres. Show location, date and status; offer **Support this report** or **Continue with my report**. Suggestions are advisory because two issues can be close together. Use the existing saved reports and support votes; do not merge or suppress automatically. | Error prevention, recognition over recall, user control |
| 2 | Evidence of a repair | Let authorised staff attach an after photo and a public explanation. Show original and repair evidence with dates. Keep the existing reporter confirmation/reopen action. Distinguish **Staff marked resolved** from **Reporter confirmed fixed**. | Visibility of system status, feedback and trust |
| 3 | Jozi Pulse and neighbourhood home | Filter the shared picture to places such as Vorna Valley, Noordwyk or Ivory Park. Show actual open issues, oldest waiting reports and resident-confirmed repairs. Date the metrics; show an empty state when data is insufficient. | Match with the real world, meaningful feedback |

## Community verification and repair work

Community verification and the mobile repair-team workspace are now implemented.
Neighbours can record recent still-here observations independently of support or
reporter feedback; repaired reports with observations are flagged for admin
review. Workers have an assigned-job map and a dedicated job screen with location,
evidence, progress and repair controls. See [COMMUNITY_AND_REPAIRS.md](COMMUNITY_AND_REPAIRS.md)
for limits, permissions and the observation expiry/repair-version rules.

## Administrator analytics and QR reporting

These features are implemented: administrator workload/ageing/pattern analytics
with recorded resolution-time samples, and a project asset registry with printable
QR labels and location-bound reporting. They do not claim verified municipal
inventory or infer completion dates. [Feature guide](ANALYTICS_AND_ASSETS.md).

## Lower data use and accessible appearance

Local picture preparation, size-saving feedback, resident upload progress and full offline drafts are implemented. Automatic/Light/Dark preferences are remembered across portals and tabs, with keyboard and sampled contrast checks. Language coverage is audited with explicit English fallbacks. [Feature scope and remaining review](DATA_AND_ACCESSIBILITY.md).

## Later, after the main flow is reliable

- **Follow an issue:** residents opt in to updates on a shared report; reuse one issue record rather than creating duplicates. Start with in-app unread updates. SMS needs explicit consent, preferences, provider configuration and delivery handling.
- **Landmark-friendly reporting:** support descriptions such as “opposite the clinic” alongside a pin. Use verified local landmarks when available. Existing voice notes and typed-address fallbacks provide a foundation.
- **Accessibility issues as reportable problems:** blocked pavements, damaged crossings or inaccessible shared facilities, supported by clear categories and descriptions rather than collecting residents' sensitive personal information.

Keep the local illustration style and language clear and welcoming. Test language and terminology with intended Midrand residents; available translations need fluent-speaker review. Public pages must distinguish project staff from municipal departments and should promise only behavior the app actually provides.

## Evaluate the difference

Ask residents to find an existing issue, support it, create a genuinely separate issue, identify who last updated a report and distinguish a marked repair from a confirmed repair. Record task completion, unnecessary duplicate submissions and misunderstandings about status. Measure whether these additions make the service easier to use; do not equate more features with a better experience.
