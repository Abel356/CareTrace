# December 28, 2026

## Verify download refusal when the audit reviewer conflicts with the approval

Add an isolated case to `pnpm run smoke:packet-download`. Approve a fresh
synthetic packet and verify the download against the CLI export. In the
disposable SQLite demo, change only the matching approval event's actor ID
to a different synthetic reviewer. Preserve the event ID, saved approval,
packet digest and SQLite audit guards.

Verify that the preview retains the digest and hides the link, and that the
original URL returns 404 without an attachment. Check the edited database
checksum across reads and verify cleanup. Run the smoke command locally and
confirm the hosted smoke step and production build pass.
