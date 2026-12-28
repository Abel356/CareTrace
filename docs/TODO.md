# December 29, 2026

## Verify download refusal when the approval audit timestamp differs

Add one fresh synthetic case to `pnpm run smoke:packet-download`. Approve
the packet and match the web attachment to the CLI export. In the disposable
SQLite demo, move only the matching approval event's timestamp forward one
second. Preserve the event ID, actor, saved approval and packet digest.
Restore the update guard in the same transaction.

Verify that the preview retains the digest and hides the link. Require 404
without an attachment at the original URL. Check the edited database checksum
across reads and confirm cleanup. Run the smoke command locally and verify
the hosted smoke step and production build.
