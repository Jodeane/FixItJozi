# Platform console current-state captures

Capture matrix contains **281** screenshots. See `index.csv` for each image's URL, role, viewport, theme, and state.

All rows were generated from an isolated temporary SQLite database with synthetic accounts and records. The Security Events chart uses synthetic seven-day failed-sign-in and OTP counts solely to exercise chart rendering; these rows exist only in that temporary database. Passwords are generated at runtime, never printed, and are deleted with the temporary directory.

`loading` holds the destination document response and captures the browser during navigation; this checkout has no app loading skeleton. `error` injects an HTTP 500 response in Playwright and explicitly does not represent a FixIt Jozi error screen. `permission-denied` makes a direct request as a synthetic COJ Administrator, preserves the app's HTTP status, and replaces DEBUG request metadata with a privacy-safe capture body.

The governance URL is missing from the current URL configuration and is recorded once with state `missing`.
