# Platform console current-state captures

Capture matrix contains **72** screenshots. See `index.csv` for each image's URL, role, viewport, theme, and state.

All rows were generated from an isolated temporary SQLite database with synthetic accounts and records. Security, request-performance, application-error, recovery, privacy, incident, and release-evidence visuals use synthetic fixtures only to exercise rendering; all rows exist only in that temporary database. Passwords are generated at runtime, never printed, and are deleted with the temporary directory.

`loading` holds the destination document response and captures the browser during navigation; this checkout has no app loading skeleton. `error` injects an HTTP 500 response in Playwright and explicitly does not represent a FixIt Jozi error screen. `permission-denied` makes a direct request as a synthetic COJ Administrator, preserves the app's HTTP status, and replaces DEBUG request metadata with a privacy-safe capture body.

The governance and requirements pages are routed. One unmatched URL is recorded once with state `missing` as a controlled 404 reference.
