import json
import os
import subprocess
import sys
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from shutil import copytree
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from caretrace_api import public_ipac, synthetic_demo
from caretrace_api.database import Database
from caretrace_api.public_snapshot import load_verified_snapshot
from caretrace_api.review_store import coverage_assessments, policy_versions
from caretrace_api.source_store import SourceStore, source_documents
from caretrace_api.synthetic_checklist import (
    SYNTHETIC_EVIDENCE_REFERENCE,
    SyntheticChecklistReceipt,
    SyntheticPacketApprovalReceipt,
    SyntheticPacketDraft,
    approve_synthetic_packet,
    assign_synthetic_checklist_item,
    draft_synthetic_checklist_item,
    draft_synthetic_packet,
    read_synthetic_checklist_item,
    read_synthetic_packet_approval,
    review_synthetic_checklist_item,
    submit_synthetic_checklist_item,
)
from caretrace_api.synthetic_coverage import PolicyExample, compare_policy_example
from caretrace_api.synthetic_demo import SyntheticDemoReceipt
from caretrace_api.synthetic_review import (
    SyntheticReviewReceipt,
    open_review_database,
    read_synthetic_override,
    record_synthetic_override,
)
from caretrace_api.workflow_store import (
    WorkflowStore,
    audit_events,
    audit_heads,
    checklist_items,
    export_approvals,
    reviewer_overrides,
)
from caretrace_contracts.assessment import CoverageLabel, ReviewRecord
from caretrace_contracts.review import AuditAction, EvidenceState
from sqlalchemy import delete, event, func, select, text, update
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError, OperationalError


@pytest.fixture
def review_file(tmp_path: Path) -> Path:
    path = tmp_path / "synthetic review.sqlite"
    database = Database(URL.create("sqlite+pysqlite", database=str(path)))
    migrations = Config(Path(__file__).resolve().parents[3] / "infra/alembic.ini")
    try:
        with database.engine.begin() as connection:
            migrations.attributes["connection"] = connection
            command.upgrade(migrations, "head")
    finally:
        database.dispose()
    return path


def run_review(
    path: Path, *args: str, module: str = "synthetic_review"
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            "-m",
            f"caretrace_api.{module}",
            "--database",
            str(path),
            *args,
        ],
        capture_output=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        timeout=15,
        check=False,
    )


def assert_packet_export_refused(
    path: Path, tenant_id: UUID, assessment_id: UUID, *, diagnostic: str
) -> None:
    before = sha256(path.read_bytes()).digest()
    result = run_review(
        path,
        "--tenant-id",
        str(tenant_id),
        "--assessment-id",
        str(assessment_id),
        "export-packet",
        module="synthetic_checklist",
    )
    assert result.returncode == 2
    assert result.stdout == ""
    assert diagnostic in result.stderr
    assert sha256(path.read_bytes()).digest() == before


@pytest.fixture
def prepared_demo(tmp_path: Path) -> tuple[Path, SyntheticDemoReceipt]:
    path = tmp_path / "synthetic demo #1.sqlite"
    result = run_review(path, module="synthetic_demo")
    assert result.returncode == 0, result.stderr
    return path, SyntheticDemoReceipt.model_validate_json(result.stdout)


def test_demo_setup_digest_matches_separately_reopened_packet(
    prepared_demo: tuple[Path, SyntheticDemoReceipt],
) -> None:
    path, receipt = prepared_demo
    result = run_review(
        path,
        "--tenant-id",
        str(receipt.tenant_id),
        "--assessment-id",
        str(receipt.original_assessment_id),
        "draft-packet",
        module="synthetic_checklist",
    )
    assert result.returncode == 0, result.stderr
    draft = SyntheticPacketDraft.model_validate_json(result.stdout)
    assert draft.status == "provisional"
    assert draft.content.tenant_id == receipt.tenant_id
    assert (
        draft.content.content_sha256() == draft.content_sha256 == receipt.content_sha256
    )
    (item,) = draft.content.checklist
    assert item.state is EvidenceState.REVIEWED
    assert item.evidence_reference == SYNTHETIC_EVIDENCE_REFERENCE


def test_demo_setup_records_four_audit_events_and_no_approval(
    prepared_demo: tuple[Path, SyntheticDemoReceipt],
) -> None:
    path, receipt = prepared_demo
    database = open_review_database(path, read_only=True)
    try:
        with database.session() as session:
            events = WorkflowStore(session, receipt.tenant_id).list_events()
            assert [(event.sequence, event.action) for event in events] == [
                (1, AuditAction.COVERAGE_OVERRIDDEN),
                (2, AuditAction.EVIDENCE_ASSIGNED),
                (3, AuditAction.EVIDENCE_SUBMITTED),
                (4, AuditAction.EVIDENCE_REVIEWED),
            ]
            assert (
                session.scalar(select(func.count()).select_from(export_approvals)) == 0
            )
    finally:
        database.dispose()


def test_demo_setup_requires_explicit_approval_before_export_and_verification(
    prepared_demo: tuple[Path, SyntheticDemoReceipt],
) -> None:
    path, receipt = prepared_demo
    assert_packet_export_refused(
        path,
        receipt.tenant_id,
        receipt.original_assessment_id,
        diagnostic="no saved approval for this packet",
    )
    scope = (
        "--tenant-id",
        str(receipt.tenant_id),
        "--assessment-id",
        str(receipt.original_assessment_id),
    )
    approved = run_review(
        path,
        *scope,
        "approve-packet",
        "--content-sha256",
        receipt.content_sha256,
        "--reviewer-id",
        str(uuid4()),
        "--reason",
        "Reviewed the synthetic packet before export.",
        module="synthetic_checklist",
    )
    assert approved.returncode == 0, approved.stderr
    approval = SyntheticPacketApprovalReceipt.model_validate_json(approved.stdout)
    assert approval.audit_event.sequence == 5
    assert approval.audit_event.action is AuditAction.EXPORT_APPROVED
    exported = run_review(path, *scope, "export-packet", module="synthetic_checklist")
    assert exported.returncode == 0, exported.stderr
    markdown = path.with_suffix(".md")
    markdown.write_bytes(exported.stdout.encode())
    verified = run_review(
        path, *scope, "verify-packet", str(markdown), module="synthetic_checklist"
    )
    assert verified.returncode == 0, verified.stderr
    assert "byte for byte" in verified.stdout


def test_demo_setup_refuses_to_reuse_the_completed_database(
    prepared_demo: tuple[Path, SyntheticDemoReceipt],
) -> None:
    path, _ = prepared_demo
    before = sha256(path.read_bytes()).digest()
    repeated = run_review(path, module="synthetic_demo")
    assert repeated.returncode == 2
    assert repeated.stdout == ""
    assert "path already exists" in repeated.stderr
    assert sha256(path.read_bytes()).digest() == before


def test_demo_setup_removes_a_partial_database_and_can_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "synthetic demo.sqlite"

    def fail_review(*args: object) -> None:
        raise ValueError("forced failure after synthetic evidence submission")

    with monkeypatch.context() as patch:
        patch.setattr(synthetic_demo, "review_synthetic_checklist_item", fail_review)
        with pytest.raises(ValueError, match="forced failure after synthetic evidence"):
            synthetic_demo.create_synthetic_demo(path)

    assert not path.exists()
    result = run_review(path, module="synthetic_demo")
    assert result.returncode == 0, result.stderr
    assert path.is_file()


def test_demo_setup_allows_one_writer_when_two_processes_use_the_same_path(
    tmp_path: Path,
) -> None:
    path = tmp_path / "shared demo.sqlite"
    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(run_review, path, module="synthetic_demo")
        second = executor.submit(run_review, path, module="synthetic_demo")
        winner, refused = sorted(
            (first.result(), second.result()), key=lambda result: result.returncode
        )

    assert winner.returncode == 0, winner.stderr
    assert refused.returncode == 2
    assert refused.stdout == ""
    assert "path already exists" in refused.stderr
    receipt = SyntheticDemoReceipt.model_validate_json(winner.stdout)
    database = open_review_database(path, read_only=True)
    try:
        packet = draft_synthetic_packet(
            database, receipt.tenant_id, receipt.original_assessment_id
        )
        assert packet.content_sha256() == receipt.content_sha256
    finally:
        database.dispose()


@pytest.fixture
def review_db(review_file: Path) -> Iterator[Database]:
    database = Database(URL.create("sqlite+pysqlite", database=str(review_file)))
    try:
        yield database
    finally:
        database.dispose()


@pytest.fixture
def reviewer_decision() -> ReviewRecord:
    return ReviewRecord(
        reviewer_id=uuid4(),
        reviewed_at=datetime.now(UTC),
        reason="Synthetic review reason.",
    )


@pytest.fixture
def saved_checklist(
    review_db: Database, reviewer_decision: ReviewRecord
) -> tuple[SyntheticReviewReceipt, SyntheticChecklistReceipt]:
    original_id = record_synthetic_override(
        review_db, reviewer_decision, CoverageLabel.NO_SUPPORT
    )
    review = read_synthetic_override(review_db, original_id)
    assert review is not None
    return review, draft_synthetic_checklist_item(
        review_db, review.policy.tenant_id, original_id
    )


@pytest.fixture
def assigned_checklist(
    review_db: Database,
    saved_checklist: tuple[SyntheticReviewReceipt, SyntheticChecklistReceipt],
) -> SyntheticChecklistReceipt:
    _, draft = saved_checklist
    return assign_synthetic_checklist_item(
        review_db,
        draft.item.tenant_id,
        draft.original_assessment_id,
        owner_id=uuid4(),
        actor_id=uuid4(),
    )


@pytest.fixture
def submitted_checklist(
    review_db: Database, assigned_checklist: SyntheticChecklistReceipt
) -> SyntheticChecklistReceipt:
    item = assigned_checklist.item
    assert item.owner_id is not None
    return submit_synthetic_checklist_item(
        review_db,
        item.tenant_id,
        assigned_checklist.original_assessment_id,
        actor_id=item.owner_id,
        evidence_reference=SYNTHETIC_EVIDENCE_REFERENCE,
    )


@pytest.fixture
def reviewed_checklist(
    review_db: Database,
    submitted_checklist: SyntheticChecklistReceipt,
    reviewer_decision: ReviewRecord,
) -> SyntheticChecklistReceipt:
    return review_synthetic_checklist_item(
        review_db,
        submitted_checklist.item.tenant_id,
        submitted_checklist.original_assessment_id,
        reviewer_decision.model_copy(
            update={
                "reviewed_at": datetime.now(UTC),
                "reason": "Protocole fictif vérifié.",
            }
        ),
    )


def test_packet_cli_reopens_identical_provisional_content_without_writing(
    review_file: Path, reviewed_checklist: SyntheticChecklistReceipt
) -> None:
    reviewed = reviewed_checklist
    scope = (
        "--tenant-id",
        str(reviewed.item.tenant_id),
        "--assessment-id",
        str(reviewed.original_assessment_id),
    )
    before = sha256(review_file.read_bytes()).digest()
    first = run_review(
        review_file, *scope, "draft-packet", module="synthetic_checklist"
    )
    second = run_review(
        review_file, *scope, "draft-packet", module="synthetic_checklist"
    )
    assert first.returncode == second.returncode == 0, (first.stderr, second.stderr)
    assert first.stdout == second.stdout
    draft = SyntheticPacketDraft.model_validate_json(first.stdout)
    assert "status" in draft.model_fields_set and draft.status == "provisional"
    assert draft.content.as_of == reviewed.as_of == date(2025, 7, 1)
    assert reviewed.review_event is not None
    assert draft.content.created_at == reviewed.review_event.occurred_at
    assert draft.content.checklist == (reviewed.item,)
    assert draft.content_sha256 == draft.content.content_sha256()
    canonical = json.dumps(
        json.loads(first.stdout)["content"],
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    assert "Protocole fictif vérifié.".encode() in canonical
    assert draft.content_sha256 == sha256(canonical).hexdigest()
    assert sha256(review_file.read_bytes()).digest() == before


def test_packet_preserves_exact_citation_and_full_verified_source_provenance(
    review_db: Database, reviewed_checklist: SyntheticChecklistReceipt
) -> None:
    reviewed = reviewed_checklist
    packet = draft_synthetic_packet(
        review_db, reviewed.item.tenant_id, reviewed.original_assessment_id
    )
    manifest, sections = load_verified_snapshot(public_ipac._SNAPSHOTS[1])
    (source,) = packet.sources
    (section,) = source.sections
    (item,) = packet.checklist
    assert (source.document, source.version) == (manifest.document, manifest.version)
    assert section == next(entry for entry in sections if entry.locator == "s. 102 (2)")
    full = manifest.passages[0].citation
    end = full.start + full.quote.index("\n(b)")
    assert item.source == section.cite(full.start, end)
    assert section.text[item.source.start : item.source.end] == item.source.quote
    assert packet.corpus_version == "ontario-ipac-v29"


def test_packet_approval_cli_reopens_an_identical_read_only_receipt(
    review_file: Path, reviewed_checklist: SyntheticChecklistReceipt
) -> None:
    scope = (
        "--tenant-id",
        str(reviewed_checklist.item.tenant_id),
        "--assessment-id",
        str(reviewed_checklist.original_assessment_id),
    )
    provisional = run_review(
        review_file, *scope, "draft-packet", module="synthetic_checklist"
    )
    assert provisional.returncode == 0, provisional.stderr
    draft = SyntheticPacketDraft.model_validate_json(provisional.stdout)
    reviewer = uuid4()
    reason = "Approbation du dossier vérifié."
    recorded = run_review(
        review_file,
        *scope,
        "approve-packet",
        "--content-sha256",
        draft.content_sha256,
        "--reviewer-id",
        str(reviewer),
        "--reason",
        reason,
        module="synthetic_checklist",
    )
    assert recorded.returncode == 0, recorded.stderr
    before = sha256(review_file.read_bytes()).digest()
    reopened = run_review(
        review_file, *scope, "show-packet-approval", module="synthetic_checklist"
    )
    assert reopened.returncode == 0, reopened.stderr
    assert reopened.stdout == recorded.stdout
    assert sha256(review_file.read_bytes()).digest() == before
    receipt = SyntheticPacketApprovalReceipt.model_validate_json(reopened.stdout)
    assert receipt.packet.content == draft.content
    assert receipt.packet.approval.packet_sha256 == draft.content_sha256
    (item,) = receipt.packet.content.checklist
    assert item.source == reviewed_checklist.item.source
    assert item.source.matches(reviewed_checklist.source_section)
    decision = receipt.packet.approval.review
    assert (decision.reviewer_id, decision.reason) == (reviewer, reason)
    assert decision.reviewed_at.utcoffset() == timedelta(0)
    audit = receipt.audit_event
    assert audit.tenant_id == draft.content.tenant_id
    assert audit.subject_id == draft.content.id
    assert audit.action is AuditAction.EXPORT_APPROVED
    assert audit.sequence == 5
    assert (audit.actor_id, audit.occurred_at) == (reviewer, decision.reviewed_at)


def test_packet_export_cli_emits_identical_utf8_bytes_without_writing(
    review_file: Path,
    review_db: Database,
    reviewed_checklist: SyntheticChecklistReceipt,
    tmp_path: Path,
) -> None:
    tenant = reviewed_checklist.item.tenant_id
    assessment = reviewed_checklist.original_assessment_id
    draft = draft_synthetic_packet(review_db, tenant, assessment)
    receipt = approve_synthetic_packet(
        review_db,
        tenant,
        assessment,
        expected_sha256=draft.content_sha256(),
        review=ReviewRecord(
            reviewer_id=uuid4(),
            reviewed_at=datetime.now(UTC),
            reason=(
                "Approbation du dossier vérifié.\n"
                "![Illustration](https://example.com/image.png) "
                "<img src='https://example.com/second.png'>"
            ),
        ),
    )
    command = [
        sys.executable,
        "-m",
        "caretrace_api.synthetic_checklist",
        "--database",
        str(review_file),
        "--tenant-id",
        str(tenant),
        "--assessment-id",
        str(assessment),
        "export-packet",
    ]
    before = sha256(review_file.read_bytes()).digest()
    outputs = [
        subprocess.run(
            command,
            capture_output=True,
            check=True,
            timeout=15,
            env={**os.environ, "PYTHONIOENCODING": "ascii"},
        ).stdout
        for _ in range(2)
    ]
    assert outputs[0] == outputs[1]
    assert outputs[0].startswith(b"# Provisional inspection-preparation packet\n")
    assert outputs[0].endswith(b"\n") and b"\r" not in outputs[0]
    markdown = outputs[0].decode("utf-8")
    approval = receipt.packet.approval
    assert f"- Packet content SHA-256: `{draft.content_sha256()}`\n" in markdown
    assert f"- Approved by: {approval.review.reviewer_id}\n" in markdown
    assert (
        f"- Approved at (UTC): {approval.review.reviewed_at.isoformat()}\n" in markdown
    )
    assert (
        "- Approval reason: Approbation du dossier vérifié. "
        r"\!\[Illustration\](https://example.com/image.png) "
        "&lt;img src='https://example.com/second.png'&gt;\n" in markdown
    )
    assert (
        f"- Approval audit event: {receipt.audit_event.id} (sequence 5)\n" in markdown
    )
    assert "- State: reviewed\n" in markdown
    assert f"- Evidence reference: {SYNTHETIC_EVIDENCE_REFERENCE}\n" in markdown
    assert "- Evidence review reason: Protocole fictif vérifié.\n" in markdown
    manifest, sections = load_verified_snapshot(public_ipac._SNAPSHOTS[1])
    citation = reviewed_checklist.item.source
    section = next(entry for entry in sections if entry.id == citation.section_id)
    assert f"- Section: [{section.locator}](<{section.citation_url}>)\n" in markdown
    assert f"- Jurisdiction: {manifest.document.jurisdiction}\n" in markdown
    version = manifest.version
    assert f"- Version: [{version.version}](<{version.version_url}>)\n" in markdown
    assert f"- Effective from: {version.effective_from}\n" in markdown
    assert f"- Effective until (exclusive): {version.effective_until}\n" in markdown
    assert f"- Retrieved at (UTC): {version.retrieved_at.isoformat()}\n" in markdown
    assert f"- Original source SHA-256: `{version.original_sha256}`\n" in markdown
    assert (
        f"- Citation offsets (Unicode code points): `[{citation.start}, {citation.end})`\n"
        in markdown
    )
    rendered_quote = markdown.split("\n~~~text\n", 1)[1].removesuffix("\n~~~\n")
    assert rendered_quote == section.text[citation.start : citation.end]
    packet_file = tmp_path / "approved packet.md"
    packet_file.write_bytes(outputs[0])
    verified = subprocess.run(
        [*command[:-1], "verify-packet", str(packet_file)],
        capture_output=True,
        timeout=15,
        check=False,
    )
    assert verified.returncode == 0, verified.stderr
    assert verified.stdout.splitlines() == [
        b"Saved Markdown matches the approved packet byte for byte."
    ]
    assert verified.stderr == b""
    assert packet_file.read_bytes() == outputs[0]
    missing_file = tmp_path / "missing packet.md"
    for unreadable_path in (missing_file, tmp_path):
        refused = subprocess.run(
            [*command[:-1], "verify-packet", str(unreadable_path)],
            capture_output=True,
            timeout=15,
            check=False,
        )
        assert refused.returncode == 2 and refused.stdout == b""
        assert b"could not read the selected Markdown file" in refused.stderr
    assert not missing_file.exists()
    assert sha256(review_file.read_bytes()).digest() == before


@pytest.mark.parametrize(
    ("original", "replacement"),
    [
        pytest.param(b"shall implement", b"must implement", id="quote"),
        pytest.param(b"Synthetic approval.", b"Different approval.", id="approval"),
        pytest.param(b"\n", b"\r\n", id="line-endings"),
        pytest.param(b"\n~~~\n", b"\n~~~\n\xff", id="trailing-byte"),
    ],
)
def test_verify_packet_rejects_changed_markdown_bytes(
    review_file: Path,
    review_db: Database,
    reviewed_checklist: SyntheticChecklistReceipt,
    tmp_path: Path,
    original: bytes,
    replacement: bytes,
) -> None:
    tenant = reviewed_checklist.item.tenant_id
    assessment = reviewed_checklist.original_assessment_id
    draft = draft_synthetic_packet(review_db, tenant, assessment)
    approve_synthetic_packet(
        review_db,
        tenant,
        assessment,
        expected_sha256=draft.content_sha256(),
        review=ReviewRecord(
            reviewer_id=uuid4(),
            reviewed_at=datetime.now(UTC),
            reason="Synthetic approval.",
        ),
    )
    scope = ("--tenant-id", str(tenant), "--assessment-id", str(assessment))
    exported = run_review(
        review_file, *scope, "export-packet", module="synthetic_checklist"
    )
    assert exported.returncode == 0, exported.stderr
    expected = exported.stdout.encode()
    changed = expected.replace(original, replacement)
    assert changed != expected
    packet_file = tmp_path / "edited packet.md"
    packet_file.write_bytes(changed)
    before = sha256(review_file.read_bytes()).digest()
    result = run_review(
        review_file,
        *scope,
        "verify-packet",
        str(packet_file),
        module="synthetic_checklist",
    )
    assert result.returncode == 2 and result.stdout == ""
    assert "saved Markdown does not match the approved packet" in result.stderr
    assert packet_file.read_bytes() == changed
    assert sha256(review_file.read_bytes()).digest() == before


def test_packet_export_refuses_a_reviewed_draft_without_approval(
    review_file: Path, reviewed_checklist: SyntheticChecklistReceipt
) -> None:
    assert_packet_export_refused(
        review_file,
        reviewed_checklist.item.tenant_id,
        reviewed_checklist.original_assessment_id,
        diagnostic="no saved approval for this packet",
    )


@pytest.mark.parametrize(
    ("field", "value", "diagnostic"),
    [
        ("reason", " ", "at least 1 character"),
        ("reviewer-id", "invalid", "invalid UUID value"),
        ("content-sha256", "invalid", "does not match the packet draft"),
    ],
)
def test_packet_approval_cli_rejects_invalid_approval_input(
    review_db: Database,
    review_file: Path,
    reviewed_checklist: SyntheticChecklistReceipt,
    field: str,
    value: str,
    diagnostic: str,
) -> None:
    tenant = reviewed_checklist.item.tenant_id
    assessment = reviewed_checklist.original_assessment_id
    draft = draft_synthetic_packet(review_db, tenant, assessment)
    args = {
        "reason": "Synthetic approval.",
        "reviewer-id": str(uuid4()),
        "content-sha256": draft.content_sha256(),
    }
    args[field] = value
    before = sha256(review_file.read_bytes()).digest()
    rejected = run_review(
        review_file,
        "--tenant-id",
        str(tenant),
        "--assessment-id",
        str(assessment),
        "approve-packet",
        *(f"--{key}={entry}" for key, entry in args.items()),
        module="synthetic_checklist",
    )
    assert rejected.returncode == 2
    assert diagnostic in rejected.stderr
    assert rejected.stdout == ""
    assert sha256(review_file.read_bytes()).digest() == before


@pytest.mark.parametrize("changed_draft", [False, True])
def test_packet_approval_rejects_wrong_or_stale_digest_without_writing(
    review_db: Database,
    review_file: Path,
    reviewed_checklist: SyntheticChecklistReceipt,
    changed_draft: bool,
) -> None:
    item = reviewed_checklist.item
    scope = (review_db, item.tenant_id, reviewed_checklist.original_assessment_id)
    original = draft_synthetic_packet(*scope)
    candidate = sha256(b"A different synthetic packet").hexdigest()
    if changed_draft:
        edited = item.model_copy(update={"rationale": "A revised synthetic rationale."})
        with review_db.session() as session:
            session.execute(
                update(checklist_items)
                .where(
                    checklist_items.c.tenant_id == item.tenant_id,
                    checklist_items.c.id == item.id,
                )
                .values(payload=edited.model_dump(mode="json"))
            )
        candidate = original.content_sha256()
        rebuilt = draft_synthetic_packet(*scope)
        assert rebuilt.id == original.id and rebuilt.content_sha256() != candidate
    before = sha256(review_file.read_bytes()).digest()
    with pytest.raises(ValueError, match="expected content SHA-256 does not match"):
        approve_synthetic_packet(
            *scope,
            expected_sha256=candidate,
            review=ReviewRecord(
                reviewer_id=uuid4(),
                reviewed_at=datetime.now(UTC),
                reason="Synthetic packet approval.",
            ),
        )
    assert sha256(review_file.read_bytes()).digest() == before


@pytest.mark.parametrize("foreign_tenant", [True, False])
def test_packet_approval_readback_and_export_reject_wrong_scope(
    review_file: Path,
    review_db: Database,
    reviewed_checklist: SyntheticChecklistReceipt,
    foreign_tenant: bool,
) -> None:
    tenant = reviewed_checklist.item.tenant_id
    assessment = reviewed_checklist.original_assessment_id
    draft = draft_synthetic_packet(review_db, tenant, assessment)
    alternate_scope = (uuid4(), assessment) if foreign_tenant else (tenant, uuid4())
    review = ReviewRecord(
        reviewer_id=uuid4(), reviewed_at=datetime.now(UTC), reason="Synthetic approval."
    )
    with pytest.raises(ValueError, match="no saved July 1 surveillance override"):
        approve_synthetic_packet(
            review_db,
            *alternate_scope,
            expected_sha256=draft.content_sha256(),
            review=review,
        )
    recorded = approve_synthetic_packet(
        review_db,
        tenant,
        assessment,
        expected_sha256=draft.content_sha256(),
        review=review,
    )
    with pytest.raises(ValueError, match="no saved July 1 surveillance override"):
        read_synthetic_packet_approval(review_db, *alternate_scope)
    assert_packet_export_refused(
        review_file,
        *alternate_scope,
        diagnostic="no saved July 1 surveillance override",
    )
    assert read_synthetic_packet_approval(review_db, tenant, assessment) == recorded
    assert recorded.audit_event.sequence == 5


def test_repeated_packet_approval_preserves_first_reviewer_and_audit(
    review_db: Database, reviewed_checklist: SyntheticChecklistReceipt
) -> None:
    tenant = reviewed_checklist.item.tenant_id
    scope = (review_db, tenant, reviewed_checklist.original_assessment_id)
    digest = draft_synthetic_packet(*scope).content_sha256()
    first = ReviewRecord(
        reviewer_id=uuid4(), reviewed_at=datetime.now(UTC), reason="First approval."
    )
    recorded = approve_synthetic_packet(*scope, expected_sha256=digest, review=first)
    second = ReviewRecord(
        reviewer_id=uuid4(), reviewed_at=datetime.now(UTC), reason="Second approval."
    )
    with pytest.raises(ValueError, match="an approval already exists"):
        approve_synthetic_packet(*scope, expected_sha256=digest, review=second)
    assert read_synthetic_packet_approval(*scope) == recorded
    with review_db.session() as session:
        events = WorkflowStore(session, tenant).list_events()
    assert len(events) == 5 and events[-1] == recorded.audit_event


def test_failed_packet_approval_audit_rolls_back_the_approval_and_sequence(
    review_db: Database, reviewed_checklist: SyntheticChecklistReceipt
) -> None:
    tenant = reviewed_checklist.item.tenant_id
    scope = (review_db, tenant, reviewed_checklist.original_assessment_id)
    draft = draft_synthetic_packet(*scope)
    review = ReviewRecord(
        reviewer_id=uuid4(), reviewed_at=datetime.now(UTC), reason="Synthetic approval."
    )
    with review_db.engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TRIGGER reject_test_packet AFTER INSERT ON audit_events "
                "WHEN NEW.action = 'export_approved' "
                "BEGIN SELECT RAISE(ABORT, 'test approval audit failure'); END"
            )
        )
    with pytest.raises(IntegrityError, match="test approval audit failure"):
        approve_synthetic_packet(
            *scope, expected_sha256=draft.content_sha256(), review=review
        )
    with pytest.raises(ValueError, match="no saved approval"):
        read_synthetic_packet_approval(*scope)
    with review_db.session() as session:
        store = WorkflowStore(session, tenant)
        assert len(store.list_events()) == 4
        assert store.get_packet_approval_event(draft.id) is None
    with review_db.engine.begin() as connection:
        connection.execute(text("DROP TRIGGER reject_test_packet"))
    recorded = approve_synthetic_packet(
        *scope, expected_sha256=draft.content_sha256(), review=review
    )
    assert recorded.audit_event.sequence == 5
    assert read_synthetic_packet_approval(*scope) == recorded


def test_competing_packet_approvals_commit_one_decision_and_event(
    review_db: Database, reviewed_checklist: SyntheticChecklistReceipt
) -> None:
    tenant = reviewed_checklist.item.tenant_id
    scope = (review_db, tenant, reviewed_checklist.original_assessment_id)
    digest = draft_synthetic_packet(*scope).content_sha256()
    before_insert = Barrier(2, timeout=10)

    def synchronize_inserts(
        _conn: object, _cursor: object, sql: str, *_args: object
    ) -> None:
        if sql.startswith("INSERT INTO export_approvals"):
            before_insert.wait()

    def approve(reviewer_id: UUID) -> SyntheticPacketApprovalReceipt | None:
        try:
            return approve_synthetic_packet(
                *scope,
                expected_sha256=digest,
                review=ReviewRecord(
                    reviewer_id=reviewer_id,
                    reviewed_at=datetime.now(UTC),
                    reason="Synthetic approval.",
                ),
            )
        except OperationalError as error:
            assert "database is locked" in str(error.orig)
            return None

    event.listen(review_db.engine, "before_cursor_execute", synchronize_inserts)
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            attempts = list(executor.map(approve, (uuid4(), uuid4())))
    finally:
        event.remove(review_db.engine, "before_cursor_execute", synchronize_inserts)
    winners = [receipt for receipt in attempts if receipt is not None]
    assert len(winners) == 1
    assert read_synthetic_packet_approval(*scope) == winners[0]
    with review_db.session() as session:
        events = WorkflowStore(session, tenant).list_events()
    assert len(events) == 5 and events[-1] == winners[0].audit_event


@pytest.mark.parametrize("changed_field", ["reviewer_id", "reviewed_at"])
def test_packet_readback_rejects_approval_that_disagrees_with_its_audit_event(
    review_file: Path,
    review_db: Database,
    reviewed_checklist: SyntheticChecklistReceipt,
    changed_field: str,
) -> None:
    scope = (
        review_db,
        reviewed_checklist.item.tenant_id,
        reviewed_checklist.original_assessment_id,
    )
    draft = draft_synthetic_packet(*scope)
    review = ReviewRecord(
        reviewer_id=uuid4(), reviewed_at=datetime.now(UTC), reason="Synthetic approval."
    )
    receipt = approve_synthetic_packet(
        *scope, expected_sha256=draft.content_sha256(), review=review
    )
    changes = {
        "reviewer_id": uuid4(),
        "reviewed_at": review.reviewed_at + timedelta(seconds=1),
    }
    payload = receipt.packet.model_dump(mode="json")
    altered_review = review.model_copy(update={changed_field: changes[changed_field]})
    payload["approval"]["review"] = altered_review.model_dump(mode="json")
    with review_db.session() as session:
        session.execute(
            update(export_approvals)
            .where(export_approvals.c.packet_id == draft.id)
            .values(payload=payload)
        )
    with pytest.raises(ValueError, match="does not match its audit history"):
        read_synthetic_packet_approval(*scope)
    assert_packet_export_refused(
        review_file, *scope[1:], diagnostic="does not match its audit history"
    )


def test_packet_readback_requires_a_saved_approval_audit_event(
    review_file: Path,
    review_db: Database,
    reviewed_checklist: SyntheticChecklistReceipt,
    tmp_path: Path,
) -> None:
    scope = (
        review_db,
        reviewed_checklist.item.tenant_id,
        reviewed_checklist.original_assessment_id,
    )
    draft = draft_synthetic_packet(*scope)
    receipt = approve_synthetic_packet(
        *scope,
        expected_sha256=draft.content_sha256(),
        review=ReviewRecord(
            reviewer_id=uuid4(),
            reviewed_at=datetime.now(UTC),
            reason="Synthetic approval.",
        ),
    )
    cli_scope = ("--tenant-id", str(scope[1]), "--assessment-id", str(scope[2]))
    exported = run_review(
        review_file, *cli_scope, "export-packet", module="synthetic_checklist"
    )
    assert exported.returncode == 0, exported.stderr
    packet_file = tmp_path / "previously approved.md"
    original_markdown = exported.stdout.encode()
    packet_file.write_bytes(original_markdown)
    with review_db.engine.begin() as connection:
        connection.execute(text("DROP TRIGGER audit_events_no_delete"))
        connection.execute(
            delete(audit_events).where(audit_events.c.id == receipt.audit_event.id)
        )
    with pytest.raises(ValueError, match="does not match its audit history"):
        read_synthetic_packet_approval(*scope)
    assert_packet_export_refused(
        review_file, *scope[1:], diagnostic="does not match its audit history"
    )
    before = sha256(review_file.read_bytes()).digest()
    refused = run_review(
        review_file,
        *cli_scope,
        "verify-packet",
        str(packet_file),
        module="synthetic_checklist",
    )
    assert refused.returncode == 2 and refused.stdout == ""
    assert "does not match its audit history" in refused.stderr
    assert packet_file.read_bytes() == original_markdown
    assert sha256(review_file.read_bytes()).digest() == before


@pytest.mark.parametrize("changed_column", ["packet_sha256", "approval_id"])
def test_packet_readback_rejects_conflicting_indexed_approval_metadata(
    review_db: Database,
    reviewed_checklist: SyntheticChecklistReceipt,
    changed_column: str,
) -> None:
    tenant = reviewed_checklist.item.tenant_id
    scope = (review_db, tenant, reviewed_checklist.original_assessment_id)
    draft = draft_synthetic_packet(*scope)
    approve_synthetic_packet(
        *scope,
        expected_sha256=draft.content_sha256(),
        review=ReviewRecord(
            reviewer_id=uuid4(),
            reviewed_at=datetime.now(UTC),
            reason="Synthetic approval.",
        ),
    )
    altered: dict[str, UUID | str] = {
        "packet_sha256": sha256(b"Another synthetic packet").hexdigest(),
        "approval_id": uuid4(),
    }
    with review_db.session() as session:
        session.execute(
            update(export_approvals)
            .where(
                export_approvals.c.tenant_id == tenant,
                export_approvals.c.packet_id == draft.id,
            )
            .values(**{changed_column: altered[changed_column]})
        )
    with pytest.raises(ValueError, match="saved approval metadata does not match"):
        read_synthetic_packet_approval(*scope)


def test_saved_approval_cannot_be_used_to_export_changed_packet_content(
    review_file: Path,
    review_db: Database,
    reviewed_checklist: SyntheticChecklistReceipt,
) -> None:
    item = reviewed_checklist.item
    scope = (review_db, item.tenant_id, reviewed_checklist.original_assessment_id)
    draft = draft_synthetic_packet(*scope)
    receipt = approve_synthetic_packet(
        *scope,
        expected_sha256=draft.content_sha256(),
        review=ReviewRecord(
            reviewer_id=uuid4(),
            reviewed_at=datetime.now(UTC),
            reason="Synthetic approval.",
        ),
    )
    edited = item.model_copy(update={"description": "Edited synthetic request."})
    with review_db.session() as session:
        session.execute(
            update(checklist_items)
            .where(
                checklist_items.c.tenant_id == item.tenant_id,
                checklist_items.c.id == item.id,
            )
            .values(payload=edited.model_dump(mode="json"))
        )
    with pytest.raises(
        ValueError, match="approval does not match the current packet draft"
    ):
        read_synthetic_packet_approval(*scope)
    assert_packet_export_refused(
        review_file,
        item.tenant_id,
        reviewed_checklist.original_assessment_id,
        diagnostic="approval does not match the current packet draft",
    )
    with review_db.session() as session:
        store = WorkflowStore(session, item.tenant_id)
        assert store.get_approval(draft.id) == receipt.packet
        assert store.get_packet_approval_event(draft.id) == receipt.audit_event


def test_packet_rejects_a_replaced_checklist_citation_link(
    review_db: Database, reviewed_checklist: SyntheticChecklistReceipt
) -> None:
    item = reviewed_checklist.item
    changed_citation_id = uuid4()
    changed_citation = reviewed_checklist.source_section.cite(
        item.source.start, item.source.end - 1
    )
    with review_db.session() as session:
        SourceStore(session).add_citation(changed_citation_id, changed_citation)
        session.execute(
            update(checklist_items)
            .where(
                checklist_items.c.id == item.id,
                checklist_items.c.tenant_id == item.tenant_id,
            )
            .values(citation_id=changed_citation_id)
        )
    with pytest.raises(ValueError, match="citation link does not match"):
        draft_synthetic_packet(
            review_db, item.tenant_id, reviewed_checklist.original_assessment_id
        )


@pytest.mark.parametrize("foreign_tenant", [True, False])
def test_packet_cli_rejects_foreign_tenants_and_unknown_assessments(
    review_file: Path,
    reviewed_checklist: SyntheticChecklistReceipt,
    foreign_tenant: bool,
) -> None:
    tenant = uuid4() if foreign_tenant else reviewed_checklist.item.tenant_id
    assessment = (
        reviewed_checklist.original_assessment_id if foreign_tenant else uuid4()
    )
    before = sha256(review_file.read_bytes()).digest()
    result = run_review(
        review_file,
        "--tenant-id",
        str(tenant),
        "--assessment-id",
        str(assessment),
        "draft-packet",
        module="synthetic_checklist",
    )
    assert result.returncode == 2
    assert "no saved July 1 surveillance override" in result.stderr
    assert result.stdout == ""
    assert sha256(review_file.read_bytes()).digest() == before


def test_packet_requires_a_review_across_all_prior_checklist_states(
    review_db: Database,
    saved_checklist: tuple[SyntheticReviewReceipt, SyntheticChecklistReceipt],
) -> None:
    _, needed = saved_checklist
    tenant, original = needed.item.tenant_id, needed.original_assessment_id
    with pytest.raises(ValueError, match="requires a reviewed checklist item"):
        draft_synthetic_packet(review_db, tenant, original)
    owner = uuid4()
    assigned = assign_synthetic_checklist_item(
        review_db, tenant, original, owner_id=owner, actor_id=uuid4()
    )
    assert assigned.item.state is EvidenceState.IN_PROGRESS
    with pytest.raises(ValueError, match="requires a reviewed checklist item"):
        draft_synthetic_packet(review_db, tenant, original)
    submitted = submit_synthetic_checklist_item(
        review_db,
        tenant,
        original,
        actor_id=owner,
        evidence_reference=SYNTHETIC_EVIDENCE_REFERENCE,
    )
    assert submitted.item.state is EvidenceState.READY_FOR_REVIEW
    with pytest.raises(ValueError, match="requires a reviewed checklist item"):
        draft_synthetic_packet(review_db, tenant, original)
    assert read_synthetic_checklist_item(review_db, tenant, original) == submitted


def test_packet_rejects_a_reviewed_item_without_its_audit_event(
    review_db: Database, submitted_checklist: SyntheticChecklistReceipt
) -> None:
    submitted = submitted_checklist
    tenant, item_id = submitted.item.tenant_id, submitted.item.id
    review = ReviewRecord(
        reviewer_id=uuid4(), reviewed_at=datetime.now(UTC), reason="Unrecorded review."
    )
    altered_item = submitted.item.model_copy(
        update={"state": EvidenceState.REVIEWED, "review": review}
    )
    with review_db.engine.begin() as connection:
        connection.execute(
            update(checklist_items)
            .where(
                checklist_items.c.tenant_id == tenant, checklist_items.c.id == item_id
            )
            .values(payload=altered_item.model_dump(mode="json"))
        )
    with pytest.raises(ValueError, match="does not match its review history"):
        draft_synthetic_packet(review_db, tenant, submitted.original_assessment_id)


def test_checklist_cli_records_and_reopens_the_same_evidence_review(
    review_db: Database,
    review_file: Path,
    submitted_checklist: SyntheticChecklistReceipt,
) -> None:
    submitted = submitted_checklist
    tenant, original = submitted.item.tenant_id, submitted.original_assessment_id
    scope = ("--tenant-id", str(tenant), "--assessment-id", str(original))
    reviewer = uuid4()
    reason = "Synthetic surveillance protocol checked against the cited provision."
    started = datetime.now(UTC)
    result = run_review(
        review_file,
        *scope,
        "review",
        "--reviewer-id",
        str(reviewer),
        "--reason",
        reason,
        module="synthetic_checklist",
    )
    assert result.returncode == 0, result.stderr
    shown = run_review(review_file, *scope, "show", module="synthetic_checklist")
    assert shown.returncode == 0, shown.stderr
    assert shown.stdout == result.stdout
    reviewed = SyntheticChecklistReceipt.model_validate_json(shown.stdout)
    audit = reviewed.review_event
    assert audit is not None
    assert audit.action is AuditAction.EVIDENCE_REVIEWED
    assert (audit.tenant_id, audit.subject_id, audit.actor_id) == (
        tenant,
        submitted.item.id,
        reviewer,
    )
    assert started <= audit.occurred_at <= datetime.now(UTC)
    assert audit.occurred_at.utcoffset() == UTC.utcoffset(None)
    assert reviewed == submitted.model_copy(
        update={
            "item": submitted.item.model_copy(
                update={
                    "state": EvidenceState.REVIEWED,
                    "review": ReviewRecord(
                        reviewer_id=reviewer,
                        reviewed_at=audit.occurred_at,
                        reason=reason,
                    ),
                }
            ),
            "review_event": audit,
        }
    )
    assessment = read_synthetic_override(review_db, original)
    assert assessment is not None
    with review_db.session() as session:
        events = WorkflowStore(session, tenant).list_events()
        assert events == (
            assessment.audit_event,
            submitted.assignment_event,
            submitted.submission_event,
            audit,
        )
        assert tuple(event.sequence for event in events) == (1, 2, 3, 4)


@pytest.mark.parametrize(
    ("review_args", "message"),
    [
        (("--reviewer-id", str(UUID(int=1))), "required: --reason"),
        (("--reason", "Synthetic reason."), "required: --reviewer-id"),
        (("--reviewer-id", str(UUID(int=1)), "--reason", " "), "at least 1 character"),
        (("--reviewer-id", "invalid", "--reason", "Synthetic reason."), "invalid UUID"),
    ],
)
def test_checklist_cli_requires_a_reviewer_and_nonblank_reason(
    review_db: Database,
    review_file: Path,
    submitted_checklist: SyntheticChecklistReceipt,
    review_args: tuple[str, ...],
    message: str,
) -> None:
    tenant = submitted_checklist.item.tenant_id
    original = submitted_checklist.original_assessment_id
    result = run_review(
        review_file,
        "--tenant-id",
        str(tenant),
        "--assessment-id",
        str(original),
        "review",
        *review_args,
        module="synthetic_checklist",
    )
    assert result.returncode == 2
    assert message in result.stderr
    assert (
        read_synthetic_checklist_item(review_db, tenant, original)
        == submitted_checklist
    )


def test_foreign_tenant_and_owner_cannot_review_checklist_evidence(
    review_db: Database,
    submitted_checklist: SyntheticChecklistReceipt,
) -> None:
    submitted = submitted_checklist
    tenant, original = submitted.item.tenant_id, submitted.original_assessment_id
    owner = submitted.item.owner_id
    assert owner is not None
    foreign = uuid4()
    with review_db.session() as session:
        history = WorkflowStore(session, tenant).list_events()
    for scope, reviewer, error in (
        (tenant, owner, "reviewer must differ from the owner"),
        (foreign, uuid4(), "no saved July 1 surveillance override"),
    ):
        review = ReviewRecord(
            reviewer_id=reviewer,
            reviewed_at=datetime.now(UTC),
            reason="Synthetic reason.",
        )
        with pytest.raises(ValueError, match=error):
            review_synthetic_checklist_item(review_db, scope, original, review)
    assert read_synthetic_checklist_item(review_db, tenant, original) == submitted
    with review_db.session() as session:
        assert WorkflowStore(session, tenant).list_events() == history
        assert WorkflowStore(session, foreign).list_events() == ()


def test_checklist_evidence_can_be_reviewed_only_once_after_submission(
    review_db: Database,
    saved_checklist: tuple[SyntheticReviewReceipt, SyntheticChecklistReceipt],
) -> None:
    assessment, draft = saved_checklist
    tenant, original = draft.item.tenant_id, draft.original_assessment_id

    def review() -> SyntheticChecklistReceipt:
        return review_synthetic_checklist_item(
            review_db,
            tenant,
            original,
            ReviewRecord(
                reviewer_id=uuid4(),
                reviewed_at=datetime.now(UTC),
                reason="Synthetic reason.",
            ),
        )

    with pytest.raises(ValueError, match="only submitted checklist evidence"):
        review()
    assert read_synthetic_checklist_item(review_db, tenant, original) == draft
    owner = uuid4()
    assigned = assign_synthetic_checklist_item(
        review_db, tenant, original, owner_id=owner, actor_id=uuid4()
    )
    with pytest.raises(ValueError, match="only submitted checklist evidence"):
        review()
    assert read_synthetic_checklist_item(review_db, tenant, original) == assigned
    submitted = submit_synthetic_checklist_item(
        review_db,
        tenant,
        original,
        actor_id=owner,
        evidence_reference=SYNTHETIC_EVIDENCE_REFERENCE,
    )
    reviewed = review()
    with pytest.raises(ValueError, match="only submitted checklist evidence"):
        review()
    assert read_synthetic_checklist_item(review_db, tenant, original) == reviewed
    with review_db.session() as session:
        store = WorkflowStore(session, tenant)
        assert store.list_events() == (
            assessment.audit_event,
            assigned.assignment_event,
            submitted.submission_event,
            reviewed.review_event,
        )
        assert (
            WorkflowStore(session, uuid4()).get_checklist_review(draft.item.id) is None
        )


def test_failed_evidence_review_audit_rolls_back_item_and_sequence(
    review_db: Database,
    submitted_checklist: SyntheticChecklistReceipt,
) -> None:
    submitted = submitted_checklist
    tenant, original = submitted.item.tenant_id, submitted.original_assessment_id
    review = ReviewRecord(
        reviewer_id=uuid4(), reviewed_at=datetime.now(UTC), reason="Synthetic reason."
    )
    with review_db.engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TRIGGER reject_test_review AFTER INSERT ON audit_events "
                "WHEN NEW.action = 'evidence_reviewed' "
                "BEGIN SELECT RAISE(FAIL, 'test evidence review audit failure'); END"
            )
        )
    with review_db.session() as session:
        store = WorkflowStore(session, tenant)
        history = store.list_events()
        with pytest.raises(IntegrityError, match="test evidence review audit failure"):
            store.review_checklist_item(submitted.item.id, review, uuid4())
        assert store.get_checklist_item(submitted.item.id) == submitted.item
        assert store.list_events() == history
        assert store.get_checklist_review(submitted.item.id) is None
    assert read_synthetic_checklist_item(review_db, tenant, original) == submitted

    with review_db.engine.begin() as connection:
        connection.execute(text("DROP TRIGGER reject_test_review"))
    reviewed = review_synthetic_checklist_item(review_db, tenant, original, review)
    assert reviewed.review_event is not None
    assert reviewed.review_event.sequence == history[-1].sequence + 1
    assert read_synthetic_checklist_item(review_db, tenant, original) == reviewed


def test_evidence_review_rejects_a_decision_older_than_the_submission(
    review_db: Database,
    submitted_checklist: SyntheticChecklistReceipt,
) -> None:
    submitted = submitted_checklist
    tenant, original = submitted.item.tenant_id, submitted.original_assessment_id
    assert submitted.submission_event is not None
    backdated = ReviewRecord(
        reviewer_id=uuid4(),
        reviewed_at=submitted.submission_event.occurred_at - timedelta(seconds=1),
        reason="Synthetic reason.",
    )
    with pytest.raises(ValueError, match="review cannot precede submission"):
        review_synthetic_checklist_item(review_db, tenant, original, backdated)
    assert read_synthetic_checklist_item(review_db, tenant, original) == submitted


def test_reviewed_checklist_cannot_be_read_or_reviewed_after_a_state_reset(
    review_db: Database,
    submitted_checklist: SyntheticChecklistReceipt,
) -> None:
    submitted = submitted_checklist
    tenant, original = submitted.item.tenant_id, submitted.original_assessment_id
    review = ReviewRecord(
        reviewer_id=uuid4(), reviewed_at=datetime.now(UTC), reason="Synthetic reason."
    )
    reviewed = review_synthetic_checklist_item(review_db, tenant, original, review)
    with review_db.engine.begin() as connection:
        connection.execute(
            update(checklist_items)
            .where(
                checklist_items.c.tenant_id == tenant,
                checklist_items.c.id == submitted.item.id,
            )
            .values(payload=submitted.item.model_dump(mode="json"))
        )
    with pytest.raises(ValueError, match="does not match its review history"):
        read_synthetic_checklist_item(review_db, tenant, original)
    with pytest.raises(ValueError, match="does not match its review history"):
        review_synthetic_checklist_item(review_db, tenant, original, review)
    with review_db.session() as session:
        store = WorkflowStore(session, tenant)
        assert store.list_events()[-1] == reviewed.review_event
        assert len(store.list_events()) == 4


@pytest.mark.parametrize("changed_field", ["reviewer_id", "reviewed_at"])
def test_review_readback_rejects_inconsistent_audit_actor_or_time(
    review_db: Database,
    submitted_checklist: SyntheticChecklistReceipt,
    changed_field: str,
) -> None:
    submitted = submitted_checklist
    tenant, original = submitted.item.tenant_id, submitted.original_assessment_id
    review = ReviewRecord(
        reviewer_id=uuid4(), reviewed_at=datetime.now(UTC), reason="Synthetic reason."
    )
    reviewed = review_synthetic_checklist_item(review_db, tenant, original, review)
    changes = {
        "reviewer_id": uuid4(),
        "reviewed_at": review.reviewed_at + timedelta(seconds=1),
    }
    changed_review = review.model_copy(update={changed_field: changes[changed_field]})
    altered_item = reviewed.item.model_copy(update={"review": changed_review})
    with review_db.engine.begin() as connection:
        connection.execute(
            update(checklist_items)
            .where(
                checklist_items.c.tenant_id == tenant,
                checklist_items.c.id == reviewed.item.id,
            )
            .values(payload=altered_item.model_dump(mode="json"))
        )
    with pytest.raises(ValueError, match="does not match its review history"):
        read_synthetic_checklist_item(review_db, tenant, original)
    with pytest.raises(ValueError, match="does not match its review history"):
        draft_synthetic_packet(review_db, tenant, original)


def test_checklist_review_rejects_a_replaced_submission_reference(
    review_db: Database,
    submitted_checklist: SyntheticChecklistReceipt,
) -> None:
    submitted = submitted_checklist
    tenant, original = submitted.item.tenant_id, submitted.original_assessment_id
    altered_item = submitted.item.model_copy(
        update={"evidence_reference": "other-protocol"}
    )
    with review_db.engine.begin() as connection:
        connection.execute(
            update(checklist_items)
            .where(
                checklist_items.c.tenant_id == tenant,
                checklist_items.c.id == submitted.item.id,
            )
            .values(payload=altered_item.model_dump(mode="json"))
        )
    review = ReviewRecord(
        reviewer_id=uuid4(), reviewed_at=datetime.now(UTC), reason="Synthetic reason."
    )
    with pytest.raises(ValueError, match="does not match its submission history"):
        review_synthetic_checklist_item(review_db, tenant, original, review)
    with review_db.session() as session:
        store = WorkflowStore(session, tenant)
        assert store.get_checklist_item(submitted.item.id) == altered_item
        assert store.get_checklist_review(submitted.item.id) is None
        assert store.list_events()[-1] == submitted.submission_event


def test_concurrent_checklist_reviews_commit_one_decision_and_event(
    review_db: Database,
    submitted_checklist: SyntheticChecklistReceipt,
) -> None:
    submitted = submitted_checklist
    tenant, original = submitted.item.tenant_id, submitted.original_assessment_id
    before_update = Barrier(2, timeout=10)

    def synchronize_updates(
        _conn: object, _cursor: object, sql: str, *_args: object
    ) -> None:
        if sql.startswith("UPDATE checklist_items"):
            before_update.wait()

    def review(reviewer_id: UUID) -> SyntheticChecklistReceipt | None:
        try:
            return review_synthetic_checklist_item(
                review_db,
                tenant,
                original,
                ReviewRecord(
                    reviewer_id=reviewer_id,
                    reviewed_at=datetime.now(UTC),
                    reason="Synthetic reason.",
                ),
            )
        except OperationalError as exc:
            assert "database is locked" in str(exc.orig)
        except ValueError as exc:
            assert str(exc) == "checklist item changed before evidence review"
        return None

    event.listen(review_db.engine, "before_cursor_execute", synchronize_updates)
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            attempts = list(executor.map(review, (uuid4(), uuid4())))
    finally:
        event.remove(review_db.engine, "before_cursor_execute", synchronize_updates)
    winners = [receipt for receipt in attempts if receipt is not None]
    assert len(winners) == 1
    assert read_synthetic_checklist_item(review_db, tenant, original) == winners[0]
    with review_db.session() as session:
        history = WorkflowStore(session, tenant).list_events()
        assert len(history) == 4
        assert history[1:] == (
            submitted.assignment_event,
            submitted.submission_event,
            winners[0].review_event,
        )


def test_checklist_cli_submits_and_reopens_the_same_audited_evidence(
    review_db: Database,
    review_file: Path,
    assigned_checklist: SyntheticChecklistReceipt,
) -> None:
    assigned = assigned_checklist
    tenant, original = assigned.item.tenant_id, assigned.original_assessment_id
    owner, assignment = assigned.item.owner_id, assigned.assignment_event
    assert owner is not None and assignment is not None
    scope = ("--tenant-id", str(tenant), "--assessment-id", str(original))
    started = datetime.now(UTC)
    result = run_review(
        review_file,
        *scope,
        "submit",
        "--actor-id",
        str(owner),
        "--evidence-reference",
        SYNTHETIC_EVIDENCE_REFERENCE,
        module="synthetic_checklist",
    )
    assert result.returncode == 0, result.stderr
    submitted = SyntheticChecklistReceipt.model_validate_json(result.stdout)
    shown = run_review(review_file, *scope, "show", module="synthetic_checklist")
    assert shown.returncode == 0, shown.stderr
    assert shown.stdout == result.stdout

    submission = submitted.submission_event
    assert submission is not None
    assert submission.action is AuditAction.EVIDENCE_SUBMITTED
    assert submission.sequence == assignment.sequence + 1 == 3
    assert (submission.tenant_id, submission.subject_id, submission.actor_id) == (
        tenant,
        assigned.item.id,
        owner,
    )
    assert started <= submission.occurred_at <= datetime.now(UTC)
    assert submitted == assigned.model_copy(
        update={
            "item": assigned.item.model_copy(
                update={
                    "state": EvidenceState.READY_FOR_REVIEW,
                    "evidence_reference": SYNTHETIC_EVIDENCE_REFERENCE,
                }
            ),
            "submission_event": submission,
        }
    )
    review = read_synthetic_override(review_db, original)
    assert review is not None
    with review_db.session() as session:
        assert WorkflowStore(session, tenant).list_events() == (
            review.audit_event,
            assignment,
            submission,
        )


@pytest.mark.parametrize(
    ("evidence_args", "message"),
    [
        ((), "required: --evidence-reference"),
        (("--evidence-reference", "unknown-protocol"), "invalid choice"),
    ],
)
def test_checklist_cli_requires_the_bundled_evidence_reference(
    review_db: Database,
    review_file: Path,
    assigned_checklist: SyntheticChecklistReceipt,
    evidence_args: tuple[str, ...],
    message: str,
) -> None:
    assigned = assigned_checklist
    tenant, original = assigned.item.tenant_id, assigned.original_assessment_id
    result = run_review(
        review_file,
        "--tenant-id",
        str(tenant),
        "--assessment-id",
        str(original),
        "submit",
        "--actor-id",
        str(assigned.item.owner_id),
        *evidence_args,
        module="synthetic_checklist",
    )
    assert result.returncode == 2
    assert message in result.stderr
    assert read_synthetic_checklist_item(review_db, tenant, original) == assigned


def test_only_the_assigned_tenant_and_owner_can_submit_checklist_evidence(
    review_db: Database, assigned_checklist: SyntheticChecklistReceipt
) -> None:
    assigned = assigned_checklist
    tenant, original = assigned.item.tenant_id, assigned.original_assessment_id
    owner = assigned.item.owner_id
    assert owner is not None
    foreign = uuid4()
    for scope, actor, error in (
        (tenant, uuid4(), "only the assigned owner"),
        (foreign, owner, "no saved July 1 surveillance override"),
    ):
        with pytest.raises(ValueError, match=error):
            submit_synthetic_checklist_item(
                review_db,
                scope,
                original,
                actor_id=actor,
                evidence_reference=SYNTHETIC_EVIDENCE_REFERENCE,
            )
    assert read_synthetic_checklist_item(review_db, tenant, original) == assigned
    with review_db.session() as session:
        assert tuple(
            event.sequence for event in WorkflowStore(session, tenant).list_events()
        ) == (1, 2)
        assert WorkflowStore(session, foreign).list_events() == ()


def test_checklist_evidence_can_be_submitted_only_once_after_assignment(
    review_db: Database,
    saved_checklist: tuple[SyntheticReviewReceipt, SyntheticChecklistReceipt],
) -> None:
    review, draft = saved_checklist
    tenant, original = draft.item.tenant_id, draft.original_assessment_id
    owner = uuid4()

    def submit() -> SyntheticChecklistReceipt:
        return submit_synthetic_checklist_item(
            review_db,
            tenant,
            original,
            actor_id=owner,
            evidence_reference=SYNTHETIC_EVIDENCE_REFERENCE,
        )

    with pytest.raises(ValueError, match="only an in-progress checklist item"):
        submit()
    assert read_synthetic_checklist_item(review_db, tenant, original) == draft
    assigned = assign_synthetic_checklist_item(
        review_db, tenant, original, owner_id=owner, actor_id=uuid4()
    )
    submitted = submit()
    with pytest.raises(ValueError, match="only an in-progress checklist item"):
        submit()
    assert read_synthetic_checklist_item(review_db, tenant, original) == submitted
    with review_db.session() as session:
        assert WorkflowStore(session, tenant).list_events() == (
            review.audit_event,
            assigned.assignment_event,
            submitted.submission_event,
        )
        assert (
            WorkflowStore(session, uuid4()).get_checklist_submission(draft.item.id)
            is None
        )


def test_failed_submission_audit_rolls_back_evidence_state_and_sequence(
    review_db: Database, assigned_checklist: SyntheticChecklistReceipt
) -> None:
    assigned = assigned_checklist
    tenant, original = assigned.item.tenant_id, assigned.original_assessment_id
    owner, assignment = assigned.item.owner_id, assigned.assignment_event
    assert owner is not None and assignment is not None
    with review_db.engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TRIGGER reject_test_submission AFTER INSERT ON audit_events "
                "WHEN NEW.action = 'evidence_submitted' "
                "BEGIN SELECT RAISE(FAIL, 'test submission audit failure'); END"
            )
        )
    with review_db.session() as session:
        store = WorkflowStore(session, tenant)
        history = store.list_events()
        with pytest.raises(IntegrityError, match="test submission audit failure"):
            store.submit_checklist_item(
                assigned.item.id,
                SYNTHETIC_EVIDENCE_REFERENCE,
                owner,
                datetime.now(UTC),
                uuid4(),
            )
        assert store.get_checklist_item(assigned.item.id) == assigned.item
        assert store.list_events() == history
    assert read_synthetic_checklist_item(review_db, tenant, original) == assigned

    with review_db.engine.begin() as connection:
        connection.execute(text("DROP TRIGGER reject_test_submission"))
    submitted = submit_synthetic_checklist_item(
        review_db,
        tenant,
        original,
        actor_id=owner,
        evidence_reference=SYNTHETIC_EVIDENCE_REFERENCE,
    )
    assert submitted.submission_event is not None
    assert submitted.submission_event.sequence == assignment.sequence + 1
    assert read_synthetic_checklist_item(review_db, tenant, original) == submitted


def test_checklist_readback_rejects_a_submitted_item_reset_to_in_progress(
    review_db: Database, assigned_checklist: SyntheticChecklistReceipt
) -> None:
    assigned = assigned_checklist
    tenant, original = assigned.item.tenant_id, assigned.original_assessment_id
    owner = assigned.item.owner_id
    assert owner is not None

    def submit() -> SyntheticChecklistReceipt:
        return submit_synthetic_checklist_item(
            review_db,
            tenant,
            original,
            actor_id=owner,
            evidence_reference=SYNTHETIC_EVIDENCE_REFERENCE,
        )

    submitted = submit()
    with review_db.engine.begin() as connection:
        connection.execute(
            update(checklist_items)
            .where(
                checklist_items.c.tenant_id == tenant,
                checklist_items.c.id == assigned.item.id,
            )
            .values(payload=assigned.item.model_dump(mode="json"))
        )
    with pytest.raises(ValueError, match="does not match its submission history"):
        read_synthetic_checklist_item(review_db, tenant, original)
    with pytest.raises(ValueError, match="does not match its audit history"):
        submit()
    with review_db.session() as session:
        store = WorkflowStore(session, tenant)
        assert (
            store.get_checklist_submission(assigned.item.id)
            == submitted.submission_event
        )


def test_concurrent_submissions_commit_one_evidence_reference_and_event(
    review_db: Database, assigned_checklist: SyntheticChecklistReceipt
) -> None:
    assigned = assigned_checklist
    tenant, original = assigned.item.tenant_id, assigned.original_assessment_id
    owner = assigned.item.owner_id
    assert owner is not None
    before_update = Barrier(2, timeout=10)

    def synchronize_updates(
        _conn: object, _cursor: object, sql: str, *_args: object
    ) -> None:
        if sql.startswith("UPDATE checklist_items"):
            before_update.wait()

    def submit(actor_id: UUID) -> SyntheticChecklistReceipt | None:
        try:
            return submit_synthetic_checklist_item(
                review_db,
                tenant,
                original,
                actor_id=actor_id,
                evidence_reference=SYNTHETIC_EVIDENCE_REFERENCE,
            )
        except OperationalError as exc:
            assert "database is locked" in str(exc.orig)
        except ValueError as exc:
            assert str(exc) == "checklist item changed before evidence submission"
        return None

    event.listen(review_db.engine, "before_cursor_execute", synchronize_updates)
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            attempts = list(executor.map(submit, (owner, owner)))
    finally:
        event.remove(review_db.engine, "before_cursor_execute", synchronize_updates)
    submitted = [receipt for receipt in attempts if receipt is not None]
    assert len(submitted) == 1
    assert read_synthetic_checklist_item(review_db, tenant, original) == submitted[0]
    with review_db.session() as session:
        history = WorkflowStore(session, tenant).list_events()
        assert len(history) == 3
        assert history[1:] == (assigned.assignment_event, submitted[0].submission_event)


def test_checklist_cli_assigns_and_reopens_the_same_audited_item(
    review_db: Database,
    review_file: Path,
    saved_checklist: tuple[SyntheticReviewReceipt, SyntheticChecklistReceipt],
) -> None:
    review, draft = saved_checklist
    tenant, original = draft.item.tenant_id, draft.original_assessment_id
    scope = ("--tenant-id", str(tenant), "--assessment-id", str(original))
    owner, actor, started = uuid4(), uuid4(), datetime.now(UTC)
    result = run_review(
        review_file,
        *scope,
        "assign",
        "--owner-id",
        str(owner),
        "--actor-id",
        str(actor),
        module="synthetic_checklist",
    )
    assert result.returncode == 0, result.stderr
    assigned = SyntheticChecklistReceipt.model_validate_json(result.stdout)
    shown = run_review(review_file, *scope, "show", module="synthetic_checklist")
    assert shown.returncode == 0, shown.stderr
    assert SyntheticChecklistReceipt.model_validate_json(shown.stdout) == assigned

    event = assigned.assignment_event
    assert event is not None
    assert event.action is AuditAction.EVIDENCE_ASSIGNED
    assert event.sequence == review.audit_event.sequence + 1
    assert (event.subject_id, event.tenant_id, event.actor_id) == (
        draft.item.id,
        tenant,
        actor,
    )
    assert started <= event.occurred_at <= datetime.now(UTC)
    assert assigned == draft.model_copy(
        update={
            "item": draft.item.model_copy(
                update={"owner_id": owner, "state": EvidenceState.IN_PROGRESS}
            ),
            "assignment_event": event,
        }
    )
    assert read_synthetic_override(review_db, original) == review
    with review_db.session() as session:
        assert WorkflowStore(session, tenant).list_events() == (
            review.audit_event,
            event,
        )


def test_cli_reopens_the_exact_decision_audit_and_evidence(review_file: Path) -> None:
    as_of = date(2025, 7, 1)
    comparison = compare_policy_example(PolicyExample.AMBIGUOUS, as_of)
    assert comparison.status == "assessed"
    support = comparison.searched_excerpts[1]
    reviewer, started = uuid4(), datetime.now(UTC)
    reason = "The synthetic wording partially covers the obligation."
    recorded = run_review(
        review_file,
        "record",
        "--reviewer-id",
        str(reviewer),
        "--reason",
        reason,
        "--label",
        CoverageLabel.PARTIAL,
        "--supporting-excerpt-id",
        str(support.id),
    )
    assert recorded.returncode == 0, recorded.stderr
    receipt = SyntheticReviewReceipt.model_validate_json(recorded.stdout)
    saved = run_review(
        review_file, "show", "--assessment-id", str(receipt.decision.original.id)
    )
    assert saved.returncode == 0, saved.stderr
    assert SyntheticReviewReceipt.model_validate_json(saved.stdout) == receipt

    decision, event = receipt.decision, receipt.audit_event
    assert decision.original == comparison.assessment
    assert decision.original.label is CoverageLabel.NEEDS_REVIEW
    assert decision.revised.label is CoverageLabel.PARTIAL
    assert decision.revised.supporting_passages == (support,)
    assert (decision.review.reviewer_id, decision.review.reason) == (reviewer, reason)
    assert started <= decision.review.reviewed_at <= datetime.now(UTC)
    assert (event.action, event.sequence, event.subject_id) == (
        AuditAction.COVERAGE_OVERRIDDEN,
        1,
        decision.revised.id,
    )
    assert (event.actor_id, event.occurred_at) == (
        reviewer,
        decision.review.reviewed_at,
    )
    assert receipt.policy == comparison.policy
    assert receipt.searched_excerpts == comparison.searched_excerpts
    assert receipt.obligation == comparison.source.obligation
    assert receipt.obligation.source.matches(receipt.source_section)
    assert receipt.source_document == comparison.source.document
    assert receipt.source_version == comparison.source.version
    assert receipt.source_section.citation_url == comparison.source.citation_url


def test_checklist_assignment_requires_an_existing_draft(
    review_db: Database, reviewer_decision: ReviewRecord
) -> None:
    original = record_synthetic_override(
        review_db, reviewer_decision, CoverageLabel.NO_SUPPORT
    )
    review = read_synthetic_override(review_db, original)
    assert review is not None
    tenant = review.policy.tenant_id
    with pytest.raises(ValueError, match="no checklist draft"):
        assign_synthetic_checklist_item(
            review_db, tenant, original, owner_id=uuid4(), actor_id=uuid4()
        )
    assert read_synthetic_override(review_db, original) == review
    with review_db.session() as session:
        assert session.scalar(select(func.count()).select_from(checklist_items)) == 0
        assert WorkflowStore(session, tenant).list_events() == (review.audit_event,)


def test_repeated_checklist_assignment_preserves_the_first_owner_and_audit(
    review_db: Database,
    saved_checklist: tuple[SyntheticReviewReceipt, SyntheticChecklistReceipt],
) -> None:
    review, draft = saved_checklist
    tenant, original = draft.item.tenant_id, draft.original_assessment_id
    assigned = assign_synthetic_checklist_item(
        review_db, tenant, original, owner_id=uuid4(), actor_id=uuid4()
    )
    with pytest.raises(ValueError, match="only an unassigned needed checklist item"):
        assign_synthetic_checklist_item(
            review_db, tenant, original, owner_id=uuid4(), actor_id=uuid4()
        )
    assert read_synthetic_checklist_item(review_db, tenant, original) == assigned
    assert read_synthetic_override(review_db, original) == review
    with review_db.session() as session:
        assert WorkflowStore(session, tenant).list_events() == (
            review.audit_event,
            assigned.assignment_event,
        )


def test_concurrent_assignment_attempts_commit_one_owner_and_event(
    review_db: Database,
    saved_checklist: tuple[SyntheticReviewReceipt, SyntheticChecklistReceipt],
) -> None:
    review, draft = saved_checklist
    tenant, original = draft.item.tenant_id, draft.original_assessment_id
    before_update = Barrier(2, timeout=10)

    def synchronize_updates(
        _conn: object, _cursor: object, sql: str, *_args: object
    ) -> None:
        if sql.startswith("UPDATE checklist_items"):
            before_update.wait()

    def attempt(owner: UUID) -> SyntheticChecklistReceipt | None:
        try:
            return assign_synthetic_checklist_item(
                review_db, tenant, original, owner_id=owner, actor_id=uuid4()
            )
        except OperationalError as exc:
            assert "database is locked" in str(exc.orig)
        except ValueError as exc:
            assert str(exc) == "checklist item changed before assignment"
        return None

    event.listen(review_db.engine, "before_cursor_execute", synchronize_updates)
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            attempts = list(executor.map(attempt, (uuid4(), uuid4())))
    finally:
        event.remove(review_db.engine, "before_cursor_execute", synchronize_updates)
    assigned = [receipt for receipt in attempts if receipt is not None]
    assert len(assigned) == 1
    assert read_synthetic_checklist_item(review_db, tenant, original) == assigned[0]
    with review_db.session() as session:
        assert WorkflowStore(session, tenant).list_events() == (
            review.audit_event,
            assigned[0].assignment_event,
        )


def test_foreign_tenant_cannot_assign_or_read_the_checklist_event(
    review_db: Database,
    saved_checklist: tuple[SyntheticReviewReceipt, SyntheticChecklistReceipt],
) -> None:
    review, draft = saved_checklist
    tenant, original = draft.item.tenant_id, draft.original_assessment_id
    foreign, owner, actor = uuid4(), uuid4(), uuid4()
    with pytest.raises(ValueError, match="no saved July 1 surveillance override"):
        assign_synthetic_checklist_item(
            review_db, foreign, original, owner_id=owner, actor_id=actor
        )
    assert read_synthetic_checklist_item(review_db, tenant, original) == draft
    assert read_synthetic_override(review_db, original) == review
    with review_db.session() as session:
        assert WorkflowStore(session, tenant).list_events() == (review.audit_event,)

    assign_synthetic_checklist_item(
        review_db, tenant, original, owner_id=owner, actor_id=actor
    )
    with review_db.session() as session:
        store = WorkflowStore(session, foreign)
        assert store.get_checklist_assignment(draft.item.id) is None
        assert store.list_events() == ()


def test_failed_assignment_audit_rolls_back_the_owner_change_and_can_retry(
    review_db: Database,
    saved_checklist: tuple[SyntheticReviewReceipt, SyntheticChecklistReceipt],
) -> None:
    review, draft = saved_checklist
    tenant, original = draft.item.tenant_id, draft.original_assessment_id
    owner, actor = uuid4(), uuid4()
    with review_db.engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TRIGGER reject_test_assignment AFTER INSERT ON audit_events "
                "BEGIN SELECT RAISE(FAIL, 'test assignment audit failure'); END"
            )
        )
    with review_db.session() as session:
        store = WorkflowStore(session, tenant)
        with pytest.raises(IntegrityError, match="test assignment audit failure"):
            store.assign_checklist_item(
                draft.item.id, owner, actor, datetime.now(UTC), uuid4()
            )
        assert store.get_checklist_item(draft.item.id) == draft.item
        assert store.list_events() == (review.audit_event,)
    assert read_synthetic_checklist_item(review_db, tenant, original) == draft
    assert read_synthetic_override(review_db, original) == review
    with review_db.engine.begin() as connection:
        connection.execute(text("DROP TRIGGER reject_test_assignment"))
    assigned = assign_synthetic_checklist_item(
        review_db, tenant, original, owner_id=owner, actor_id=actor
    )
    event = assigned.assignment_event
    assert event is not None and event.sequence == review.audit_event.sequence + 1
    assert read_synthetic_checklist_item(review_db, tenant, original) == assigned


def test_assignment_rejects_an_item_reset_after_its_audit_event(
    review_db: Database,
    saved_checklist: tuple[SyntheticReviewReceipt, SyntheticChecklistReceipt],
) -> None:
    review, draft = saved_checklist
    tenant, original = draft.item.tenant_id, draft.original_assessment_id
    assigned = assign_synthetic_checklist_item(
        review_db, tenant, original, owner_id=uuid4(), actor_id=uuid4()
    )
    with review_db.engine.begin() as connection:
        connection.execute(
            update(checklist_items)
            .where(
                checklist_items.c.tenant_id == tenant,
                checklist_items.c.id == draft.item.id,
            )
            .values(payload=draft.item.model_dump(mode="json"))
        )
    with pytest.raises(ValueError, match="does not match its assignment history"):
        read_synthetic_checklist_item(review_db, tenant, original)
    with pytest.raises(ValueError, match="does not match its assignment history"):
        assign_synthetic_checklist_item(
            review_db, tenant, original, owner_id=uuid4(), actor_id=uuid4()
        )
    with review_db.session() as session:
        store = WorkflowStore(session, tenant)
        assert store.get_checklist_item(draft.item.id) == draft.item
        assert store.list_events() == (review.audit_event, assigned.assignment_event)


def test_checklist_cli_reopens_exact_draft_and_historical_provenance(
    review_db: Database, review_file: Path, reviewer_decision: ReviewRecord
) -> None:
    original_id = record_synthetic_override(
        review_db, reviewer_decision, CoverageLabel.NO_SUPPORT
    )
    review = read_synthetic_override(review_db, original_id)
    assert review is not None
    tenant_id = review.policy.tenant_id
    scope = ("--tenant-id", str(tenant_id), "--assessment-id", str(original_id))

    drafted = run_review(review_file, *scope, "draft", module="synthetic_checklist")
    assert drafted.returncode == 0, drafted.stderr
    receipt = SyntheticChecklistReceipt.model_validate_json(drafted.stdout)
    shown = run_review(review_file, *scope, "show", module="synthetic_checklist")
    assert shown.returncode == 0, shown.stderr
    assert SyntheticChecklistReceipt.model_validate_json(shown.stdout) == receipt

    item = receipt.item
    assert item.state is EvidenceState.NEEDED
    assert item.owner_id is None and item.review is None
    assert item.description == "Gather the home's documented surveillance protocol."
    assert str(review.decision.revised.label) in item.rationale
    assert item.reviewed_assessment_id == review.decision.revised.id
    assert receipt.original_assessment_id == original_id
    assert receipt.as_of == date(2025, 7, 1)
    assert item.source == review.obligation.source
    assert item.source.matches(receipt.source_section)
    assert receipt.source_section == review.source_section
    assert receipt.source_document == review.source_document
    assert receipt.source_version == review.source_version
    with review_db.session() as session:
        store = WorkflowStore(session, tenant_id)
        assert store.get_checklist_item(item.id) == item
        assert store.list_events() == (review.audit_event,)


def test_repeated_checklist_draft_preserves_the_item_and_review(
    review_db: Database, reviewer_decision: ReviewRecord
) -> None:
    original_id = record_synthetic_override(
        review_db, reviewer_decision, CoverageLabel.NO_SUPPORT
    )
    review = read_synthetic_override(review_db, original_id)
    assert review is not None
    tenant_id = review.policy.tenant_id
    draft = draft_synthetic_checklist_item(review_db, tenant_id, original_id)

    with pytest.raises(ValueError, match="checklist draft already exists"):
        draft_synthetic_checklist_item(review_db, tenant_id, original_id)

    assert read_synthetic_checklist_item(review_db, tenant_id, original_id) == draft
    assert read_synthetic_override(review_db, original_id) == review
    with review_db.session() as session:
        assert session.scalar(select(func.count()).select_from(checklist_items)) == 1
        assert WorkflowStore(session, tenant_id).list_events() == (review.audit_event,)


@pytest.mark.parametrize("foreign_tenant", [False, True], ids=["missing", "foreign"])
def test_unavailable_checklist_review_cannot_create_a_draft(
    review_db: Database, reviewer_decision: ReviewRecord, foreign_tenant: bool
) -> None:
    original_id = record_synthetic_override(
        review_db, reviewer_decision, CoverageLabel.NO_SUPPORT
    )
    review = read_synthetic_override(review_db, original_id)
    assert review is not None
    tenant_id = review.policy.tenant_id
    scope = (uuid4(), original_id) if foreign_tenant else (tenant_id, uuid4())

    with pytest.raises(ValueError, match="no saved July 1 surveillance override"):
        draft_synthetic_checklist_item(review_db, *scope)

    assert read_synthetic_override(review_db, original_id) == review
    with review_db.session() as session:
        assert session.scalar(select(func.count()).select_from(checklist_items)) == 0
        assert WorkflowStore(session, tenant_id).list_events() == (review.audit_event,)


def test_checklist_readback_is_scoped_to_the_stored_tenant(
    review_db: Database, reviewer_decision: ReviewRecord
) -> None:
    original_id = record_synthetic_override(
        review_db, reviewer_decision, CoverageLabel.NO_SUPPORT
    )
    review = read_synthetic_override(review_db, original_id)
    assert review is not None
    tenant_id, foreign_tenant = review.policy.tenant_id, uuid4()

    with pytest.raises(ValueError, match="no checklist draft"):
        read_synthetic_checklist_item(review_db, tenant_id, original_id)
    draft = draft_synthetic_checklist_item(review_db, tenant_id, original_id)

    with pytest.raises(ValueError, match="no saved July 1 surveillance override"):
        read_synthetic_checklist_item(review_db, foreign_tenant, original_id)
    with review_db.session() as session:
        assert (
            WorkflowStore(session, foreign_tenant).get_checklist_item(draft.item.id)
            is None
        )
    assert read_synthetic_checklist_item(review_db, tenant_id, original_id) == draft


def test_failed_checklist_write_can_be_retried_without_changing_review_history(
    review_db: Database, reviewer_decision: ReviewRecord
) -> None:
    original_id = record_synthetic_override(
        review_db, reviewer_decision, CoverageLabel.NO_SUPPORT
    )
    review = read_synthetic_override(review_db, original_id)
    assert review is not None
    tenant_id = review.policy.tenant_id
    with review_db.engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TRIGGER reject_test_checklist AFTER INSERT ON checklist_items "
                "BEGIN SELECT RAISE(FAIL, 'test checklist insert failure'); END"
            )
        )

    with pytest.raises(IntegrityError, match="test checklist insert failure"):
        draft_synthetic_checklist_item(review_db, tenant_id, original_id)

    with review_db.engine.begin() as connection:
        assert connection.scalar(select(func.count()).select_from(checklist_items)) == 0
        connection.execute(text("DROP TRIGGER reject_test_checklist"))
    draft = draft_synthetic_checklist_item(review_db, tenant_id, original_id)
    assert read_synthetic_checklist_item(review_db, tenant_id, original_id) == draft
    assert read_synthetic_override(review_db, original_id) == review
    with review_db.session() as session:
        assert WorkflowStore(session, tenant_id).list_events() == (review.audit_event,)


@pytest.mark.parametrize("altered_field", ["reviewed_assessment_id", "source"])
def test_checklist_readback_and_assignment_reject_altered_review_links_or_quotes(
    review_db: Database, reviewer_decision: ReviewRecord, altered_field: str
) -> None:
    original_id = record_synthetic_override(
        review_db, reviewer_decision, CoverageLabel.NO_SUPPORT
    )
    review = read_synthetic_override(review_db, original_id)
    assert review is not None
    tenant_id = review.policy.tenant_id
    draft = draft_synthetic_checklist_item(review_db, tenant_id, original_id)
    payload = draft.item.model_dump(mode="json")
    if altered_field == "source":
        payload["source"]["quote"] = "X" + draft.item.source.quote[1:]
    else:
        payload[altered_field] = str(uuid4())
    with review_db.engine.begin() as connection:
        connection.execute(
            update(checklist_items)
            .where(
                checklist_items.c.id == draft.item.id,
                checklist_items.c.tenant_id == tenant_id,
            )
            .values(payload=payload)
        )

    with pytest.raises(ValueError, match="does not match the reviewed evidence"):
        read_synthetic_checklist_item(review_db, tenant_id, original_id)
    with pytest.raises(ValueError, match="does not match the reviewed evidence"):
        assign_synthetic_checklist_item(
            review_db, tenant_id, original_id, owner_id=uuid4(), actor_id=uuid4()
        )
    assert read_synthetic_override(review_db, original_id) == review
    with review_db.session() as session:
        store = WorkflowStore(session, tenant_id)
        assert store.list_events() == (review.audit_event,)
        rejected = store.get_checklist_item(draft.item.id)
        assert rejected is not None
        assert rejected.state is EvidenceState.NEEDED and rejected.owner_id is None


def test_duplicate_override_keeps_the_original_revision_and_audit_stream(
    review_db: Database, reviewer_decision: ReviewRecord
) -> None:
    original_id = record_synthetic_override(
        review_db, reviewer_decision, CoverageLabel.NO_SUPPORT
    )
    saved = read_synthetic_override(review_db, original_id)
    assert saved is not None
    other_review = reviewer_decision.model_copy(update={"reviewer_id": uuid4()})

    with pytest.raises(ValueError, match="override already exists"):
        record_synthetic_override(
            review_db,
            other_review,
            CoverageLabel.PARTIAL,
            (saved.searched_excerpts[1].id,),
        )

    assert read_synthetic_override(review_db, original_id) == saved
    with review_db.session() as session:
        store = WorkflowStore(session, saved.policy.tenant_id)
        assert store.list_events() == (saved.audit_event,)
        assert (
            session.scalar(select(func.count()).select_from(coverage_assessments)) == 2
        )


@pytest.mark.parametrize(
    ("supporting_ids", "message"),
    [
        ((), "positive coverage requires a supporting passage"),
        ((UUID(int=1),), "choose supporting passages from the searched excerpts"),
    ],
)
def test_invalid_evidence_does_not_change_the_saved_review(
    review_db: Database,
    reviewer_decision: ReviewRecord,
    supporting_ids: tuple[UUID, ...],
    message: str,
) -> None:
    original_id = record_synthetic_override(
        review_db, reviewer_decision, CoverageLabel.NO_SUPPORT
    )
    saved = read_synthetic_override(review_db, original_id)
    assert saved is not None

    with pytest.raises(ValueError, match=message):
        record_synthetic_override(
            review_db, reviewer_decision, CoverageLabel.PARTIAL, supporting_ids
        )

    assert read_synthetic_override(review_db, original_id) == saved
    with review_db.session() as session:
        assert WorkflowStore(session, saved.policy.tenant_id).list_events() == (
            saved.audit_event,
        )
        assert (
            session.scalar(select(func.count()).select_from(coverage_assessments)) == 2
        )


def test_other_tenant_cannot_read_the_saved_review_or_policy_evidence(
    review_db: Database, reviewer_decision: ReviewRecord
) -> None:
    original_id = record_synthetic_override(
        review_db, reviewer_decision, CoverageLabel.NO_SUPPORT
    )
    saved = read_synthetic_override(review_db, original_id)
    assert saved is not None
    with review_db.session() as session:
        foreign_store = WorkflowStore(session, uuid4())
        assert foreign_store.get_override(original_id) is None
        assert foreign_store.get_assessment(original_id) is None
        assert foreign_store.get_assessment(saved.decision.revised.id) is None
        assert foreign_store.get_policy(saved.policy.version_id) is None
        assert all(
            foreign_store.get_excerpt(excerpt.id) is None
            for excerpt in saved.searched_excerpts
        )
        assert foreign_store.list_events() == ()


def test_failed_audit_insert_rolls_back_the_entire_override(
    review_db: Database, reviewer_decision: ReviewRecord
) -> None:
    with review_db.engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TRIGGER reject_test_audit BEFORE INSERT ON audit_events "
                "BEGIN SELECT RAISE(ABORT, 'test audit insert failure'); END"
            )
        )

    with pytest.raises(IntegrityError, match="test audit insert failure"):
        record_synthetic_override(
            review_db, reviewer_decision, CoverageLabel.NO_SUPPORT
        )

    with review_db.engine.begin() as connection:
        for table in (
            source_documents,
            policy_versions,
            coverage_assessments,
            reviewer_overrides,
            audit_heads,
            audit_events,
        ):
            assert connection.scalar(select(func.count()).select_from(table)) == 0
        connection.execute(text("DROP TRIGGER reject_test_audit"))

    original_id = record_synthetic_override(
        review_db, reviewer_decision, CoverageLabel.NO_SUPPORT
    )
    saved = read_synthetic_override(review_db, original_id)
    assert saved is not None
    assert saved.audit_event.sequence == 1


def test_changed_snapshot_blocks_new_reviews_but_saved_readback_is_durable(
    review_db: Database,
    reviewer_decision: ReviewRecord,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_id = record_synthetic_override(
        review_db, reviewer_decision, CoverageLabel.NO_SUPPORT
    )
    saved = read_synthetic_override(review_db, original_id)
    assert saved is not None

    v28, v29 = public_ipac._SNAPSHOTS
    changed = copytree(v29, tmp_path / "modified-v29")
    with (changed / "source.txt").open("ab") as source:
        source.write(b"\nchanged retained text\n")
    monkeypatch.setattr(public_ipac, "_SNAPSHOTS", (v28, changed))

    with pytest.raises(ValueError, match="verified evidence is unavailable"):
        record_synthetic_override(
            review_db, reviewer_decision, CoverageLabel.NO_SUPPORT
        )
    assert read_synthetic_override(review_db, original_id) == saved
