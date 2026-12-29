# December 30, 2026

## Reject ambiguous packet approval history

Use a fresh synthetic SQLite demo to test two export approval audit events
for the same tenant and packet. Keep the saved approval and digest intact.
Give the second event a distinct ID and sequence and keep the audit head
consistent. Confirm that the original download matched the CLI export first.

Check the preview and saved URL for a controlled refusal. If the lookup
raises a multiple-row error, handle it as an unverified approval and add
a regression test. Require the original digest, no download link and 404
without an attachment. Verify read-only checksums, cleanup and hosted CI.
