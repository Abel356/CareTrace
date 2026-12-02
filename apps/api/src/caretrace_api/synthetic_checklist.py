from uuid import UUID, uuid5

from caretrace_contracts.review import EvidenceChecklistItem

from caretrace_api.database import Database
from caretrace_api.synthetic_coverage import PolicyExample, load_policy_example
from caretrace_api.synthetic_review import (
    SYNTHETIC_REVIEW_DATE,
    SyntheticReviewReceipt,
    load_synthetic_override,
    review_citation_id,
)
from caretrace_api.workflow_store import WorkflowStore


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


def draft_synthetic_checklist_item(
    database: Database, tenant_id: UUID, original_id: UUID
) -> EvidenceChecklistItem:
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
    return item
