# CareTrace

CareTrace is an AI-assisted inspection-readiness workspace for Ontario long-term-care teams.

It maps versioned regulatory obligations to policy passages and evidence requests while keeping
citations, uncertainty, reviewer decisions, and human approval visible throughout the workflow.

CareTrace is a discovery-stage product hypothesis. It does not provide legal advice, certify
compliance, assess residents, or replace qualified clinical, privacy, or legal review.

## Initial scope

- Ontario long-term-care infection prevention and control (IPAC)
- Public regulatory sources and inspection reports
- Synthetic or explicitly authorized de-identified policies
- Source-grounded obligation maps, document-coverage reviews, and evidence checklists
- Human-reviewed Markdown or PDF exports with an audit trail

See [the product requirements](docs/PRD.md), [architecture](docs/ARCHITECTURE.md),
and [the next session plan](docs/TODO.md).

## Development

Install Python 3.13 (or let uv manage it), uv 0.13.9 or a later 0.13 release,
Node.js 24, and pnpm 11.25.0. PostgreSQL 17 is the target for persistence development.

```sh
pnpm run setup
pnpm run lint
pnpm run typecheck
pnpm run test
pnpm run build
uv run --locked pre-commit install
uv run --locked pre-commit run --all-files
```

The lockfiles are generated with `uv lock` and `pnpm install --lockfile-only`.

Run `pnpm run dev:api` from the repository root, then open `http://127.0.0.1:8000/docs`.
The API exposes `/livez` for process liveness, `/readyz` for service readiness, and
`/api/v1/build` for the installed API version. Local development can run without a
database. When a database URL is configured, readiness also checks database connectivity.

To enable the fictional IPAC citation demo, set `CARETRACE_ENABLE_SYNTHETIC_IPAC=true`
in the local `.env` file. In development or test, call
`GET /api/v1/synthetic/ipac/citations?q=checklist&as_of=2026-06-01`.
The demo uses a case-insensitive substring search within each passage. Citation offsets
are half-open Unicode code point ranges within the stored section, and the effective
end date is exclusive. Fixture URLs use the reserved `.invalid` domain.

Verify the retained Ontario e-Laws IPAC passages from the repository root after setup.

```sh
uv run --locked --offline python -m caretrace_api.public_snapshot corpus/ontario/220246/v28
uv run --locked --offline python -m caretrace_api.public_snapshot corpus/ontario/220246/v29
```

The command checks the retained UTF-8 bytes, historical period, and exact citation spans.

To query these snapshots from a local checkout, set `CARETRACE_ENABLE_PUBLIC_IPAC=true`
in `.env` and run the API in development or test. Try
`GET /api/v1/public/ipac/citations?q=surveillance&as_of=2025-06-30`
and repeat with July 1 to see the version and source link change. A `protocols`
query returns both curated subsections in the version covering the selected date.
The lookup searches the verified passages for the version covering the requested date.
Version v28 covers June 27–30, 2025, with subsections 102 (2) and (3).
Version v29 covers July 1–31, 2025, with subsections 102 (2) and (3).
Uncovered dates, overlapping coverage for the requested date, unmatched queries,
and unavailable or invalid snapshots return `insufficient_evidence`. The route is
disabled in production.

Run the offline synthetic policy comparison from the repository root after setup.

```sh
uv run --locked --offline python -m caretrace_api.synthetic_coverage --as-of 2025-07-01 --example direct
```

Choose `direct`, `partial`, `unrelated`, or `ambiguous` to compare one bundled
synthetic policy with the provisional obligation for s. 102 (2) (a). The JSON
includes the selected historical version, the exact source citation, each
searched policy excerpt, and any supporting policy spans. Offsets are half-open
Unicode code point ranges within the stored source section or policy text. The
assessment timestamp is fixed demo metadata so the output is reproducible.

Replace July 1 with June 30 to select v28. Dates without verified coverage
return `insufficient_evidence`. The coverage labels describe synthetic document
evidence for human review. The command takes a fixture name and a date.

Set `CARETRACE_ENABLE_SYNTHETIC_COVERAGE=true` before starting the API in
development or test to run the same comparison over HTTP.

```sh
curl 'http://127.0.0.1:8000/api/v1/synthetic/ipac/coverage?as_of=2025-07-01&example=direct'
```

The endpoint accepts one `YYYY-MM-DD` date and one of the four bundled example
names. It returns the CLI's JSON, including `insufficient_evidence` for dates
outside verified coverage, and returns HTTP 422 for invalid query parameters.
Production leaves the route disabled even if the flag is set.

To use the same comparison in the browser, set
`CARETRACE_ENABLE_SYNTHETIC_COVERAGE=true` in `apps/web/.env.local` and restart
the development web server. Keep the API flag enabled and open **Policy
comparison**. Choose a bundled example and try June 30 or July 1, 2025 to
see the exact clause, its historical link, and the searched policy passages.
The panel distinguishes insufficient evidence from an unavailable API.
Production leaves the panel disabled.

See `.env.example` for the request-size limit and explicit host and browser-origin
allowlists. Production requires an explicit host list and HTTPS origins. Error responses
carry a server-generated request ID, which also appears in the structured request log.

To initialize persistence, set `CARETRACE_DATABASE_URL` using `.env.example` as a
template, then run `pnpm run db:migrate`. PostgreSQL requires the server's pgvector
extension files and a migration role able to install the extension. Use a separate,
lower-privilege connection for the running API. SQLite is supported for local testing.

### Prepare a synthetic packet in one offline run

From the repository root after setup, choose a new SQLite file in an existing
directory. The demo applies the migrations, records the bundled synthetic
policy and evidence reviews, and prepares the provisional packet.

```powershell
New-Item -ItemType Directory -Force artifacts | Out-Null
$db = "artifacts/synthetic-demo-$([guid]::NewGuid()).sqlite"
$demo = uv run --locked --offline python -m caretrace_api.synthetic_demo `
  --database $db | ConvertFrom-Json
$tenant = $demo.tenant_id
$assessment = $demo.original_assessment_id
$digest = $demo.content_sha256
```

The command prints the tenant, original assessment, and content digest as JSON.
It refuses to reuse an existing database. Use `draft-packet` below to inspect
the provisional content and verify the digest before recording a separate
`approve-packet` decision. Export requires that recorded approval. The following
sections also show each manual review step as a separate workflow.

### Preview the prepared synthetic packet over HTTP

From the terminal where you prepared the demo, point the local API at the
server-side SQLite file and start it.

```powershell
$env:CARETRACE_SYNTHETIC_PACKET_DATABASE = (Resolve-Path -LiteralPath $db).Path
pnpm run dev:api
```

In a second terminal, set `$tenant` and `$assessment` from the demo receipt's
`tenant_id` and `original_assessment_id`, then request the provisional packet.

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/api/v1/synthetic/ipac/packet?tenant_id=$tenant&assessment_id=$assessment"
```

The preview returns the same content, exact citation, and digest as
`draft-packet`. The API opens the configured demo file read-only. Unknown scope
or evidence that fails verification returns `404`. A missing or unreadable
configured database returns `503` for the demo scope. The route is disabled
until the path is configured and is available only in development and test.

### View the prepared packet in the local workspace

Keep the configured API running. In a second terminal, start the local web app
with the preview enabled.

```powershell
$env:CARETRACE_ENABLE_SYNTHETIC_PACKET_PREVIEW = "true"
pnpm run dev:web
```

Open [Packet preview](http://127.0.0.1:3000/synthetic-packet) from the workspace
and enter the demo receipt's `tenant_id` and `original_assessment_id`. The page
shows the provisional packet, reviewed evidence item, exact historical quote,
versioned citation link, and the same SHA-256 digest as `draft-packet`. The page
and workspace link require the flag in development or test. The web app uses
`CARETRACE_API_ORIGIN` when the API runs on a different origin.

After [recording approval](#approve-the-exact-synthetic-packet), submit the same
IDs again. A matching receipt shows the approved digest, reviewer ID, UTC
decision time, and audit event ID and sequence. Select **Download approved
Markdown** to save `approved-packet.md`. The web app asks the API to verify the
approval again at download time and serves the same bytes as `export-packet`.
If the evidence has changed, the download reports that no verified approval
matches. If the API is unavailable, try again after restarting it.

### Smoke test the approved packet download

After `pnpm run setup`, run this from the repository root with any existing
CareTrace Next.js development server stopped.

```powershell
pnpm run smoke:packet-download
```

Each case creates a fresh synthetic SQLite demo and runs FastAPI and Next.js
on loopback ports. All three cases check refusal before approval and byte-for-byte
parity with the CLI export after approval. A saved checklist edit changes the
digest in the first case. The second removes the matching approval audit event.
The third changes only that event's actor to a different synthetic reviewer
and verifies the saved approval. Both audit cases restore the SQLite guard
in the same transaction, check that the digest stays the same and verify that
the preview hides the link.
The original download URL must return 404 without an attachment in every case.
Read-only requests must preserve the SQLite checksum. Each case cleans up
both services and its temporary demo on success or failure.

The provisional content remains visible when no matching approval is available
or the receipt lookup fails.

If the preview reports insufficient evidence, check the two IDs and the API's
configured demo file. An unreachable API or unreadable configured database
shows an unavailable message.

### Record a synthetic review in SQLite

Run this example from the repository root in PowerShell after setup. The CLI
reviews the bundled ambiguous surveillance comparison for July 1, 2025.
Use a fresh local database and synthetic reviewer details for this demo.

```powershell
New-Item -ItemType Directory -Force artifacts | Out-Null
$db = "artifacts/synthetic-review-$([guid]::NewGuid()).sqlite"
$env:CARETRACE_DATABASE_URL = "sqlite+pysqlite:///$db"
pnpm run db:migrate
$reviewer = [guid]::NewGuid().ToString()
$receipt = uv run --locked --offline python -m caretrace_api.synthetic_review --database $db record `
  --reviewer-id $reviewer --label 'no supporting passage found' `
  --reason 'The bundled wording does not document implementation.' | ConvertFrom-Json
uv run --locked --offline python -m caretrace_api.synthetic_review --database $db show `
  --assessment-id $receipt.decision.original.id
```

The receipt includes both labels, the reviewer UUID, UTC decision time,
reason, audit sequence, and exact source and policy evidence. For `partially
addressed` or `addressed in document`, supply `--supporting-excerpt-id` for each
supporting passage. Find those IDs under `searched_excerpts` in the offline
comparison for `--example ambiguous --as-of 2025-07-01`. Each original has one
override. `show` reopens the saved receipt with a read-only SQLite connection.

### Draft one cited evidence checklist item

Use the migrated database and review receipt from the preceding example.

```powershell
$tenant = $receipt.policy.tenant_id
$assessment = $receipt.decision.original.id
uv run --locked --offline python -m caretrace_api.synthetic_checklist `
  --database $db --tenant-id $tenant --assessment-id $assessment draft
uv run --locked --offline python -m caretrace_api.synthetic_checklist `
  --database $db --tenant-id $tenant --assessment-id $assessment show
```

The item asks for the home's documented surveillance protocol and starts in
`needed`. Its receipt includes the reviewed assessment ID, rationale, exact
historical citation, and source provenance. `show` opens SQLite read-only.
Each reviewed assessment supports one draft. A repeated `draft` returns an
error and leaves the existing item and review history intact.

### Assign the saved checklist item

Use the same local database, tenant, and assessment. Supply synthetic UUIDs
for the owner and for the person recording the assignment.

```powershell
$owner = [guid]::NewGuid().ToString()
$actor = [guid]::NewGuid().ToString()
uv run --locked --offline python -m caretrace_api.synthetic_checklist `
  --database $db --tenant-id $tenant --assessment-id $assessment `
  assign --owner-id $owner --actor-id $actor
uv run --locked --offline python -m caretrace_api.synthetic_checklist `
  --database $db --tenant-id $tenant --assessment-id $assessment show
```

The assignment moves the item from `needed` to `in_progress` and keeps its
reviewed assessment and exact citation. Both commands return `assignment_event`
with the actor UUID, UTC timestamp, and tenant audit sequence. Repeating the
assignment returns an error and preserves the first owner and audit event.

### Submit synthetic evidence for review

Use the owner UUID from the assignment and the bundled fictional protocol
reference `synthetic-surveillance-protocol-v1`.

```powershell
uv run --locked --offline python -m caretrace_api.synthetic_checklist `
  --database $db --tenant-id $tenant --assessment-id $assessment `
  submit --actor-id $owner --evidence-reference synthetic-surveillance-protocol-v1
uv run --locked --offline python -m caretrace_api.synthetic_checklist `
  --database $db --tenant-id $tenant --assessment-id $assessment show
```

The receipt shows `ready_for_review`, the reference, the original assignment,
and `submission_event` with the owner as actor, UTC time, and tenant audit
sequence. The reviewed assessment and exact historical citation travel with the
item. A separate `show` reopens the same receipt read-only. Each assigned item
accepts one submission and is ready for a reviewer to assess the evidence.

### Record a review of the submitted evidence

Use a synthetic reviewer UUID distinct from the owner and give a reason for
the review.

```powershell
$reviewer = [guid]::NewGuid().ToString()
uv run --locked --offline python -m caretrace_api.synthetic_checklist `
  --database $db --tenant-id $tenant --assessment-id $assessment `
  review --reviewer-id $reviewer --reason "Checked the fictional protocol against the cited provision."
uv run --locked --offline python -m caretrace_api.synthetic_checklist `
  --database $db --tenant-id $tenant --assessment-id $assessment show
```

Both commands return the same `reviewed` item with its submitted reference,
original assignment, exact citation, and provenance. The item records the
reviewer, reason, and UTC time. Its `review_event` records the reviewer and
tenant audit sequence. A repeated review returns an error and preserves the
first decision. The receipt records an evidence review for the synthetic
workflow.

### Draft a provisional inspection-readiness packet

Use the same database, tenant, and assessment after the checklist item reaches
`reviewed`.

```powershell
uv run --locked --offline python -m caretrace_api.synthetic_checklist `
  --database $db --tenant-id $tenant --assessment-id $assessment draft-packet
```

The command opens SQLite read-only and prints JSON with `status` set to
`provisional`, the `PacketContent`, and its `content_sha256`. The content carries
the reviewed item, the scheduled review date, and the exact historical citation
and source provenance. The packet ID derives from the saved review event, which
also supplies the packet creation timestamp. Reopening the saved item produces
the same draft and digest. The hash covers the `content` object serialized as
UTF-8 JSON with sorted keys, no extra whitespace, and unescaped Unicode. A
separate recorded approval bound to that digest is required before export.

### Approve the exact synthetic packet

After reviewing the provisional content, set `$digest` to the `content_sha256`
shown by `draft-packet`. Use the same database, tenant, and assessment.

```powershell
$packetReviewer = [guid]::NewGuid().ToString()
uv run --locked --offline python -m caretrace_api.synthetic_checklist `
  --database $db --tenant-id $tenant --assessment-id $assessment `
  approve-packet --content-sha256 $digest --reviewer-id $packetReviewer `
  --reason "Reviewed the synthetic checklist and its historical citation."
uv run --locked --offline python -m caretrace_api.synthetic_checklist `
  --database $db --tenant-id $tenant --assessment-id $assessment show-packet-approval
```

`approve-packet` rebuilds the draft and saves the approval and tenant audit event
in one SQLite transaction. A mismatched digest or repeated approval returns an
error. `show-packet-approval` opens the file read-only and verifies that the saved
content, digest, reviewer, and UTC approval time agree with the current draft
and the audit history. Both commands print the approval receipt for the
synthetic workflow.

### Read the approval receipt over HTTP

With the [local packet API](#preview-the-prepared-synthetic-packet-over-http)
running against the same SQLite file, use the same tenant and original
assessment IDs after recording the approval.

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/api/v1/synthetic/ipac/packet/approval?tenant_id=$tenant&assessment_id=$assessment"
```

The GET returns the `show-packet-approval` receipt, including the approved
packet, `packet.approval.packet_sha256`, the reviewer and UTC decision time in
`packet.approval.review`, and the matching `export_approved` audit event. The
route opens the configured database read-only in development and test. It
returns 404 when the approval cannot be verified for the requested scope, 422
for invalid query parameters, and 503 when the database is unavailable.

### Export the approved synthetic packet as Markdown

Use the same database, tenant, and assessment after recording the approval.
In PowerShell 7.4 or later, redirect the Markdown bytes to a local file.

```powershell
uv run --locked --offline python -m caretrace_api.synthetic_checklist `
  --database $db --tenant-id $tenant --assessment-id $assessment `
  export-packet > approved-packet.md
```

`export-packet` opens SQLite read-only and verifies the saved approval against
the current draft and audit event before writing UTF-8 Markdown to stdout.
The provisional packet records the approver, evidence review, and exact
historical quote with its source URL, version, effective interval, retrieval
time, and offsets. The displayed digest identifies the approved canonical JSON
content. Separate exports from the same saved receipt produce identical bytes.
Missing approval, mismatched scope, or invalid evidence returns a diagnostic
on stderr and leaves stdout empty.

### Download the approved Markdown over HTTP

With the [local packet API](#preview-the-prepared-synthetic-packet-over-http)
running against the approved demo, pass its tenant and original assessment IDs.

```powershell
curl.exe --fail --silent --show-error --output approved-packet.md `
  "http://127.0.0.1:8000/api/v1/synthetic/ipac/packet/markdown?tenant_id=$tenant&assessment_id=$assessment"
```

The development and test route opens SQLite read-only. It returns the same
UTF-8 bytes as `export-packet` as an attachment with `Cache-Control: no-store`.
An unapproved packet, mismatched scope, or changed evidence returns 404. Invalid
query parameters return 422, and an unavailable database returns 503.

### Verify a saved synthetic Markdown packet

Use the same database, tenant, and assessment that produced the file.

```powershell
uv run --locked --offline python -m caretrace_api.synthetic_checklist `
  --database $db --tenant-id $tenant --assessment-id $assessment `
  verify-packet approved-packet.md
```

`verify-packet` revalidates the saved approval and its audit event, regenerates
the expected Markdown in memory, and reports an exact byte match on stdout.
Edits, changed line endings, missing files, and invalid approval evidence
produce a diagnostic on stderr and a nonzero exit status. The selected
Markdown file and SQLite database are opened read-only.

Run `pnpm run dev:web` in another terminal and open http://127.0.0.1:3000.
The web server reads the API readiness endpoint. For a different API origin, copy
`apps/web/.env.example` to `apps/web/.env.local` and set `CARETRACE_API_ORIGIN`.
To open the public citation panel, also set `CARETRACE_ENABLE_PUBLIC_IPAC=true` in
`apps/web/.env.local` and restart the development web server. Enable the same flag
for the API as described above. In **Citation lookup**, enter `surveillance` or
`protocols` and select June 30 or July 1, 2025 to see the matching passages and links.

Run `pnpm run contracts:generate` after changing OpenAPI and `pnpm run contracts:check`
to detect stale TypeScript contracts.

## Status

Repository foundation and discovery work are in progress.
