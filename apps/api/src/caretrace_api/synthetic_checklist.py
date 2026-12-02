from datetime import date
from uuid import UUID, uuid5

from caretrace_contracts.common import Contract
from caretrace_contracts.review import EvidenceChecklistItem
from caretrace_contracts.sources import SourceDocument, SourceSection, SourceVersion

from caretrace_api.database import Database
from caretrace_api.synthetic_coverage import PolicyExample, load_policy_example
from caretrace_api.synthetic_review import (
    SYNTHETIC_REVIEW_DATE,
    SyntheticReviewReceipt,
    load_synthetic_override,
    review_citation_id,
)
from caretrace_api.workflow_store import WorkflowStore


class SyntheticChecklistReceipt(Contract):
    item: EvidenceChecklistItem
    original_assessment_id: UUID
    as_of: date
    source_document: SourceDocument
    source_version: SourceVersion
    source_section: SourceSection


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
    item: EvidenceChecklistItem, saved: SyntheticReviewReceipt
) -> SyntheticChecklistReceipt:
    return SyntheticChecklistReceipt(
        item=item,
        original_assessment_id=saved.decision.original.id,
        as_of=saved.decision.original.as_of,
        source_document=saved.source_document,
        source_version=saved.source_version,
        source_section=saved.source_section,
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


def read_synthetic_checklist_item(
    database: Database, tenant_id: UUID, original_id: UUID
) -> SyntheticChecklistReceipt:
    with database.session() as session:
        store = WorkflowStore(session, tenant_id)
        saved = _load_checklist_review(store, original_id)
        reviewed_id = saved.decision.revised.id
        item_id = _checklist_item_id(reviewed_id)
        item = store.get_checklist_item(item_id)
        if item is None:
            raise ValueError("no checklist draft for this reviewed assessment")
        if (
            item.id != item_id
            or item.tenant_id != tenant_id
            or item.reviewed_assessment_id != reviewed_id
            or item.source != saved.obligation.source
        ):
            raise ValueError(
                "saved checklist draft does not match the reviewed evidence"
            )
    return _checklist_receipt(item, saved)
