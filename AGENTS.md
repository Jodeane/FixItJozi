# Maintaining FixIt Jozi

The resident, administrator and worker portals share one Django project and database.
Keep role permissions in the shared policies and services, and enforce them on the
server as well as in forms. Residents describe issues; only administrators assess
priority. Workers act on assigned reports.

The user requested an ERD that stays current with every iteration:

- Record each completed iteration in `fixitjozi/docs/ITERATIONS.md`, including its
  behavior changes, migrations (or no schema change), and actual validation.
- After changing a model, create the migration and run `python manage.py export_erd`
  from `fixitjozi`. Review `docs/ERD.md` and the generated `docs/erd/` artifacts
  alongside the migration. Generated files are maintained by `core/erd.py`.
- Run `python manage.py export_erd --check` when validating an iteration, even if
  it does not change the schema. A failure means the diagram must be regenerated.
- Keep the diagram and iteration log with the implementation. Do not include
  credentials, OTPs, tokens or database row contents in documentation or output.
