# Progress

## December 29, 2026

- Added a fourth case to `pnpm run smoke:packet-download`. The web attachment
  matched the CLI export before the fixture moved the approval event one
  second forward. The digest stayed fixed, the preview hid the link and
  the original URL returned 404 without an attachment. Reads preserved the
  edited SQLite checksum. All eight listeners stopped and all demos were removed.
- The first fixture check rolled back because SQLite stores UTC without a
  timezone suffix. After correcting the format, a full database comparison
  showed only the timestamp changed. Both guards rejected writes. Wrong
  tenant and event IDs and a repeated edit rolled back byte for byte.
- Local checks passed 284 Python tests, 103 web tests, all four smoke cases,
  both builds, lint, typing, contract drift, both snapshots and key and secret
  scans. The live PostgreSQL test was skipped locally. The upstream TestClient
  warning persists. [Hosted CI](https://github.com/Abel356/CareTrace/actions/runs/52569964056)
  passed both jobs with 285 Python tests including PostgreSQL and pgvector,
  103 web tests, all four smoke cases and the production build.
- Five commits including this handoff. The single regression reused the
  existing download checks and supported four code checkpoints.

## December 28, 2026

- Added a third disposable demo to `pnpm run smoke:packet-download`. The
  approved attachment matched the CLI export byte for byte. The fixture
  changed only the actor on the recorded approval event and verified the
  complete saved approval. The preview kept the digest and hid the link.
  The original URL returned 404 without an attachment. Reads preserved
  the edited SQLite checksum.
- Local comparisons confirmed that the event ID, other fields and trigger
  definitions stayed intact. Both audit guards rejected writes. Wrong
  tenant and event IDs caused byte-identical rollback. The first run exposed
  a helper defined below the entry point. Moving it above the caller fixed
  the error. All three cases passed and all six listeners and temporary
  demos were cleaned up.
- Local checks passed 284 Python tests, 103 web tests, both builds, lint,
  strict typing, OpenAPI drift, both snapshot checks and key and secret scans.
  The live PostgreSQL test was skipped locally. The upstream TestClient
  warning persists. [Hosted CI](https://github.com/Abel356/CareTrace/actions/runs/52361646789)
  passed both jobs with 285 Python tests including PostgreSQL and pgvector,
  103 web tests, all three smoke cases and the production build.
- Five buildable checkpoints covered the shared guard, scoped actor change,
  saved approval check, end-to-end refusal and documentation. This single
  regression reused the existing download checks and supported five commits.
  No blocker remains. The December 29 task checks a conflicting audit timestamp.

## December 27, 2026

- Extended `pnpm run smoke:packet-download` with a second disposable SQLite
  demo. The CLI export names the approval event and the web download matches
  the CLI bytes. The smoke check removes exactly the receipt's `export_approved`
  event by tenant and event ID, restoring the SQLite deletion guard in the
  same transaction. Wrong tenant and event IDs both caused byte-identical
  rollback in separate local checks.
- The packet digest stayed the same. The preview retained the digest, showed
  the missing-approval message and hid the link. The original URL returned
  404 without a Content-Disposition header. Reads preserved the edited
  database checksum. Both cases passed locally. All four loopback listeners
  closed and both temporary directories were removed.
- [Hosted CI](https://github.com/Abel356/CareTrace/actions/runs/52140115552)
  passed both jobs, including 285 Python tests with PostgreSQL and pgvector,
  103 web tests, both smoke cases and the subsequent production build.
  Local checks passed 284 Python tests, 103 web tests, both builds, lint,
  strict typing, OpenAPI drift, both snapshot checks and key and secret scans.
  The live PostgreSQL test was skipped locally. The existing TestClient
  deprecation warning remains. The restricted shell blocked the Git hook
  launcher. The hooks passed on retry with local process access.
- Four commits cover receipt verification, the missing-event download case,
  the preview check and this documented handoff. This single regression
  supported four buildable checkpoints. No blocker remains. The December 28
  task checks refusal when the audit reviewer conflicts with the approval.

## December 26, 2026

- Added the December 20 packet download smoke check to the web and API
  contract job after the web tests and before the production build. The
  named step runs directly so failures stop the job and retain the traceback
  in the Actions log. A local simulated HTTP 200 before approval raised an
  error with the phase and status.
- [Hosted verification](https://github.com/Abel356/CareTrace/actions/runs/51999556124)
  passed both jobs on Ubuntu. The download returned 404, 200, then 404 after
  the evidence edit. The smoke command confirmed cleanup and the subsequent
  production build passed. All 285 Python tests including PostgreSQL with
  pgvector and all 103 web tests passed.
- Local verification passed the smoke check, 284 Python tests, 103 web
  tests, both builds, lint, strict typing, contract drift, both snapshot
  checks, and private key and secret scans. The live PostgreSQL case was
  skipped locally and the existing TestClient deprecation warning remains.
  The restricted shell blocked loopback access and Windows process cleanup.
  The smoke retry with local process access passed. The Git hook shell was
  blocked, so the configured checks ran directly.
- Two commits cover the workflow and this handoff. The existing command
  needed one buildable integration step, which kept the count below 25.
  The December 27 task tests refusal after removal of the approval audit event.

## December 19, 2026

- Shipped `pnpm run smoke:packet-download`. It prepares a fresh synthetic SQLite
  demo, verifies the provisional packet over FastAPI and Next.js, and confirms
  that the download link is absent and that its URL returns 404 before approval.
  After CLI approval of the exact digest, the command checks attachment headers
  and byte-for-byte parity with `export-packet`. A saved checklist edit changes
  the draft digest and the same URL returns 404 again.
- SQLite checksums stayed stable across CLI and HTTP reads in each state. A live
  Windows run and a second run with a forced failure after both services
  responded confirmed that both listeners closed and the temporary directory was
  removed. Next.js agent-file generation is disabled to keep dev startup from
  writing an untracked rules file in the web workspace.
- Local checks passed 284 Python tests and 103 web tests, Python and Next.js
  builds, lint, strict typing, both historical snapshot checks, secret and key
  scans, and OpenAPI drift. One live PostgreSQL case was skipped locally, and the
  existing TestClient deprecation warning remains. Windows blocked the Git hook
  launcher, so its configured checks ran directly.
  [Implementation CI](https://github.com/Abel356/CareTrace/actions/runs/50496725972)

### Checkpoints

Ten commits cover disposable demo setup, checksum checks, CLI approval and
export, the live FastAPI and Next.js paths, both refusal cases, attachment
parity, the command entry point, and this handoff. The single smoke workflow
supported ten buildable checkpoints. The December 20 task is to run the smoke
command in hosted CI.

## December 18, 2026

- Shipped **Download approved Markdown** in the opt-in synthetic packet preview.
  The link appears with a matching approval receipt and uses the preview's
  tenant and original assessment IDs. The same-origin GET asks the local API to
  revalidate the saved approval and audit event for each request. It delivers
  `approved-packet.md` with the original UTF-8 bytes and `Cache-Control: no-store`.
- A fresh migrated synthetic SQLite demo, FastAPI, and Next.js verified the
  browser download with Tab and Enter at a 360-pixel viewport. The saved file
  matched the CLI export byte for byte and passed `verify-packet`. Before
  approval the link was absent and the direct GET returned 404. Foreign scope
  and changed evidence returned 404, a stopped API returned 503, and a production
  server returned 404 even with the flag set. SQLite checksums stayed stable
  across read-only requests in each state.
- Local checks passed 284 Python tests, 103 web tests including 16 new route
  cases, both builds, lint, strict types, v28 and v29 snapshot verification,
  secret and private-key scans, and OpenAPI drift. Local verification skipped
  the live PostgreSQL case and emitted the existing TestClient warning. The
  Windows Git hook launcher was blocked, so its configured checks ran directly.
  [Implementation CI](https://github.com/Abel356/CareTrace/actions/runs/50358001289)

### Checkpoints

Eleven commits cover shared scope validation, the opt-in web route and preview
link, regression coverage, usage and this handoff. The single download flow
supported eleven coherent checkpoints. The next task is a repeatable loopback
smoke check for the CLI-to-browser export workflow.

## December 17, 2026

- Shipped `GET /api/v1/synthetic/ipac/packet/markdown` on the opt-in
  development and test API. It requires the demo tenant and original
  assessment IDs, verifies the current draft against the saved approval and
  matching audit event, and returns the CLI's exact UTF-8 Markdown bytes as
  `approved-packet.md` with `Cache-Control: no-store`.
- A fresh migrated SQLite demo and loopback API verified refusal before
  approval, byte-for-byte parity with `export-packet`, successful CLI
  verification of the downloaded file, foreign-tenant and foreign-assessment
  refusal, and refusal after changing the saved source text. The SQLite
  SHA-256 stayed the same across reads in each state. Seventeen new HTTP
  cases cover the attachment and refusal paths, including stale approval,
  missing and conflicting audit evidence, invalid query scope, production
  exclusion, and unavailable databases.
- Local verification passed 284 Python tests and 87 web tests, both builds,
  lint, strict types, both snapshot verifiers, key and secret scans, and
  OpenAPI contract drift. The local PostgreSQL case was skipped. The existing
  TestClient deprecation warning remains. Windows blocked the Git hook shell,
  so the configured staged checks ran directly.
- Hosted CI passed both jobs for the implementation, including disposable
  PostgreSQL with pgvector and the web and API contract checks.
  [GitHub Actions run](https://github.com/Abel356/CareTrace/actions/runs/50120478541)

### Checkpoints

Nine commits cover the shared export, attachment route, isolated TypeScript
contract generated with `pnpm run contracts:generate`, HTTP regression tests,
usage, and this handoff. The route and generated contract were pushed together
so the published tip passed contract drift detection. The single endpoint
supported nine coherent checkpoints. No task blocker remains.

## December 16, 2026

- Shipped recorded export approval in the opt-in synthetic packet preview. The
  page fetches the approval after verifying a provisional draft. It shows the
  approved digest, reviewer ID, UTC decision time, and matching audit event ID
  and sequence when the tenant, packet content, digest, and audit event agree.
  Approval requires an explicit packet subject ID in the audit event. The
  provisional draft and citation stay visible if the approval is absent or
  unavailable.
- A fresh migrated SQLite demo and headless Chrome verified keyboard
  submission, result focus, a 360-pixel layout, the preapproval state, and the
  saved receipt after CLI approval. The reviewer, timestamp, event, digest, and
  exact historical quote matched the CLI. Loopback checks covered foreign scope,
  a conflicting audit event, approval-only and full API outages, and exclusion
  of the page and workspace link in production. The SQLite SHA-256 stayed the
  same during read-only checks before and after the deliberate CLI approval.
- Local checks passed 267 Python tests, 87 web tests, both builds, lint, strict
  types, both snapshot verifiers, private-key and secret scans, and OpenAPI
  drift. The local PostgreSQL case was skipped and the upstream TestClient
  warning remains. Windows blocked the Git hook shell, so the configured
  checks ran directly. Hosted CI passed both jobs, with 268 Python tests
  including live PostgreSQL with pgvector. The last implementation checkpoint
  adds the missing-subject regression.
  [Hosted verification](https://github.com/Abel356/CareTrace/actions/runs/49948236558)
  [Final implementation checks](https://github.com/Abel356/CareTrace/actions/runs/49948489450)

### Checkpoints

Eleven commits cover receipt matching, the scoped read, preview integration,
regressions for the successful, mismatched and unavailable states, usage, and
the handoff. The single-page change supported eleven coherent checkpoints. No
task blocker remains.

## December 15, 2026

- Shipped `GET /api/v1/synthetic/ipac/packet/approval` for a server-configured
  synthetic SQLite demo in development and test. It requires the tenant and
  original assessment IDs and reuses the CLI's validation of the saved
  digest, current draft, reviewer, UTC decision time, and matching approval
  audit event. Its database connection is read-only.
- A fresh CLI demo and loopback API returned 404 before approval and then
  returned the same receipt as `show-packet-approval`, down to audit sequence 5.
  A foreign tenant received 404 and the SQLite SHA-256 stayed unchanged. HTTP
  coverage includes foreign scope, a stale digest, absent or conflicting audit
  evidence, invalid query parameters, unavailable databases, and production
  exclusion.
- Local verification passed 267 Python tests, 72 web tests, both builds,
  lint, strict types, both snapshot verifiers, key and secret scans, and
  OpenAPI drift. The local PostgreSQL case was skipped and the upstream
  TestClient warning remains. Hosted CI passed Python with PostgreSQL and
  pgvector, and the web and API contract job.
  [GitHub Actions run](https://github.com/Abel356/CareTrace/actions/runs/49600714706)

### Checkpoints

Twelve commits cover the route, separate generated TypeScript contract,
regressions, usage, and this handoff. The route checkpoint briefly failed the
contract drift check until the next commit regenerated the types. The single
endpoint supported twelve coherent checkpoints. No task blocker remains.

## December 14, 2026

- Shipped the opt-in `/synthetic-packet` page and workspace link for development
  and test. The form accepts the two IDs from the demo receipt and uses the
  existing read-only API and generated TypeScript contract. The page shows the
  provisional packet, reviewed checklist item, exact historical quote, versioned
  source link, and packet digest. Missing evidence and unavailable service have
  distinct accessible messages.
- A fresh SQLite demo and real browser verified Tab and Enter submission,
  focus on the result, and a 360-pixel layout. The displayed quote, v29 citation,
  and digest matched `draft-packet`. A foreign assessment showed insufficient
  evidence and a stopped API showed unavailable. SQLite bytes stayed unchanged.
  The production build returned 404 for the direct URL and omitted the workspace
  link with the flag set.
- Added 29 web regression cases. Local checks passed 252 Python tests, 72 web
  tests, both builds, lint, strict types, two snapshot verifiers, key and secret
  scans, and OpenAPI drift. GitHub Actions passed 253 Python tests including
  PostgreSQL with pgvector, and 72 web tests. The local PostgreSQL case was
  skipped, and the existing TestClient deprecation warning remains.
  [GitHub Actions run](https://github.com/Abel356/CareTrace/actions/runs/49355404653)

### Checkpoints

Eighteen commits cover the typed fetch, scope and citation validation, result
rendering, local route and navigation, responsive fields, regression cases,
usage instructions, and this handoff. The single-page scope supported eighteen
coherent checkpoints. No task blocker remains.

## December 11, 2026

- Shipped `GET /api/v1/synthetic/ipac/packet` in development and test when
  `CARETRACE_SYNTHETIC_PACKET_DATABASE` points to a prepared demo. The route
  loads the server-configured SQLite file read-only and requires the tenant
  and original assessment IDs. It returns the provisional checklist packet,
  exact citation and provenance, and canonical content digest. Production
  excludes the route. The TypeScript contract was regenerated separately.
- A fresh CLI setup and running loopback API returned the same packet as
  `draft-packet`. The original Ontario e-Laws v29 version and section metadata,
  Unicode quote and offsets, and content digest matched. The SQLite hash stayed
  unchanged. Sixteen HTTP regression cases cover parity, local opt-in, foreign
  scope, malformed or duplicate IDs, request-supplied paths, missing or altered
  saved evidence, unavailable databases, and the GET-only route.
- Local checks passed 252 Python tests and 43 web tests, both builds, Ruff,
  ESLint, Prettier, strict types, both retained snapshot verifiers, private-key
  and secret scans, and OpenAPI drift checks. The live PostgreSQL case was
  skipped locally. Hosted CI passed 253 Python tests including PostgreSQL with
  pgvector, and 43 web tests. The upstream TestClient deprecation warning
  remains. No task blocker remains.
  [GitHub Actions run](https://github.com/Abel356/CareTrace/actions/runs/48832640555)

### Checkpoints

Fourteen commits cover the shared receipt, the opt-in read-only route, HTTP
regressions, the schema and isolated generated types, usage, and this handoff.
The one-route scope supported fourteen coherent checkpoints. The December 12
plan is a local web preview backed by the new endpoint.

## December 10, 2026

- Shipped the offline `caretrace_api.synthetic_demo --database <path>` command.
  It applies the current SQLite migrations, runs the bundled synthetic
  surveillance review and checklist workflow, and prints the tenant ID,
  original assessment ID, and provisional packet digest. It requires a new
  database path and reserves it exclusively. A failed setup removes the new
  file so the caller can retry.
- Reopened the prepared database in independent CLI processes and reproduced
  the digest with `draft-packet`. Verified the four ordered audit events and
  empty approval table. Export refused before approval. The separate
  `approve-packet` invocation recorded sequence 5, and `verify-packet`
  confirmed that the redirected Markdown export matched byte for byte.
  Six regressions also cover the saved checklist, preservation of an existing
  database, failure cleanup and retry, and competing setup processes.
- Local verification passed 236 Python tests, 43 web tests, both builds, lint,
  strict types, both snapshot verifiers, private-key and secret scans, and
  OpenAPI drift. The local PostgreSQL test was skipped. GitHub Actions passed
  237 Python tests including PostgreSQL with pgvector, and 43 web tests. The
  upstream TestClient deprecation warning remains. No task blocker remains.
  [GitHub Actions run](https://github.com/Abel356/CareTrace/actions/runs/48573362435)

### Checkpoints

Ten commits cover the workflow, CLI, six regression cases, quickstart, and
handoff. This one offline setup command supported ten buildable checkpoints.
The December 11 plan is a read-only development API preview of the prepared
provisional packet.

## December 9, 2026

- Shipped the offline SQLite `verify-packet` command. It revalidates the
  tenant-scoped approval and audit event, regenerates the approved Markdown
  in memory, and compares the saved file byte for byte. Exact matches exit
  successfully. Mismatches, unavailable files, and invalid evidence return a
  diagnostic and a nonzero status.
- Ran the documented workflow from a fresh migration through approval, export,
  and verification. The valid file preserved the exact historical quote and
  audit sequence 5. An edited quote, changed approval text, missing file, and
  foreign tenant were rejected. Regression checks also covered CRLF conversion,
  trailing bytes, a directory input, and removal of the approval audit event.
  File hashes confirmed the SQLite database and saved Markdown were preserved.
- Local verification passed 230 Python tests, 43 web tests, both builds, lint,
  strict types, both retained snapshot verifiers, secret and key scans, and
  OpenAPI drift. The existing TestClient warning remains. The live PostgreSQL
  check was skipped locally and passed in hosted CI, which ran 231 Python tests
  with PostgreSQL and pgvector and 43 web tests. No task blocker remains.
  [GitHub Actions run](https://github.com/Abel356/CareTrace/actions/runs/48336089141)

### Checkpoints

Seven commits cover the verifier, matching and refusal cases, usage, and the
handoff. The single offline command supported seven buildable checkpoints.
The December 10 plan is to create a fresh synthetic packet ready for separate
approval through one offline demo setup command.

## December 8, 2026

- Shipped the offline SQLite `export-packet` command for the approved synthetic
  checklist. It uses the saved tenant-scoped approval and validates the current
  packet content and its audit event before writing UTF-8 Markdown. The packet
  carries the provisional label, content digest, reviewer decisions and UTC
  times, evidence reference, and verified historical quote with its link,
  offsets, source version, effective interval, retrieval time, and checksum.
- Ran the documented CLI workflow from a fresh migration through approval and
  Markdown export. Separate native redirects produced identical bytes and the
  SQLite checksum stayed the same. Regression checks compared the rendered
  quote and provenance with the retained snapshot and verified empty stdout for
  missing approval, foreign or unknown scope, changed content, and missing or
  conflicting approval audit evidence. Free-text reasons render as literal text.
- Local verification passed 226 Python tests, 43 web tests, both builds, lint,
  strict types, both retained snapshot verifiers, key and secret scans, and
  OpenAPI drift. The local PostgreSQL integration test was skipped and the
  existing TestClient deprecation warning remains. The configured Git hooks
  ran with host access after the sandbox blocked the Windows shell launcher.
  Hosted CI passed 227 Python tests with PostgreSQL and pgvector, and 43 web
  tests with the OpenAPI contract check.
  [GitHub Actions run](https://github.com/Abel356/CareTrace/actions/runs/48113127313)

### Checkpoints

Eleven commits cover the export, review and audit details, output and rejection
checks, usage, and the handoff. This single offline command supported eleven
coherent checkpoints. The December 9 task is to verify saved Markdown against
the validated approved export.

## December 7, 2026

- Shipped SQLite `approve-packet` and read-only `show-packet-approval` for the
  reviewed synthetic surveillance checklist. Approval rebuilds the draft in the
  write transaction and compares its canonical SHA-256 with the digest supplied
  by the reviewer. It commits the exact content, reviewer, reason, UTC timestamp,
  and tenant `export_approved` audit event together. The readback validates the
  saved packet against the current draft, indexed approval metadata, and audit
  actor and timestamp.
- Exercised the entire CLI from migration to read-only approval receipt. Separate
  processes returned identical receipts, the SQLite file hash stayed the same on
  readback, and the saved v29 quote and offsets matched the exact historical
  citation at audit sequence 5. Seventeen new regression cases cover invalid or
  stale input, foreign and unknown scope, duplicate and competing approvals,
  altered content or receipt metadata, missing or conflicting audit history,
  and rollback and retry after a forced audit-insert failure.
- Local checks passed 224 Python tests, 43 web tests, both builds, lint, strict
  types, secret and key scans, both offline snapshot verifiers, and OpenAPI
  drift. The local live PostgreSQL case was skipped and the existing TestClient
  deprecation warning remains. The Windows Git hook launcher exited, so the
  configured staged checks ran directly. Hosted CI passed 225 Python tests
  including PostgreSQL/pgvector, 43 web tests, and both jobs.
  [GitHub Actions run](https://github.com/Abel356/CareTrace/actions/runs/47865103657)

### Checkpoints

Twenty commits cover the transaction, validated receipt, CLI, regression cases,
usage, and this handoff. The one synthetic approval workflow supported twenty
coherent checkpoints. The December 8 task is to render the approved packet as
deterministic Markdown.

## December 6, 2026

- Shipped the read-only SQLite `draft-packet` command. It builds provisional
  `PacketContent` from the reviewed synthetic checklist item, its July 1, 2025
  review date, and the exact historical citation. The source retains its URL,
  Ontario jurisdiction, version, effective interval, retrieval time, checksum,
  and quote offsets. The saved review event supplies a stable packet ID and
  timestamp. The output includes the canonical content SHA-256 for approval.
- Ran the complete CLI workflow on a freshly migrated SQLite file. Two
  independent packet reads returned identical JSON and digest. The citation
  reproduced the original quote, the SQLite file hash and four audit events
  were preserved, and the export approval table stayed empty. Seven new cases
  covered repeatability, verified provenance, a replaced citation link, tenant
  and assessment scope, premature drafts, and a missing review audit event.
  Two existing cases also verify rejection of conflicting review details.
- Local checks passed 207 Python tests, 43 web tests, both builds, lint, strict
  types, secret and key scans, both offline snapshot verifiers, and OpenAPI
  drift. The local PostgreSQL case was skipped and the existing TestClient
  deprecation warning remains. The Windows Git hook launcher exited, so the
  configured staged checks ran directly. Hosted CI passed 208 Python tests
  including PostgreSQL/pgvector, 43 web tests, and both jobs.
  [GitHub Actions run](https://github.com/Abel356/CareTrace/actions/runs/47669291821)

### Checkpoints

Twelve commits cover the read-only packet, citation-link validation, regression
cases, usage, and this handoff. One deterministic draft supported twelve
coherent checkpoints. The December 7 task is to record one approval bound to
the exact draft digest.

## December 5, 2026

- Shipped the local SQLite checklist `review` command. A synthetic reviewer
  distinct from the owner supplies a reason. The command records the reviewer,
  reason, and UTC time, moves the item to `reviewed`, and appends a tenant
  `evidence_reviewed` event in one transaction. The receipt preserves the
  submitted reference, owner, reviewed assessment, and exact historical citation.
- Ran the workflow from migration through read-only `show` in separate
  processes. The review and readback receipts matched, the database hash was
  unchanged by readback, and the citation offsets reproduced the original quote.
  The audit sequence reached 4. Regression cases covered invalid input, foreign
  tenants, owner self-review, early and repeated decisions, conflicting records,
  simultaneous reviewers, and rollback and retry after an audit insert failure.
- Local checks passed 200 Python tests and 43 web tests, both builds, lint,
  strict types, key and secret scans, both snapshot verifiers, and OpenAPI drift.
  The local Python suite completed with host access after the sandboxed HTTP
  tests stalled. The local PostgreSQL case was skipped and the existing
  TestClient deprecation warning remains. The Windows Git hook launcher exited
  before running, so the configured staged checks ran directly. Hosted CI
  passed 201 Python tests including PostgreSQL/pgvector, and all 43 web tests.
  [GitHub Actions run](https://github.com/Abel356/CareTrace/actions/runs/47528810645)

### Checkpoints

Seventeen commits cover validated receipt readback, the atomic transition, the
CLI, regression cases, usage, and this handoff. The single state transition
supported 17 coherent checkpoints. The December 6 task is to draft one
inspection-readiness packet from the saved reviewed item.

## December 4, 2026

- Shipped the `submit` command for the assigned synthetic surveillance
  checklist item. The owner supplies the bundled fictional protocol reference.
  The SQLite transaction records the reference, moves the item to
  `ready_for_review`, and appends the tenant's `evidence_submitted` event. The
  owner, reviewed assessment, exact historical citation, and provenance
  remain on the receipt.
- Ran review, draft, assignment, submission, and read-only `show` as separate
  processes on a freshly migrated SQLite file. `submit` and `show` returned
  identical receipts with the owner as actor, UTC time, and tenant audit
  sequence 3. The saved citation still matches the exact quote and Unicode
  offsets. Tests covered missing and unknown references, foreign tenants and
  nonowners, premature and repeated submissions, inconsistent history,
  simultaneous attempts, and rollback and retry after an audit insert failure.
- Local verification passed 186 Python tests and 43 web tests, both builds,
  lint, strict types, private-key and secret scans, both retained snapshot
  verifiers, and OpenAPI contract drift detection. The local PostgreSQL test
  was skipped and the existing TestClient deprecation warning remains. The
  Windows Git hook launcher exited before running, so the configured staged
  checks ran directly. Hosted CI passed 187 Python tests, including PostgreSQL
  with pgvector, and all 43 web tests.
  [GitHub Actions run](https://github.com/Abel356/CareTrace/actions/runs/47382460532)

### Checkpoints

Sixteen commits cover the compatible contract, tenant audit readback, atomic
submission, CLI, regression cases, usage, and this handoff. The single state
transition supported 16 coherent checkpoints. The December 5 task is to record
one synthetic human review of the submitted evidence.

## December 3, 2026

- Shipped an `assign` command for the saved July 1, 2025 synthetic surveillance
  checklist item. It takes explicit owner and actor UUIDs and moves the item
  from `needed` to `in_progress` in the same SQLite transaction as the tenant's
  `evidence_assigned` audit event. The item keeps its ID, rationale, reviewed
  assessment, exact citation, and historical source provenance.
- Ran review, draft, assignment, and read-only `show` as separate commands on
  a freshly migrated SQLite file. Assignment and readback returned identical
  receipts with the owner, actor, UTC timestamp, and audit sequence 2. Tests
  covered missing drafts, duplicate assignments, foreign tenants, altered
  evidence and state, competing SQLite writes, and rollback and retry after
  an audit insert failure.
- Local verification passed 177 Python tests and 43 web tests, both builds,
  lint, strict types, private-key and secret scans, both retained snapshot
  verifiers, and OpenAPI contract drift detection. The local PostgreSQL test
  was skipped and the existing TestClient deprecation warning remains.
  The Windows Git hook launcher exited before running, so the configured
  checks ran directly before each commit. GitHub Actions passed both the
  Python job with PostgreSQL and pgvector and the web and contract job.
  [GitHub Actions run](https://github.com/Abel356/CareTrace/actions/runs/47147564641)

### Checkpoints

Fifteen commits cover the transaction, tenant-scoped readback, CLI, failure
cases, usage, and this handoff. This single transition supported 15 coherent
checkpoints. The December 4 plan is to move the assigned item to
`ready_for_review` with a synthetic evidence reference.

## December 2, 2026

- Shipped a local SQLite command that drafts one evidence checklist item from
  the saved July 1, 2025 synthetic surveillance review. The item requests the
  home's documented surveillance protocol, starts in `needed`, and stores a
  rationale, the revised assessment ID, and the exact source citation. The
  receipt provides the original assessment ID, jurisdiction, historical version,
  effective interval, retrieval time, checksum, and exact section. Existing
  unlinked checklist items keep their serialized packet hashes.
- Ran the documented workflow against a freshly migrated SQLite file and reopened
  the same receipt in a separate read-only process. Repeated drafts, missing
  reviews, and foreign tenants left the review and audit sequence intact. Tests
  also exercised foreign readback, altered saved links and quotes, and a failed
  insert followed by a successful retry.
- Both offline snapshot verifiers passed. Two saved official HTML captures
  reproduced the v29 historical notice and both retained passages. Today's live
  request returned the e-Laws landing page, so the source check used the saved
  version. [Ontario e-Laws v29, section 102](https://www.ontario.ca/laws/regulation/220246/v29#BK129)
- Local verification passed 170 Python tests and 43 web tests, lint, strict
  typing, secret and private-key scans, both builds, and OpenAPI contract drift.
  The installed Windows Git hook launcher failed, so the configured hooks ran
  directly before every commit. The local PostgreSQL test was skipped. Hosted
  CI passed 171 Python tests with PostgreSQL and pgvector and 43 web tests.
  The existing TestClient deprecation warning remains.
  [GitHub Actions run](https://github.com/Abel356/CareTrace/actions/runs/46911759753)

### Checkpoints

Fourteen commits cover the compatible assessment link, tenant-aware validation,
atomic draft and durable readback, the CLI, regressions, usage, and this handoff.
This single-item workflow supported 14 coherent checkpoints.

## December 1, 2026

- Shipped a local SQLite CLI for a reviewer override of the bundled ambiguous
  surveillance comparison for July 1, 2025. `record` takes a synthetic reviewer
  UUID, a changed coverage label, a reason, and exact searched excerpt IDs for
  positive coverage. It commits the original assessment, reviewed revision,
  source and policy evidence, and tenant audit event in one transaction.
- Ran `record` and read-only `show` in separate processes against a migrated
  SQLite file. Both returned the same receipt with the original and revised
  labels, exact source and policy spans, reason, reviewer, UTC decision time,
  and audit sequence. Tests covered duplicate decisions, missing and foreign
  passage claims, a foreign tenant's read, and an altered source snapshot.
  A forced audit-insert failure rolled back all writes, and a retry started
  the audit sequence at one.
- Local verification passed 161 Python tests, 43 web tests, lint, strict
  typing, both builds, the secret and private-key scans, both retained snapshot
  verifiers, and OpenAPI contract drift detection. Windows blocked the installed
  Git hook interpreter, so the staged checks ran directly. The local suite
  skipped the live PostgreSQL test. Hosted CI passed 162 Python tests with
  PostgreSQL and pgvector and all 43 web tests. The upstream TestClient
  deprecation warning remains.
  [GitHub Actions run](https://github.com/Abel356/CareTrace/actions/runs/46678229288)

### Checkpoints

Twenty commits cover verified source loading, original and revised assessment
persistence, atomic audit recording, durable readback, both CLI commands,
SQLite verification, usage documentation, and this handoff. This one workflow
supported 20 coherent checkpoints.

## November 30, 2026

- Shipped an opt-in synthetic surveillance policy comparison on the local home
  page. The form accepts one bundled example and one review date. The web server
  uses the generated API contract and validates the response against the selected
  example, date, historical citation, and searched policy version. The panel shows
  the provisional label, exact source and policy passages, and which searched
  passages support the assessment. It distinguishes abstention and unavailable
  states. Production excludes the panel even with the flag enabled.
- Chrome and the loopback FastAPI and Next.js servers verified all four labels on
  June 30 and July 1, 2025, both historical links, and exact source, searched,
  and supporting quotes against the API. June 26 and August 1 abstained. Keyboard
  navigation reached the form from the workspace link, selected an example, and
  submitted successfully. A stopped API showed unavailable, and a live production
  build with the flag enabled excluded the panel and its navigation link.
- Local verification passed 43 web tests and 153 Python tests, lint, type checks,
  both builds, configured secret and private-key scans, both snapshot verifiers,
  and OpenAPI drift detection. Git's Windows hook launcher was blocked, so staged
  checks ran directly. The local suite skipped the live PostgreSQL case and still
  emitted the upstream TestClient deprecation warning. Hosted CI passed the web
  and API contract job and the Python job with PostgreSQL and pgvector.
  [GitHub Actions run](https://github.com/Abel356/CareTrace/actions/runs/46447143822)

### Checkpoints

Sixteen commits cover shared date validation, the API client, source and policy
evidence validation, presentation, form and page integration, regression tests,
usage, and this handoff. The single panel supported 16 coherent checkpoints.
The December 1 task is to record one synthetic reviewer override and verify its
audit event in a local SQLite database.

## November 29, 2026

- Shipped `GET /api/v1/synthetic/ipac/coverage` for development and test behind
  `CARETRACE_ENABLE_SYNTHETIC_COVERAGE`. The route accepts one calendar date and
  one bundled example name. It returns the CLI's provisional assessment with
  exact source and policy spans, or `insufficient_evidence`. Production excludes
  the route even with the flag enabled. The generated TypeScript contract was
  committed separately and published with the route as one checkpoint so the
  published tip passed OpenAPI drift detection.
- Twenty-six endpoint regressions verify all four examples on June 30 and July 1,
  abstention for uncovered dates and unavailable evidence, input rejection,
  local opt-in, production exclusion, and read-only behavior. Ten live loopback
  requests also matched CLI JSON, including both uncovered dates. Both retained
  snapshot verifiers passed.
- Local verification passed 153 Python tests and 14 web tests, lint, type checks,
  both builds, private-key and secret scans, and OpenAPI drift detection. The
  live PostgreSQL case was skipped locally. Tests requiring Windows loopback and
  the Next.js build passed outside the sandbox after local restrictions blocked
  them. Git's Windows hook launcher was blocked, so staged checks ran directly.
  The existing TestClient deprecation warning remains. GitHub Actions passed all
  154 Python tests with PostgreSQL and pgvector and all 14 web tests.
  [GitHub Actions run](https://github.com/Abel356/CareTrace/actions/runs/46296222398)

### Checkpoints

Nine commits cover the shared comparison, gated route, generated contract,
parity, abstention, input validation, environment and method gates, usage, and
this handoff. The single read-only endpoint supported nine coherent commits.
The November 30 task is to render the synthetic comparison in the local web UI.

## November 28, 2026

- Shipped an offline CLI that compares one of four bundled synthetic policy
  versions with a provisional obligation for O. Reg. 246/22, s. 102 (2) (a).
  It verifies the historical snapshot for the review date and reports source
  provenance, the exact introductory language and clause (a), every searched
  policy excerpt, and any supporting span. Policy versions and excerpts have
  stable IDs. The result uses a fixed demo timestamp for reproducibility.
  [Ontario e-Laws v28](https://www.ontario.ca/laws/regulation/220246/v28#BK129)
  [Ontario e-Laws v29](https://www.ontario.ca/laws/regulation/220246/v29#BK129)
- Both snapshot verifiers passed, and fresh Ontario e-Laws downloads reproduced
  the retained historical notices and paragraphs byte for byte. Thirteen focused
  tests verified exact citations at the changeover, all four coverage labels,
  stable results, tenant and version rejection, altered policy text and quotes,
  and abstention for missing evidence, changed clause wording, or uncovered dates.
  Eleven CLI checks ran all four examples on June 30 and July 1, checked both
  uncovered dates, and confirmed reproducible JSON output.
- Locally, 120 Python and 14 web tests passed. Windows blocked the PostgreSQL
  driver's native library in seven existing tests, and the live PostgreSQL test
  was skipped locally. Ruff, mypy, ESLint, Prettier, both builds, the tracked-file
  secret scans, and OpenAPI drift detection passed. The Windows Git hook launcher
  was blocked, so the applicable checks ran directly before each checkpoint.
  GitHub Actions passed all 128 Python tests with PostgreSQL and pgvector and
  all 14 web tests. The existing TestClient deprecation warning remains.
  [GitHub Actions run for the final code checkpoint](https://github.com/Abel356/CareTrace/actions/runs/46178011223)

### Checkpoints

Eleven commits cover obligation resolution and citation verification, fixture
versions, policy validation, comparison and CLI behavior, evidence and
abstention regressions, usage documentation, and this handoff. The single-clause
offline task supported eleven coherent checkpoints.

## November 27, 2026

- Retained O. Reg. 246/22 v29, s. 102 (2), alongside subsection (3). A fresh
  Ontario e-Laws download reproduced the November 22 capture's July 1–31, 2025
  historical notice and both excerpts under `BK129`. The manifest retains the
  original capture time and records the updated SHA-256. The surveillance span
  is `[4, 273)` in v29 and `[4, 275)` in v28 because the clause spacing differs.
  The v29 subsection (3) span remains `[4, 143)`.
  [Ontario e-Laws v29](https://www.ontario.ca/laws/regulation/220246/v29#BK129)
- Both snapshot verifiers passed. Eleven live FastAPI and Next.js loopback cases
  checked the API responses and rendered panel. On June 30 and July 1,
  `surveillance` returns subsection (2) and `protocols` returns both subsections,
  each with the selected version and its exact citation. June 26 and August 1
  return insufficient evidence. Automated checks cover both ends of each version.
- Local checks passed 114 Python tests and 14 web tests, lint, strict types,
  private-key and secret scans, both production builds, and OpenAPI drift detection.
  Windows blocked the secret-hook launcher, so its Python entry point ran directly.
  The live PostgreSQL test was skipped locally. Hosted CI passed 115 Python tests,
  including PostgreSQL with pgvector, and 14 web tests. The existing upstream
  TestClient deprecation warning remains. No task blocker remains.
  [GitHub Actions run for the final code checkpoint](https://github.com/Abel356/CareTrace/actions/runs/46033893095)

### Checkpoints

Seven commits cover the task and handoff. They verify the v28 baseline and
outer date boundaries, allowlist the new public digest, retain the generated
v29 evidence, verify surveillance spans in both versions, verify shared-query
citations, document the expanded excerpt and retire its obsolete digest, and
record verification and the November 28 plan. The single-passage expansion
and its regressions supported seven coherent checkpoints.

## November 26, 2026

- Retained O. Reg. 246/22 v29, s. 102 (3), for July 1 through July 31, 2025,
  inclusive. Confirmed the historical notice through the indexed Ontario e-Laws
  page and extracted the subsection from the official HTML saved November 22.
  The attributed UTF-8 excerpt and manifest preserve the original retrieval time,
  checksum, version, jurisdiction, and exact span under the section 102 anchor.
  A fresh direct fetch was unavailable.
  [Ontario e-Laws v29](https://www.ontario.ca/laws/regulation/220246/v29#BK129)
- The opt-in lookup verifies both snapshots before resolving the requested date.
  It returns exact passages from the single applicable version and abstains for
  gaps, overlapping dates, missing or altered evidence, and unmatched queries.
  Subsection 102 (3) has the same wording in both versions and a version-specific
  citation link. July surveillance queries abstain because v29 contains only
  subsection 102 (3).
  [Ontario e-Laws v28](https://www.ontario.ca/laws/regulation/220246/v28#BK129)
- Eight live FastAPI and Next.js loopback cases checked the June 30 and July 1
  changeover, July 31 coverage, both outer date boundaries, and passage selection.
  Automated tests also checked overlapping verified intervals, unavailable or
  modified snapshots, and exact web citations with an accessibility scan.
- Local checks passed 109 Python tests and 14 web tests, both snapshot verifiers,
  lint, strict typing, builds, private-key and secret scans, and OpenAPI drift
  detection. One live PostgreSQL test was skipped locally. Windows blocked the
  installed secret-check launcher, so staged checks ran directly before each
  commit. Hosted CI passed 110 Python tests with PostgreSQL and pgvector and
  14 web tests. The existing upstream TestClient deprecation warning remains.
  [GitHub Actions run](https://github.com/Abel356/CareTrace/actions/runs/45877062316)

### Checkpoints

Nine commits cover the changeover and handoff. They cover the public digest,
the retained snapshot, version selection, four date boundaries, overlap
abstention, invalid evidence, panel rendering, usage documentation, and this
handoff. The task reached nine coherent checkpoints within its snapshot,
lookup, and verification scope.

## November 25, 2026

- Added O. Reg. 246/22 v28, s. 102 (2) to the opt-in public IPAC lookup.
  The snapshot verifies every passage against the shared SHA-256 and historical
  effective interval. Each passage carries its own subsection locator and
  exact Unicode span. Both e-Laws links open at the official section 102
  anchor, which serves both subsections.
  [Ontario e-Laws v28](https://www.ontario.ca/laws/regulation/220246/v28#BK129)
- Compared the retained UTF-8 bytes with the official e-Laws HTML saved on
  November 22. Extracted the historical notice and the subsection and clause
  paragraphs under `BK129`, decoded HTML entities, stripped markup and outer
  whitespace, and preserved the clause line breaks and nonbreaking spaces.
  Joined the notice and subsections with blank lines, then checked the
  resulting SHA-256 and the June 27–30 interval against the adjacent versions.
  A fresh e-Laws request was unavailable during this run.
- Verified the live API and web panel over loopback. `surveillance` returned
  subsection (2), `standards and protocols` returned subsection (3), and
  `protocols` returned both. The panel rendered the exact quotes and source
  links. June 26 and July 1 returned insufficient evidence. Automated tests
  also covered missing and modified snapshots, invalid spans, and duplicate
  section identifiers.
- Local verification passed 101 Python tests, 13 web tests, repository hooks,
  lint, strict type checks, the Python package and Next.js builds, and OpenAPI
  contract drift. The local suite skipped the disposable PostgreSQL test.
  GitHub Actions passed all 102 Python tests, including PostgreSQL with
  pgvector, and all 13 web tests. The existing TestClient deprecation warning
  remains.
  [GitHub Actions run](https://github.com/Abel356/CareTrace/actions/runs/45711754471)

### Checkpoints

Twenty-two pushed commits cover the task, including this handoff. The run
started with 20 published implementation, corpus, and verification checkpoints
from `7f06cda` through `e8b1cc0`. The API regression in `3ba44e8` confirms that
a shared query returns both citations at either end of the verified interval.
The remaining work after that regression was verification and documentation.

## November 24, 2026

- Shipped an opt-in public IPAC citation panel for local development and test.
  The workspace uses the server-side API origin and generated contract to look
  up a query as of a selected date. A match shows the exact excerpt, subsection
  link, jurisdiction, version, and effective interval.
- Live loopback checks against Next.js and FastAPI returned the retained quote
  and link for `protocols` on June 27, 2025, insufficient evidence on July 1,
  and a distinct unavailable message after the API stopped. The running
  production build excluded the panel and its link with the flag enabled.
- All 13 local web tests passed, along with ESLint, Prettier, TypeScript,
  the Next.js production build, the snapshot verifier, and OpenAPI contract
  drift detection. The rendered panel passed the automated accessibility check.
  Browser interaction was unavailable because the Windows browser tool could
  not enforce URL policy in Firefox.
- Windows Application Control blocked the installed Git hook interpreter and
  some native Python modules. Staged whitespace, private-key, secret, and
  relevant web checks ran directly. An alternate local Python runtime ran
  the API and snapshot verifier. Its full suite reported 86 passes, seven
  failures loading the PostgreSQL driver, and one live-database skip.
  GitHub Actions passed all 94 Python tests, including live PostgreSQL with
  pgvector, and all 13 web tests, builds, lint, typing, and contract drift.
  The existing TestClient deprecation warning remains.
  [GitHub Actions run](https://github.com/Abel356/CareTrace/actions/runs/45455287068)

### Checkpoints

Ten commits cover the task and handoff.

1. `9748f30` shares the server-side API request settings with readiness.
2. `a8356e4` fetches public citations using the generated contract.
3. `771c205` renders the exact quote, provenance, and distinct result states.
4. `95c4198` adds the query and as-of date form.
5. `92d46fb` enables the panel only in opted-in development and test runs.
6. `348806d` makes form controls and quotes readable at narrow widths.
7. `061ae21` verifies exact citation provenance and panel accessibility.
8. `3e5df4f` verifies evidence abstention and unavailable responses.
9. `cd5e919` verifies opt-out and production exclusion.
10. This handoff documents activation, verification, and the November 25 plan.

## November 23, 2026

- Shipped `GET /api/v1/public/ipac/citations` behind `CARETRACE_ENABLE_PUBLIC_IPAC`
  in development and test. Each lookup validates the retained bytes, effective interval,
  and exact quote before returning O. Reg. 246/22 v28, s. 102 (3), with source provenance.
  The endpoint matches queries within the verified span and abstains for missing matches,
  dates outside June 27–30, 2025, or unavailable or invalid evidence.
  [Ontario e-Laws v28](https://www.ontario.ca/laws/regulation/220246/v28#BK129)
- Thirteen HTTP cases covered provenance, offsets, both date boundaries, mismatches,
  missing and tampered snapshots, local activation, production exclusion, method limits,
  and the standard validation response. The offline verification command passed.
- Local checks passed 93 Python tests, seven web tests, Ruff, mypy, ESLint, Prettier,
  all repository hooks, Python and Next.js builds, and TypeScript contract drift.
  GitHub Actions passed 94 Python tests, including the live PostgreSQL 17/pgvector
  check skipped locally, and the web and API contract job. The existing TestClient
  deprecation warning persists. No task blocker remains.
  [GitHub Actions run](https://github.com/Abel356/CareTrace/actions/runs/45217304039)

### Checkpoints

Nine commits cover the task and handoff.

1. `9ca1fed` defines the public citation response contract.
2. `548cb84` returns only verified, date-matched spans.
3. `d8e5e93` adds the opt-in local HTTP route.
4. `b151eec` verifies exact citations at both date boundaries.
5. `d334286` verifies abstention for unsupported dates and evidence.
6. `ee9ac43` verifies local activation and read-only behavior.
7. `d897a89` exports the public route and documents activation.
8. `b0a719e` regenerates the OpenAPI TypeScript types with `pnpm run contracts:generate`.
9. This handoff records verification and the November 24 plan.

## November 22, 2026

- Retained the first public IPAC snapshot, O. Reg. 246/22 (General), v28, s. 102 (3).
  Ontario e-Laws lists June 27 through June 30, 2025, inclusive. The preceding version
  ends June 26 and the following version starts July 1. The manifest records the
  canonical and version URLs, Ontario jurisdiction, UTC retrieval time, SHA-256,
  and a half-open Unicode span within the subsection.
  [Previous version](https://www.ontario.ca/laws/regulation/220246/v27)
  [Retained citation](https://www.ontario.ca/laws/regulation/220246/v28#BK129)
  [Following version](https://www.ontario.ca/laws/regulation/220246/v29)
- Fetched the three official version pages with `curl`. A Python extraction decoded HTML
  entities and removed tags and outer layout whitespace from the v28 historical notice
  and the subsection paragraph under `BK129`. `source.txt` holds those two blocks,
  separated by a blank line and encoded as UTF-8 with LF. The SHA-256 covers that exact
  excerpt file. The adjacent notice credits the King's Printer and identifies the reproduction.
- The offline command verified the real fixture. Five tests covered the real citation and
  both date boundaries, altered bytes, shifted offsets, and inaccurate or missing effective
  dates. The secret scanner allowed only the exact known public digest after flagging it.
- Local verification passed 80 Python tests and seven web tests, Ruff, mypy, ESLint,
  Prettier, contract drift, all pre-commit hooks, and Python and Next.js production builds.
  GitHub Actions passed 81 Python tests including the live PostgreSQL 17/pgvector test,
  which was skipped locally, and the web and API contract job. The existing TestClient
  deprecation warning appeared in both Python runs. No task blocker remains.
  [GitHub Actions run](https://github.com/Abel356/CareTrace/actions/runs/45045775046)

### Checkpoints

Ten commits cover the task and handoff.

1. `9126bd3` reads a closed e-Laws historical period.
2. `77dc6f6` verifies retained bytes and the effective interval.
3. `d58111c` validates provenance and exact citation spans.
4. `aff2063` exposes the offline verification command.
5. `ee7db76` allowlists the exact public digest in the secret scanner.
6. `f601ddc` retains the attributed snapshot and provenance manifest.
7. `0cebcad` tests the retained citation and version boundaries.
8. `2cd7256` tests checksum rejection.
9. `27046df` tests citation and effective-date rejection.
10. This handoff records verification and the November 23 plan.

## November 21, 2026

- Shipped `GET /api/v1/synthetic/ipac/citations` as an opt-in development and test endpoint.
  The read-only search resolves the two fictional revisions at the June 1 changeover and
  returns exact paragraph spans with source and version metadata. Missing matches and
  uncertain or overlapping effective intervals return `insufficient_evidence`.
- Verified 15 endpoint cases, including both version windows, the shared boundary, Unicode
  offsets, checksum, provenance, abstention, production exclusion, and HTTP behavior.
- Local verification passed 75 Python tests and seven web tests, Ruff, mypy, ESLint,
  Prettier, Python packaging, the Next.js production build, all pre-commit hooks, and
  TypeScript contract drift detection. The live PostgreSQL test was skipped locally.
  GitHub Actions passed 76 Python tests with PostgreSQL 17/pgvector and the web and API
  contract job. The existing TestClient deprecation warning appeared in both Python runs.
  [GitHub Actions run](https://github.com/Abel356/CareTrace/actions/runs/44933546508)

### Checkpoints

1. `9a9a9fa` resolves exactly one known effective version.
2. `d40fff0` extracts exact spans for keyword-matching paragraphs.
3. `cc10ca3` gives the fictional Ontario source a stable identity.
4. `de87918` binds revision metadata and SHA-256 checksums to fixture text.
5. `602ee63` adds two nonoverlapping revisions with a shared boundary.
6. `4c6a0fb` models the cited passages and their provenance.
7. `1793142` assembles cited matches and explicit abstention results.
8. `af741e9` gates the HTTP route and generates its TypeScript contract.
9. `426be91` exercises both version windows and the exact changeover date.
10. `1111e88` verifies provenance, digest, and Unicode citation offsets.
11. `8f88eab` covers absent, uncertain, and overlapping evidence.
12. `6ec643a` verifies development opt-in and production exclusion.
13. `412210f` verifies the read-only method and standard validation error.
14. This handoff records verification and the November 22 plan.

## November 20, 2026

- Established safe ignore rules, pinned the Python and JavaScript workspace tooling,
  added local secret and style checks, and configured dependency updates. The root setup
  and lint commands and the repository-wide hooks passed.
- Added the runnable FastAPI application, health and build endpoints, production settings
  validation, explicit host and CORS rules, a body-size limit, and structured request logs.
  HTTP error responses carry server-assigned IDs and omit request and exception details.
- Added immutable source and citation contracts, timed policy attestations, provisional
  obligations, and the four evidence-checked coverage labels. Checklist packets bind a
  reviewer decision to the exact versioned content and require traceable citations.
- Added SQLAlchemy transactions, Alembic migrations, immutable source and policy versions,
  tenant-scoped policy review records, and ordered append-only audit events for overrides
  and approvals. Local migration and repository checks use SQLite and generated PostgreSQL SQL.
- Added a local UTF-8 text admission gate for public, synthetic, and authorized
  de-identified inputs. It preserves original bytes and checksums, rejects unsupported
  files and duplicates within a tenant, and returns separately parsed text. Upload routes,
  PDF parsing, and OCR remain future work.
- Shipped a Next.js workspace with API status, evidence abstention, human review and data
  guidance, and a generated OpenAPI TypeScript contract. Verified the available and
  unavailable UI states against the running FastAPI and Next.js processes over loopback HTTP.
- Added GitHub Actions for Python, live PostgreSQL 17 with pgvector, the web build, contract
  drift, secret scanning, and pull-request dependency review. The hosted Python and web jobs
  passed 61 Python tests, including the live migration, and seven web tests. The local suite
  passed 60 Python tests and seven web tests, with the live PostgreSQL test skipped locally. Ruff, mypy,
  ESLint, Prettier, both production builds, and the contract drift check passed.
  [GitHub Actions run](https://github.com/Abel356/CareTrace/actions/runs/44773943926)
- Pushed 17 commits for the foundation session, including this handoff. The recurring build
  now completes one functional task per run and commits at 10-line code checkpoints.
- The verified regulatory corpus, authenticated policy intake, and customer-facing export
  remain pending. The test client emits one upstream deprecation warning.

## November 19, 2026

- Created the public `Abel356/CareTrace` GitHub repository on `main`.
- Added the discovery PRD and a concise public-facing project overview.
- Established healthcare-data safety, source provenance, human-review, and commit-quality rules.
- Selected a FastAPI + Next.js/TypeScript monorepo with PostgreSQL/pgvector and PostgreSQL full-text search for the first prototype.
- Chose small, functional commits over artificial line-count fragmentation while retaining a 100–140 daily target when the backlog supports it.
- Next: establish the tested monorepo foundation, core domain contracts, persistence model, and ingestion boundaries.
