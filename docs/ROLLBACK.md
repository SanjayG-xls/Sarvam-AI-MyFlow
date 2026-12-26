# Rollback

- Baseline known working commit is `b5092fa`. Revert a faulty release in a new commit. Preserve shared history.
- Keep the GitHub Pages demo available during a backend incident.
- Remove the reviewer token and provider key from the hosted environment, then restart the service to disable live access. Assess the provider ledger before restoring access.
- Preserve SQLite data and the session signing key together during backup and restore. Restoring an older snapshot can roll back application records and local spending reservations. Reconcile against Indus before any new live call.
- A production datastore migration is pending. Take a backup and verify restoration before applying any future public schema migration.
