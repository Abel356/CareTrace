# December 19, 2026

## Add a repeatable smoke check for the approved Markdown download

Add one command that prepares a fresh synthetic SQLite demo and starts FastAPI
and the opt-in Next.js preview on loopback. Check that the web route refuses the
unapproved packet, then record CLI approval for its exact digest and compare the
downloaded attachment byte for byte with `export-packet`.

Verify the same link refuses requests after changing the saved evidence in the
disposable demo. Check that reads preserve the SQLite checksum and that the
command cleans up the temporary demo and services on success or failure.
