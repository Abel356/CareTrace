import argparse
import re
import sys
from datetime import UTC, date, datetime
from html import escape
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4, uuid5

from caretrace_contracts.assessment import ReviewRecord
from caretrace_contracts.common import Contract, Sha256
from caretrace_contracts.packets import (
    ApprovedPacket,
    ExportApproval,
    PacketContent,
    PacketSource,
)
from caretrace_contracts.review import AuditEvent, EvidenceChecklistItem, EvidenceState
from caretrace_contracts.sources import SourceDocument, SourceSection, SourceVersion
from pydantic import Field, ValidationError
from sqlalchemy.exc import SQLAlchemyError

from caretrace_api.database import Database
from caretrace_api.synthetic_coverage import PolicyExample, load_policy_example
from caretrace_api.synthetic_review import (
    SYNTHETIC_REVIEW_DATE,
    SyntheticReviewReceipt,
    load_synthetic_override,
    open_review_database,
    review_citation_id,
)
from caretrace_api.workflow_store import WorkflowStore

SYNTHETIC_EVIDENCE_REFERENCE = "synthetic-surveillance-protocol-v1"


class SyntheticChecklistReceipt(Contract):
    item: EvidenceChecklistItem
    original_assessment_id: UUID
    as_of: date
    source_document: SourceDocument
    source_version: SourceVersion
    source_section: SourceSection
    assignment_event: AuditEvent | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    submission_event: AuditEvent | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    review_event: AuditEvent | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


class SyntheticPacketDraft(Contract):
    status: Literal["provisional"] = "provisional"
    content: PacketContent
    content_sha256: Sha256


class SyntheticPacketApprovalReceipt(Contract):
    packet: ApprovedPacket
    audit_event: AuditEvent


def _load_checklist_review(
    store: WorkflowStore, original_id: UUID
) -> SyntheticReviewReceipt:
    policy = load_policy_example(PolicyExample.AMBIGUOUS).document
    saved = (
        load_synthetic_override(store, original_id)
        if store.tenant_id == policy.tenant_id
        else None
    )
    if (
        saved is None
        or saved.policy != policy
        or saved.decision.original.as_of != SYNTHETIC_REVIEW_DATE
    ):
        raise ValueError(
            "no saved July 1 surveillance override for this tenant and assessment"
        )
    return saved


def _checklist_item_id(reviewed_assessment_id: UUID) -> UUID:
    return uuid5(reviewed_assessment_id, "surveillance-protocol-checklist-item")


def _checklist_receipt(
    item: EvidenceChecklistItem,
    saved: SyntheticReviewReceipt,
    assignment_event: AuditEvent | None = None,
    submission_event: AuditEvent | None = None,
    review_event: AuditEvent | None = None,
) -> SyntheticChecklistReceipt:
    return SyntheticChecklistReceipt(
        item=item,
        original_assessment_id=saved.decision.original.id,
        as_of=saved.decision.original.as_of,
        source_document=saved.source_document,
        source_version=saved.source_version,
        source_section=saved.source_section,
        assignment_event=assignment_event,
        submission_event=submission_event,
        review_event=review_event,
    )


def draft_synthetic_checklist_item(
    database: Database, tenant_id: UUID, original_id: UUID
) -> SyntheticChecklistReceipt:
    with database.session() as session:
        store = WorkflowStore(session, tenant_id)
        saved = _load_checklist_review(store, original_id)
        revised = saved.decision.revised
        item_id = _checklist_item_id(revised.id)
        if store.get_checklist_item(item_id) is not None:
            raise ValueError(
                "a checklist draft already exists for this reviewed assessment"
            )
        item = EvidenceChecklistItem(
            id=item_id,
            tenant_id=tenant_id,
            reviewed_assessment_id=revised.id,
            description="Gather the home's documented surveillance protocol.",
            rationale=(
                f"The saved policy review recorded '{revised.label}'. Gather the protocol "
                "for a reviewer to compare with the cited surveillance provision."
            ),
            source=saved.obligation.source,
        )
        store.add_checklist_item(item, review_citation_id(saved.obligation))
    return _checklist_receipt(item, saved)


def _load_checklist_item(
    store: WorkflowStore, saved: SyntheticReviewReceipt
) -> EvidenceChecklistItem:
    reviewed_id = saved.decision.revised.id
    item_id = _checklist_item_id(reviewed_id)
    item = store.get_checklist_item(
        item_id, expected_citation_id=review_citation_id(saved.obligation)
    )
    if item is None:
        raise ValueError("no checklist draft for this reviewed assessment")
    if (
        item.id != item_id
        or item.tenant_id != store.tenant_id
        or item.reviewed_assessment_id != reviewed_id
        or item.source != saved.obligation.source
    ):
        raise ValueError("saved checklist draft does not match the reviewed evidence")
    return item


def _read_checklist_receipt(
    store: WorkflowStore, saved: SyntheticReviewReceipt, item: EvidenceChecklistItem
) -> SyntheticChecklistReceipt:
    assignment, submission = store.get_checklist_submission_history(item)
    if (
        submission is not None
        and item.evidence_reference != SYNTHETIC_EVIDENCE_REFERENCE
    ):
        raise ValueError("saved checklist state does not match its submission history")
    review = item.review
    review_event = store.get_checklist_review(item.id)
    if (review is None) != (review_event is None) or (
        review is not None
        and review_event is not None
        and (
            review.reviewer_id == item.owner_id
            or review.reviewer_id != review_event.actor_id
            or review.reviewed_at != review_event.occurred_at
            or submission is None
            or review_event.sequence <= submission.sequence
            or review_event.occurred_at < submission.occurred_at
        )
    ):
        raise ValueError("saved checklist state does not match its review history")
    return _checklist_receipt(item, saved, assignment, submission, review_event)


def read_synthetic_checklist_item(
    database: Database, tenant_id: UUID, original_id: UUID
) -> SyntheticChecklistReceipt:
    with database.session() as session:
        return _load_checklist_receipt(WorkflowStore(session, tenant_id), original_id)


def _load_checklist_receipt(
    store: WorkflowStore, original_id: UUID
) -> SyntheticChecklistReceipt:
    saved = _load_checklist_review(store, original_id)
    return _read_checklist_receipt(store, saved, _load_checklist_item(store, saved))


def draft_synthetic_packet(
    database: Database, tenant_id: UUID, original_id: UUID
) -> PacketContent:
    with database.session() as session:
        return _build_packet_content(WorkflowStore(session, tenant_id), original_id)


def read_synthetic_packet_draft(
    database: Database, tenant_id: UUID, original_id: UUID
) -> SyntheticPacketDraft:
    content = draft_synthetic_packet(database, tenant_id, original_id)
    return SyntheticPacketDraft(
        content=content, content_sha256=content.content_sha256()
    )


def _build_packet_content(store: WorkflowStore, original_id: UUID) -> PacketContent:
    saved = _load_checklist_receipt(store, original_id)
    review_event = saved.review_event
    if saved.item.state is not EvidenceState.REVIEWED or review_event is None:
        raise ValueError("a packet draft requires a reviewed checklist item")
    source = PacketSource(
        document=saved.source_document,
        version=saved.source_version,
        sections=(saved.source_section,),
    )
    return PacketContent(
        id=uuid5(review_event.id, "synthetic-inspection-packet-v1"),
        tenant_id=store.tenant_id,
        as_of=saved.as_of,
        created_at=review_event.occurred_at,
        corpus_version=f"ontario-ipac-{source.version.version}",
        sources=(source,),
        checklist=(saved.item,),
    )


def approve_synthetic_packet(
    database: Database,
    tenant_id: UUID,
    original_id: UUID,
    *,
    expected_sha256: str,
    review: ReviewRecord,
) -> SyntheticPacketApprovalReceipt:
    with database.session() as session:
        store = WorkflowStore(session, tenant_id)
        content = _build_packet_content(store, original_id)
        if expected_sha256 != content.content_sha256():
            raise ValueError("expected content SHA-256 does not match the packet draft")
        if store.get_approval(content.id) is not None:
            raise ValueError("an approval already exists for this packet")
        if store.get_packet_approval_event(content.id) is not None:
            raise ValueError("saved packet approval does not match its audit history")
        packet = ApprovedPacket(
            content=content,
            approval=ExportApproval(
                id=uuid4(),
                packet_sha256=expected_sha256,
                review_protocol_version="synthetic-packet-v1",
                review=review,
            ),
        )
        event = store.record_approval(packet, uuid4())
        return SyntheticPacketApprovalReceipt(packet=packet, audit_event=event)


def read_synthetic_packet_approval(
    database: Database, tenant_id: UUID, original_id: UUID
) -> SyntheticPacketApprovalReceipt:
    with database.session() as session:
        store = WorkflowStore(session, tenant_id)
        content = _build_packet_content(store, original_id)
        packet = store.get_approval(content.id)
        if packet is None:
            raise ValueError("no saved approval for this packet")
        if packet.content != content:
            raise ValueError("saved approval does not match the current packet draft")
        event = store.get_packet_approval_event(content.id)
        review = packet.approval.review
        if (
            event is None
            or event.actor_id != review.reviewer_id
            or event.occurred_at != review.reviewed_at
        ):
            raise ValueError("saved packet approval does not match its audit history")
        return SyntheticPacketApprovalReceipt(packet=packet, audit_event=event)


def _markdown_text(value: str) -> str:
    line = escape(" ".join(value.splitlines()), quote=False)
    return re.sub(r"([\\`*_\[\]!~])", r"\\\1", line)


def _render_packet_markdown(receipt: SyntheticPacketApprovalReceipt) -> bytes:
    content, approval = receipt.packet.content, receipt.packet.approval
    (item,) = content.checklist
    (source,) = content.sources
    (section,) = source.sections
    version = source.version
    citation = item.source
    review = item.review
    if review is None or item.evidence_reference is None:
        raise ValueError("packet export requires reviewed checklist evidence")
    fence = "~" * max(
        3, 1 + max(map(len, re.findall(r"~+", citation.quote)), default=0)
    )
    return (
        "# Provisional inspection-preparation packet\n\n"
        "Synthetic example for inspection preparation. Human approval covers this export.\n\n"
        f"- Packet ID: {content.id}\n"
        f"- Packet content SHA-256: `{approval.packet_sha256}`\n"
        f"- As-of date: {content.as_of}\n"
        f"- Corpus version: {_markdown_text(content.corpus_version)}\n\n"
        "## Export approval\n\n"
        f"- Approved by: {approval.review.reviewer_id}\n"
        f"- Approved at (UTC): {approval.review.reviewed_at.astimezone(UTC).isoformat()}\n"
        f"- Approval reason: {_markdown_text(approval.review.reason)}\n"
        f"- Approval audit event: {receipt.audit_event.id} (sequence {receipt.audit_event.sequence})\n\n"
        "## Reviewed checklist\n\n"
        f"- Item: {_markdown_text(item.description)}\n"
        f"- Rationale: {_markdown_text(item.rationale)}\n"
        f"- State: {item.state}\n"
        f"- Evidence reference: {_markdown_text(item.evidence_reference)}\n"
        f"- Evidence reviewer: {review.reviewer_id}\n"
        f"- Evidence reviewed at (UTC): {review.reviewed_at.astimezone(UTC).isoformat()}\n"
        f"- Evidence review reason: {_markdown_text(review.reason)}\n\n"
        "## Verified historical citation\n\n"
        f"- Source: [{_markdown_text(source.document.title)}](<{source.document.source_url}>)\n"
        f"- Section: [{_markdown_text(section.locator)}](<{section.citation_url}>)\n"
        f"- Jurisdiction: {source.document.jurisdiction}\n"
        f"- Version: [{_markdown_text(version.version)}](<{version.version_url}>)\n"
        f"- Effective from: {version.effective_from}\n"
        f"- Effective until (exclusive): {version.effective_until}\n"
        f"- Retrieved at (UTC): {version.retrieved_at.astimezone(UTC).isoformat()}\n"
        f"- Original source SHA-256: `{version.original_sha256}`\n"
        f"- Citation offsets (Unicode code points): `[{citation.start}, {citation.end})`\n\n"
        f"{fence}text\n{citation.quote}\n{fence}\n"
    ).encode()


def export_synthetic_packet_markdown(
    database: Database, tenant_id: UUID, original_id: UUID
) -> bytes:
    receipt = read_synthetic_packet_approval(database, tenant_id, original_id)
    return _render_packet_markdown(receipt)


def assign_synthetic_checklist_item(
    database: Database,
    tenant_id: UUID,
    original_id: UUID,
    *,
    owner_id: UUID,
    actor_id: UUID,
) -> SyntheticChecklistReceipt:
    with database.session() as session:
        store = WorkflowStore(session, tenant_id)
        saved = _load_checklist_review(store, original_id)
        draft = _load_checklist_item(store, saved)
        item, event = store.assign_checklist_item(
            draft.id, owner_id, actor_id, datetime.now(UTC), uuid4()
        )
    return _checklist_receipt(item, saved, event)


def submit_synthetic_checklist_item(
    database: Database,
    tenant_id: UUID,
    original_id: UUID,
    *,
    actor_id: UUID,
    evidence_reference: str,
) -> SyntheticChecklistReceipt:
    if evidence_reference != SYNTHETIC_EVIDENCE_REFERENCE:
        raise ValueError("submission requires the bundled synthetic evidence reference")
    with database.session() as session:
        store = WorkflowStore(session, tenant_id)
        saved = _load_checklist_review(store, original_id)
        assigned = _load_checklist_item(store, saved)
        item, event = store.submit_checklist_item(
            assigned.id, evidence_reference, actor_id, datetime.now(UTC), uuid4()
        )
        assignment = store.get_checklist_assignment(item.id)
    return _checklist_receipt(item, saved, assignment, event)


def review_synthetic_checklist_item(
    database: Database, tenant_id: UUID, original_id: UUID, review: ReviewRecord
) -> SyntheticChecklistReceipt:
    with database.session() as session:
        store = WorkflowStore(session, tenant_id)
        saved = _load_checklist_review(store, original_id)
        submitted = _load_checklist_item(store, saved)
        reviewed, _ = store.review_checklist_item(submitted.id, review, uuid4())
        return _read_checklist_receipt(store, saved, reviewed)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Manage the cited checklist item for the saved synthetic surveillance review"
    )
    parser.add_argument(
        "--database", required=True, type=Path, help="migrated local SQLite file"
    )
    parser.add_argument(
        "--tenant-id", required=True, type=UUID, help="synthetic tenant UUID"
    )
    parser.add_argument(
        "--assessment-id",
        required=True,
        type=UUID,
        help="original assessment UUID from the review receipt",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("draft", help="save one evidence checklist item")
    commands.add_parser("show", help="read the saved item and citation")
    commands.add_parser("draft-packet", help="read a provisional packet and its digest")
    approve = commands.add_parser(
        "approve-packet", help="approve an exact packet draft"
    )
    approve.add_argument(
        "--content-sha256", required=True, help="digest from draft-packet"
    )
    approve.add_argument(
        "--reviewer-id", type=UUID, required=True, help="synthetic reviewer UUID"
    )
    approve.add_argument("--reason", required=True, help="synthetic approval reason")
    commands.add_parser(
        "show-packet-approval", help="read the saved packet approval and audit event"
    )
    commands.add_parser("export-packet", help="render the approved packet as Markdown")
    verify = commands.add_parser(
        "verify-packet", help="compare saved Markdown with the approved packet"
    )
    verify.add_argument("markdown_file", type=Path, help="saved packet Markdown file")
    assign = commands.add_parser("assign", help="assign the saved checklist item")
    assign.add_argument(
        "--owner-id", type=UUID, required=True, help="synthetic owner UUID"
    )
    assign.add_argument(
        "--actor-id", type=UUID, required=True, help="synthetic actor UUID"
    )
    submit = commands.add_parser("submit", help="submit synthetic evidence for review")
    submit.add_argument(
        "--actor-id", type=UUID, required=True, help="assigned synthetic owner UUID"
    )
    submit.add_argument(
        "--evidence-reference", required=True, choices=(SYNTHETIC_EVIDENCE_REFERENCE,)
    )
    review = commands.add_parser("review", help="record a review of submitted evidence")
    review.add_argument(
        "--reviewer-id", type=UUID, required=True, help="synthetic reviewer UUID"
    )
    review.add_argument("--reason", required=True, help="synthetic review reason")
    args = parser.parse_args()

    try:
        read_only = args.command in (
            "show",
            "draft-packet",
            "show-packet-approval",
            "export-packet",
            "verify-packet",
        )
        database = open_review_database(args.database, read_only=read_only)
        try:
            scope = (database, args.tenant_id, args.assessment_id)
            receipt: (
                SyntheticChecklistReceipt
                | SyntheticPacketDraft
                | SyntheticPacketApprovalReceipt
            )
            if args.command == "draft-packet":
                receipt = read_synthetic_packet_draft(*scope)
            elif args.command == "approve-packet":
                receipt = approve_synthetic_packet(
                    *scope,
                    expected_sha256=args.content_sha256,
                    review=ReviewRecord(
                        reviewer_id=args.reviewer_id,
                        reviewed_at=datetime.now(UTC),
                        reason=args.reason,
                    ),
                )
            elif args.command == "show-packet-approval":
                receipt = read_synthetic_packet_approval(*scope)
            elif args.command in ("export-packet", "verify-packet"):
                markdown = export_synthetic_packet_markdown(*scope)
                if args.command == "export-packet":
                    sys.stdout.buffer.write(markdown)
                    return
                markdown_file: Path = args.markdown_file
                try:
                    if not markdown_file.is_file():
                        parser.error("could not read the selected Markdown file")
                    with markdown_file.open("rb") as saved:
                        matches = saved.read(len(markdown) + 1) == markdown
                except OSError:
                    parser.error("could not read the selected Markdown file")
                if not matches:
                    parser.error("saved Markdown does not match the approved packet")
                print("Saved Markdown matches the approved packet byte for byte.")
                return
            elif args.command == "assign":
                receipt = assign_synthetic_checklist_item(
                    *scope, owner_id=args.owner_id, actor_id=args.actor_id
                )
            elif args.command == "submit":
                receipt = submit_synthetic_checklist_item(
                    *scope,
                    actor_id=args.actor_id,
                    evidence_reference=args.evidence_reference,
                )
            elif args.command == "review":
                receipt = review_synthetic_checklist_item(
                    *scope,
                    ReviewRecord(
                        reviewer_id=args.reviewer_id,
                        reviewed_at=datetime.now(UTC),
                        reason=args.reason,
                    ),
                )
            elif read_only:
                receipt = read_synthetic_checklist_item(*scope)
            else:
                receipt = draft_synthetic_checklist_item(*scope)
        finally:
            database.dispose()
    except (OSError, SQLAlchemyError):
        parser.error(
            "could not access the selected SQLite file; check its path and migrations"
        )
    except ValidationError as error:
        parser.error(error.errors(include_input=False)[0]["msg"])
    except ValueError as error:
        parser.error(str(error))

    print(
        receipt.model_dump_json(
            indent=2, ensure_ascii=not isinstance(receipt, SyntheticChecklistReceipt)
        )
    )


if __name__ == "__main__":
    main()
