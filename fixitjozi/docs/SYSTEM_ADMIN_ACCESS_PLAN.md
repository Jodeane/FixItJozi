# System Administrator and legacy superuser access plan

## Current state

- No data migration grants System Administrator membership. Migration 0018 only
  creates the Team registry and links existing worker team keys to it; it leaves
  every user flag, role, report and assignment untouched. Migration 0019 changes
  model display labels only.
- `is_superuser` and `is_staff` continue to provide the existing COJ report
  operations for compatibility. They do not satisfy the System Administrator
  checks. Sensitive account, membership, security and audit views in Django's
  native admin require explicit System Administrator membership.
- Account and organisational management is in `/platform/`. An unmarked
  superuser remains a COJ operational administrator and retains `/admin/`, but
  cannot use the System Administrator workspace or native user/team governance.
- No existing superuser is demoted, deactivated, renamed or automatically
  marked. The code change makes no account mutations in the configured database.

## Controlled rollout for an installation

1. **Inventory privately.** Before deployment, identify every active and
   inactive Django superuser and staff account in the target database. Keep the
   inventory in the approved operational access register; do not put usernames,
   password data or database rows in this repository. Confirm each account's
   owner and intended purpose with the service owner.
2. **Classify without inference.** Mark each account as technical operator,
   COJ operational administrator, or protected recovery account. A superuser
   must not be classified as a System Administrator solely because it is a
   superuser. Accounts with unclear ownership remain unchanged and are escalated
   to the service owner.
3. **Establish technical access separately.** An active existing superuser
   bootstraps a dedicated, ordinary (non-staff, non-superuser) System
   Administrator account with the interactive `provision_system_admin create
   USERNAME --actor ACTOR --bootstrap` command. The command authenticates the
   actor, prompts for the new password twice, validates it, records membership
   and audit history, and does not print or store the password. For an existing
   intended operator account, use the explicit `grant` action instead.
4. **Verify recovery and separation before any future flag change.** Confirm
   the new operator can sign in at `/accounts/team/login/`, reach `/platform/`,
   manage staff and team configuration, and cannot access report-dispatch
   actions. Confirm an existing recovery superuser can still reach `/admin/`
   and the COJ report queue, while native User, Group, TeamMember and account
   audit routes are denied without explicit System Administrator membership.
   Retain the existing superuser until these checks pass and an owner has
   confirmed an additional recovery path.
5. **Preserve operations if a later demotion is explicitly approved.** Do not
   remove `is_superuser` from a legacy operational account as part of this role
   split. Before a separately approved change, ensure the account has the
   intended COJ `is_staff`/`TeamMember.role` state and team permissions, verify
   report operations and native admin access, and ensure a distinct tested
   recovery superuser remains. Apply the change to one named account at a time,
   record approval and audit evidence, then repeat the checks. The current
   application intentionally provides no bulk superuser-demotion operation.

## Verification evidence

Automated tests cover unmarked superuser denial from platform and native account
governance, explicit System Administrator access, System Administrator denial
from report operations/API updates, COJ denial from account/team management,
and preserved COJ report assignment. They do not make a production
classification decision for the target installation; that requires the private
inventory and service-owner confirmation described above.
