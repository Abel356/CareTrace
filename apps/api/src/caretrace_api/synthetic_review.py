from collections.abc import Callable
from uuid import UUID, uuid4, uuid5

from caretrace_contracts.assessment import CoverageLabel, ReviewRecord
from caretrace_contracts.review import ReviewerOverride
from caretrace_contracts.sources import SourceSection

from caretrace_api.review_store import ReviewStore
from caretrace_api.source_store import SourceStore
from caretrace_api.synthetic_coverage import (
    SurveillanceObligation,
    SyntheticCoverageResult,
)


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


def _store_exact[T](
    existing: T | None, expected: T, insert: Callable[[T], None]
) -> None:
    if existing is None:
        insert(expected)
    elif existing != expected:
        raise ValueError(
            f"stored {type(expected).__name__} differs from verified evidence"
        )


def store_verified_source(
    store: SourceStore, source: SurveillanceObligation, section: SourceSection
) -> UUID:
    document, version = source.document, source.version
    citation = source.obligation.source
    if section.citation_url != source.citation_url or not citation.matches(section):
        raise ValueError("review citation must match the exact verified source section")

    _store_exact(store.get_document(document.id), document, store.add_document)
    _store_exact(store.get_version(version.id), version, store.add_version)
    _store_exact(store.get_section(section.id), section, store.add_section)
    citation_id = uuid5(source.obligation.obligation_id, "source-citation")
    _store_exact(
        store.get_citation(citation_id),
        citation,
        lambda item: store.add_citation(citation_id, item),
    )
    return citation_id


def store_original_comparison(
    store: ReviewStore,
    comparison: SyntheticCoverageResult,
    policy_text: str,
    citation_id: UUID,
) -> None:
    obligation, policy = comparison.source.obligation, comparison.policy
    _store_exact(
        store.get_obligation(obligation.obligation_id),
        obligation,
        lambda item: store.add_obligation(item, citation_id),
    )
    _store_exact(store.get_policy(policy.version_id), policy, store.add_policy)
    for excerpt in comparison.searched_excerpts:
        _store_exact(
            store.get_excerpt(excerpt.id),
            excerpt,
            lambda item: store.add_excerpt(item, policy_text),
        )
    original = comparison.assessment
    _store_exact(store.get_assessment(original.id), original, store.add_assessment)
