# December 27, 2026

## Verify download refusal after an approval audit event is removed

Extend `pnpm run smoke:packet-download` with a separate disposable synthetic
case. Approve a fresh packet, confirm its download works, then remove only
the matching `export_approved` audit event. Keep the packet digest unchanged
so the check isolates the missing audit record from stale evidence.

Verify the preview hides the link and the original download URL returns 404
without attachment headers. Check that reads preserve the edited SQLite file
and that both services and the demo directory are cleaned up. Run the command
locally and confirm the hosted smoke step and production build pass.
