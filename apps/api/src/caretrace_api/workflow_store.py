from datetime import datetime
from uuid import UUID

from caretrace_contracts.assessment import ReviewRecord
from caretrace_contracts.packets import ApprovedPacket
from caretrace_contracts.review import (
    AuditAction,
    AuditEvent,
    EvidenceChecklistItem,
    EvidenceState,
    ReviewerOverride,
)
from sqlalchemy import (
    JSON,
    CheckConstraint,
    Column,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    Table,
    UniqueConstraint,
    Uuid,
    insert,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from caretrace_api.review_store import ReviewStore
from caretrace_api.review_store import metadata as metadata
from caretrace_api.source_store import SourceStore, UtcTimestamp

checklist_items = Table(
    "checklist_items",
    metadata,
    Column("tenant_id", Uuid(), primary_key=True),
    Column("id", Uuid(), primary_key=True),
    Column("citation_id", Uuid(), ForeignKey("citation_spans.id"), nullable=False),
    Column("payload", JSON(), nullable=False),
)
reviewer_overrides = Table(
    "reviewer_overrides",
    metadata,
    Column("tenant_id", Uuid(), primary_key=True),
    Column("original_id", Uuid(), primary_key=True),
    Column("revised_id", Uuid(), nullable=False),
    Column("payload", JSON(), nullable=False),
    ForeignKeyConstraint(
        ["tenant_id", "original_id"],
        ["coverage_assessments.tenant_id", "coverage_assessments.id"],
        name="fk_reviewer_overrides_original",
    ),
    ForeignKeyConstraint(
        ["tenant_id", "revised_id"],
        ["coverage_assessments.tenant_id", "coverage_assessments.id"],
        name="fk_reviewer_overrides_revised",
    ),
    UniqueConstraint("tenant_id", "revised_id", name="uq_reviewer_overrides_revision"),
)
export_approvals = Table(
    "export_approvals",
    metadata,
    Column("tenant_id", Uuid(), primary_key=True),
    Column("packet_id", Uuid(), primary_key=True),
    Column("approval_id", Uuid(), nullable=False),
    Column("packet_sha256", String(64), nullable=False),
    Column("payload", JSON(), nullable=False),
    UniqueConstraint(
        "tenant_id", "approval_id", name="uq_export_approvals_approval_id"
    ),
    CheckConstraint("length(packet_sha256) = 64", name="checksum_length"),
)
audit_heads = Table(
    "audit_heads",
    metadata,
    Column("tenant_id", Uuid(), primary_key=True),
    Column("sequence", Integer(), nullable=False),
    CheckConstraint("sequence > 0", name="positive_sequence"),
)
audit_events = Table(
    "audit_events",
    metadata,
    Column("tenant_id", Uuid(), ForeignKey("audit_heads.tenant_id"), primary_key=True),
    Column("sequence", Integer(), primary_key=True),
    Column("id", Uuid(), nullable=False),
    Column("action", String(30), nullable=False),
    Column("subject_id", Uuid(), nullable=False),
    Column("occurred_at", UtcTimestamp(), nullable=False),
    Column("actor_id", Uuid()),
    UniqueConstraint("tenant_id", "id", name="uq_audit_events_tenant_event"),
    CheckConstraint("sequence > 0", name="positive_sequence"),
)


class WorkflowStore(ReviewStore):
    def add_checklist_item(
        self, item: EvidenceChecklistItem, citation_id: UUID
    ) -> None:
        item = EvidenceChecklistItem.model_validate(item)
        self._check_tenant(item.tenant_id)
        if SourceStore(self.session).get_citation(citation_id) != item.source:
            raise ValueError("checklist item must refer to the exact stored citation")
        if item.reviewed_assessment_id is not None:
            assessment = self.get_assessment(item.reviewed_assessment_id)
            if assessment is None:
                raise ValueError("checklist item requires a stored tenant assessment")
            obligation = self.get_obligation(assessment.obligation_id)
            if obligation is None or obligation.source != item.source:
                raise ValueError(
                    "checklist citation must match the assessment obligation"
                )
        self.session.execute(
            insert(checklist_items).values(
                tenant_id=self.tenant_id,
                id=item.id,
                citation_id=citation_id,
                payload=item.model_dump(mode="json"),
            )
        )

    def get_checklist_item(
        self, item_id: UUID, *, expected_citation_id: UUID | None = None
    ) -> EvidenceChecklistItem | None:
        row = self.session.execute(
            select(checklist_items.c.payload, checklist_items.c.citation_id).where(
                checklist_items.c.tenant_id == self.tenant_id,
                checklist_items.c.id == item_id,
            )
        ).one_or_none()
        if row is None:
            return None
        payload, citation_id = row
        if expected_citation_id is not None and citation_id != expected_citation_id:
            raise ValueError(
                "saved checklist citation link does not match the reviewed evidence"
            )
        return EvidenceChecklistItem.model_validate(payload)

    def assign_checklist_item(
        self,
        item_id: UUID,
        owner_id: UUID,
        actor_id: UUID,
        occurred_at: datetime,
        event_id: UUID,
    ) -> tuple[EvidenceChecklistItem, AuditEvent]:
        draft = self.get_checklist_item(item_id)
        if draft is None:
            raise ValueError("no checklist draft for this tenant and item")
        self._check_tenant(draft.tenant_id)
        if draft.state is not EvidenceState.NEEDED or draft.owner_id is not None:
            raise ValueError("only an unassigned needed checklist item can be assigned")
        if self.get_checklist_assignment(item_id) is not None:
            raise ValueError(
                "saved checklist state does not match its assignment history"
            )
        assigned = EvidenceChecklistItem.model_validate(
            draft.model_copy(
                update={"owner_id": owner_id, "state": EvidenceState.IN_PROGRESS}
            )
        )
        with self.session.begin_nested():
            updated_id = self.session.scalar(
                update(checklist_items)
                .where(
                    checklist_items.c.tenant_id == self.tenant_id,
                    checklist_items.c.id == item_id,
                    checklist_items.c.payload["state"].as_string()
                    == EvidenceState.NEEDED,
                    checklist_items.c.payload["owner_id"].as_string().is_(None),
                )
                .values(payload=assigned.model_dump(mode="json"))
                .returning(checklist_items.c.id)
            )
            if updated_id is None:
                raise ValueError("checklist item changed before assignment")
            event = self._append_event(
                event_id, AuditAction.EVIDENCE_ASSIGNED, item_id, occurred_at, actor_id
            )
        return assigned, event

    def submit_checklist_item(
        self,
        item_id: UUID,
        evidence_reference: str,
        actor_id: UUID,
        occurred_at: datetime,
        event_id: UUID,
    ) -> tuple[EvidenceChecklistItem, AuditEvent]:
        item = self.get_checklist_item(item_id)
        if item is None or item.state is not EvidenceState.IN_PROGRESS:
            raise ValueError("only an in-progress checklist item can be submitted")
        self._check_tenant(item.tenant_id)
        if item.owner_id != actor_id:
            raise ValueError("only the assigned owner can submit checklist evidence")
        if not evidence_reference:
            raise ValueError("checklist evidence reference is required")
        assignment = self.get_checklist_assignment(item_id)
        if assignment is None or self.get_checklist_submission(item_id) is not None:
            raise ValueError("saved checklist state does not match its audit history")
        if occurred_at < assignment.occurred_at:
            raise ValueError("evidence submission cannot precede assignment")
        submitted = EvidenceChecklistItem.model_validate(
            item.model_copy(
                update={
                    "state": EvidenceState.READY_FOR_REVIEW,
                    "evidence_reference": evidence_reference,
                }
            )
        )
        with self.session.begin_nested():
            updated_id = self.session.scalar(
                update(checklist_items)
                .where(
                    checklist_items.c.tenant_id == self.tenant_id,
                    checklist_items.c.id == item_id,
                    checklist_items.c.payload["state"].as_string()
                    == EvidenceState.IN_PROGRESS,
                    checklist_items.c.payload["owner_id"].as_string() == str(actor_id),
                    checklist_items.c.payload["evidence_reference"]
                    .as_string()
                    .is_(None),
                )
                .values(payload=submitted.model_dump(mode="json"))
                .returning(checklist_items.c.id)
            )
            if updated_id is None:
                raise ValueError("checklist item changed before evidence submission")
            event = self._append_event(
                event_id, AuditAction.EVIDENCE_SUBMITTED, item_id, occurred_at, actor_id
            )
        return submitted, event

    def review_checklist_item(
        self, item_id: UUID, review: ReviewRecord, event_id: UUID
    ) -> tuple[EvidenceChecklistItem, AuditEvent]:
        item = self.get_checklist_item(item_id)
        if item is None or item.state is not EvidenceState.READY_FOR_REVIEW:
            raise ValueError("only submitted checklist evidence can be reviewed")
        self._check_tenant(item.tenant_id)
        review = ReviewRecord.model_validate(review)
        if review.reviewer_id == item.owner_id:
            raise ValueError("the evidence reviewer must differ from the owner")
        _, submission = self.get_checklist_submission_history(item)
        if submission is None or self.get_checklist_review(item_id) is not None:
            raise ValueError("saved checklist state does not match its review history")
        if review.reviewed_at < submission.occurred_at:
            raise ValueError("evidence review cannot precede submission")
        reviewed = EvidenceChecklistItem.model_validate(
            item.model_copy(update={"state": EvidenceState.REVIEWED, "review": review})
        )
        with self.session.begin_nested():
            updated_id = self.session.scalar(
                update(checklist_items)
                .where(
                    checklist_items.c.tenant_id == self.tenant_id,
                    checklist_items.c.id == item_id,
                    checklist_items.c.payload["state"].as_string()
                    == EvidenceState.READY_FOR_REVIEW,
                    checklist_items.c.payload["owner_id"].as_string()
                    == str(item.owner_id),
                    checklist_items.c.payload["evidence_reference"].as_string()
                    == item.evidence_reference,
                )
                .values(payload=reviewed.model_dump(mode="json"))
                .returning(checklist_items.c.id)
            )
            if updated_id is None:
                raise ValueError("checklist item changed before evidence review")
            event = self._append_event(
                event_id,
                AuditAction.EVIDENCE_REVIEWED,
                item_id,
                review.reviewed_at,
                review.reviewer_id,
            )
        return reviewed, event

    def get_checklist_assignment(self, item_id: UUID) -> AuditEvent | None:
        return self._get_subject_event(item_id, AuditAction.EVIDENCE_ASSIGNED)

    def get_checklist_submission(self, item_id: UUID) -> AuditEvent | None:
        return self._get_subject_event(item_id, AuditAction.EVIDENCE_SUBMITTED)

    def get_checklist_review(self, item_id: UUID) -> AuditEvent | None:
        return self._get_subject_event(item_id, AuditAction.EVIDENCE_REVIEWED)

    def get_packet_approval_event(self, packet_id: UUID) -> AuditEvent | None:
        return self._get_subject_event(packet_id, AuditAction.EXPORT_APPROVED)

    def get_checklist_submission_history(
        self, item: EvidenceChecklistItem
    ) -> tuple[AuditEvent | None, AuditEvent | None]:
        self._check_tenant(item.tenant_id)
        assignment = self.get_checklist_assignment(item.id)
        if (item.state is not EvidenceState.NEEDED) != (assignment is not None):
            raise ValueError(
                "saved checklist state does not match its assignment history"
            )
        submission = self.get_checklist_submission(item.id)
        was_submitted = item.state in (
            EvidenceState.READY_FOR_REVIEW,
            EvidenceState.REVIEWED,
        )
        if was_submitted != (submission is not None) or (
            submission is not None
            and (
                item.evidence_reference is None
                or submission.actor_id != item.owner_id
                or assignment is None
                or submission.sequence <= assignment.sequence
                or submission.occurred_at < assignment.occurred_at
            )
        ):
            raise ValueError(
                "saved checklist state does not match its submission history"
            )
        return assignment, submission

    def _get_subject_event(
        self, subject_id: UUID, action: AuditAction
    ) -> AuditEvent | None:
        row = (
            self.session.execute(
                select(audit_events).where(
                    audit_events.c.tenant_id == self.tenant_id,
                    audit_events.c.action == action,
                    audit_events.c.subject_id == subject_id,
                )
            )
            .mappings()
            .one_or_none()
        )
        return AuditEvent.model_validate(row) if row is not None else None

    def record_override(self, decision: ReviewerOverride, event_id: UUID) -> AuditEvent:
        decision = ReviewerOverride.model_validate(decision)
        self._check_tenant(decision.original.tenant_id)
        if self.get_assessment(decision.original.id) != decision.original:
            raise ValueError(
                "override must refer to the exact stored original assessment"
            )
        with self.session.begin_nested():
            self.add_assessment(decision.revised)
            self.session.execute(
                insert(reviewer_overrides).values(
                    tenant_id=self.tenant_id,
                    original_id=decision.original.id,
                    revised_id=decision.revised.id,
                    payload=decision.model_dump(mode="json"),
                )
            )
            return self._append_event(
                event_id,
                AuditAction.COVERAGE_OVERRIDDEN,
                decision.revised.id,
                decision.review.reviewed_at,
                decision.review.reviewer_id,
            )

    def get_override(self, original_id: UUID) -> ReviewerOverride | None:
        payload = self.session.execute(
            select(reviewer_overrides.c.payload).where(
                reviewer_overrides.c.tenant_id == self.tenant_id,
                reviewer_overrides.c.original_id == original_id,
            )
        ).scalar_one_or_none()
        return ReviewerOverride.model_validate(payload) if payload is not None else None

    def record_approval(self, packet: ApprovedPacket, event_id: UUID) -> AuditEvent:
        packet = ApprovedPacket.model_validate(packet)
        self._check_tenant(packet.content.tenant_id)
        sources = SourceStore(self.session)
        for source in packet.content.sources:
            if (
                sources.get_document(source.document.id) != source.document
                or sources.get_version(source.version.id) != source.version
                or any(
                    sources.get_section(section.id) != section
                    for section in source.sections
                )
            ):
                raise ValueError("approval requires exact stored source provenance")
        if any(
            self.get_checklist_item(item.id) != item
            for item in packet.content.checklist
        ):
            raise ValueError("approval requires exact stored checklist items")
        with self.session.begin_nested():
            self.session.execute(
                insert(export_approvals).values(
                    tenant_id=self.tenant_id,
                    packet_id=packet.content.id,
                    approval_id=packet.approval.id,
                    packet_sha256=packet.approval.packet_sha256,
                    payload=packet.model_dump(mode="json"),
                )
            )
            return self._append_event(
                event_id,
                AuditAction.EXPORT_APPROVED,
                packet.content.id,
                packet.approval.review.reviewed_at,
                packet.approval.review.reviewer_id,
            )

    def get_approval(self, packet_id: UUID) -> ApprovedPacket | None:
        row = (
            self.session.execute(
                select(export_approvals).where(
                    export_approvals.c.tenant_id == self.tenant_id,
                    export_approvals.c.packet_id == packet_id,
                )
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            return None
        packet = ApprovedPacket.model_validate(row["payload"])
        if (
            packet.content.tenant_id != self.tenant_id
            or packet.content.id != packet_id
            or packet.approval.id != row["approval_id"]
            or packet.approval.packet_sha256 != row["packet_sha256"]
        ):
            raise ValueError("saved approval metadata does not match its packet")
        return packet

    def list_events(self) -> tuple[AuditEvent, ...]:
        rows = self.session.execute(
            select(audit_events)
            .where(
                audit_events.c.tenant_id == self.tenant_id,
            )
            .order_by(audit_events.c.sequence)
        ).mappings()
        return tuple(map(AuditEvent.model_validate, rows))

    def _append_event(
        self,
        event_id: UUID,
        action: AuditAction,
        subject_id: UUID,
        occurred_at: datetime,
        actor_id: UUID,
    ) -> AuditEvent:
        insert_head = (
            pg_insert
            if self.session.get_bind().dialect.name == "postgresql"
            else sqlite_insert
        )
        statement = insert_head(audit_heads).values(
            tenant_id=self.tenant_id, sequence=1
        )
        advance = statement.on_conflict_do_update(
            index_elements=[audit_heads.c.tenant_id],
            set_={"sequence": audit_heads.c.sequence + 1},
        )
        sequence = self.session.execute(
            advance.returning(audit_heads.c.sequence)
        ).scalar_one()
        event = AuditEvent(
            id=event_id,
            tenant_id=self.tenant_id,
            sequence=sequence,
            action=action,
            subject_id=subject_id,
            occurred_at=occurred_at,
            actor_id=actor_id,
        )
        self.session.execute(insert(audit_events).values(event.model_dump()))
        return event
