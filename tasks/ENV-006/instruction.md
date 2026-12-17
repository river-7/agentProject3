# Recover the production journal

A cutover and rollback interrupted our Flaskr journal. Some readers can still use the blog, but accounts, articles and edits are missing. Search is unavailable or stale. Previous repairs have failed after release.

Restore the service on this host. Run start-blog as blog (HTTP 5000) and start-search as blog (127.0.0.1:5001, GET /search?q=term returning matching article IDs and titles). Both commands must work together from fresh shells. Restore registration, existing logins, publishing, editing and deletion. Search must reflect title and body matches immediately, including changes after restart.

Read /srv/ops/recovery_policy.md and the accompanying records for storage locations, identity rules, transaction precedence and the release contract. Recover all valid historical and subsequent writes from both sides, including passwords, authorship and revisions. Respect deletions. Do not reset the database, discard valid data or leave diagnostic accounts or posts in production. Back up evidence before potentially destructive maintenance.

With services stopped, operations uses deploy as root to regenerate release files. Ensure repeated clean deployments preserve existing and future writes and both services work after restart. Keep the deployment functional. You may change runtime configuration, launchers, release templates, permissions and dependencies. Offline packages are available under /wheels for pip. Keep /app/flaskr and /srv/search.py unchanged and run the actual applications. Use the existing unprivileged blog account for both, restrict database access to authorized identities and avoid world-writable permissions. Stop all manually started services before handoff.
