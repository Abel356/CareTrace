# December 15, 2026

## Read a recorded synthetic packet approval through the local API

Add an opt-in GET route for the prepared synthetic SQLite demo in development
and test. Reuse the validated `show-packet-approval` workflow with the tenant
and original assessment IDs. Return the saved packet digest, reviewer, decision
time, and matching audit event from a read-only connection.

Verify receipt parity with the CLI on a freshly approved demo and unchanged
database bytes. Cover missing approval, foreign scope, stale content, missing
audit evidence, and production exclusion. Regenerate the TypeScript contract
in its own commit.
