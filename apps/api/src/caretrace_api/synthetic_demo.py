from datetime import UTC, datetime
from uuid import UUID, uuid4

from caretrace_contracts.assessment import CoverageLabel, ReviewRecord
from caretrace_contracts.common import Contract, Sha256

from caretrace_api.database import Database
from caretrace_api.synthetic_checklist import (
    SYNTHETIC_EVIDENCE_REFERENCE,
    assign_synthetic_checklist_item,
    draft_synthetic_checklist_item,
    draft_synthetic_packet,
    review_synthetic_checklist_item,
    submit_synthetic_checklist_item,
)
from caretrace_api.synthetic_coverage import PolicyExample, load_policy_example
from caretrace_api.synthetic_review import record_synthetic_override


class SyntheticDemoReceipt(Contract):
    tenant_id: UUID
    original_assessment_id: UUID
    content_sha256: Sha256


def prepare_synthetic_packet(database: Database) -> SyntheticDemoReceipt:
    tenant_id = load_policy_example(PolicyExample.AMBIGUOUS).document.tenant_id
    owner_id, reviewer_id = uuid4(), uuid4()
    original_id = record_synthetic_override(
        database,
        ReviewRecord(
            reviewer_id=reviewer_id,
            reviewed_at=datetime.now(UTC),
            reason="The bundled policy wording does not document implementation.",
        ),
        CoverageLabel.NO_SUPPORT,
    )
    scope = (database, tenant_id, original_id)
    draft_synthetic_checklist_item(*scope)
    assign_synthetic_checklist_item(*scope, owner_id=owner_id, actor_id=reviewer_id)
    submit_synthetic_checklist_item(
        *scope, actor_id=owner_id, evidence_reference=SYNTHETIC_EVIDENCE_REFERENCE
    )
    review_synthetic_checklist_item(
        *scope,
        ReviewRecord(
            reviewer_id=reviewer_id,
            reviewed_at=datetime.now(UTC),
            reason="Reviewed the bundled fictional surveillance protocol.",
        ),
    )
    return SyntheticDemoReceipt(
        tenant_id=tenant_id,
        original_assessment_id=original_id,
        content_sha256=draft_synthetic_packet(*scope).content_sha256(),
    )
