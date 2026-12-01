from uuid import UUID, uuid4

from caretrace_contracts.assessment import CoverageLabel, ReviewRecord
from caretrace_contracts.review import ReviewerOverride

from caretrace_api.synthetic_coverage import SyntheticCoverageResult


def build_override(
    comparison: SyntheticCoverageResult,
    review: ReviewRecord,
    label: CoverageLabel,
    supporting_ids: tuple[UUID, ...],
) -> ReviewerOverride:
    searched = {excerpt.id: excerpt for excerpt in comparison.searched_excerpts}
    if not set(supporting_ids) <= searched.keys():
        raise ValueError("choose supporting passages from the searched excerpts")

    original = comparison.assessment
    revised = original.model_copy(
        update={
            "id": uuid4(),
            "assessed_at": review.reviewed_at,
            "label": label,
            "supporting_passages": tuple(searched[item] for item in supporting_ids),
        }
    )
    return ReviewerOverride(original=original, revised=revised, review=review)
