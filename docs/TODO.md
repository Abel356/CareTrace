# December 10, 2026

## Prepare a synthetic packet for human approval in one offline run

Add a demo setup command that initializes a fresh local SQLite database and
runs the existing bundled surveillance workflow through the reviewed checklist
and provisional packet draft. Print the tenant ID, original assessment ID,
and draft content digest for a separate `approve-packet` invocation. Reject a
database path that already exists.

Verify the printed digest matches `draft-packet` in a separate process. Confirm
the database contains the four existing audit events and export is refused
until approval is recorded. Then exercise the existing approval, export, and
saved Markdown verifier commands on that demo database.
