# December 17, 2026

## Serve the approved synthetic packet Markdown from the local API

Add a read-only Markdown GET under the existing opt-in development and test
packet routes. Reuse the CLI export renderer and approval and audit validation.
Require the same demo tenant and original assessment IDs, and serve the exact
UTF-8 export as an attachment with `Cache-Control: no-store`.

Verify byte-for-byte CLI parity after approval, refusal before approval and
for foreign scope or changed evidence, production exclusion, and an unchanged
SQLite file. Regenerate the TypeScript contract in an isolated commit.
