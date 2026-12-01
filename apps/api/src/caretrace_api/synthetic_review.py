from collections.abc import Callable
from datetime import date
from uuid import UUID, uuid4, uuid5

from caretrace_contracts.assessment import (
    CoverageLabel,
    ObligationCandidate,
    ReviewRecord,
)
from caretrace_contracts.review import AuditAction, AuditEvent, ReviewerOverride
from caretrace_contracts.sources import SourceDocument, SourceSection, SourceVersion

from caretrace_api.database import Database
from caretrace_api.public_ipac import find_verified_section
from caretrace_api.review_store import ReviewStore
from caretrace_api.source_store import SourceStore
from caretrace_api.synthetic_coverage import (
    PolicyExample,
    SurveillanceObligation,
    SyntheticCoverageResult,
    assess_surveillance_policy,
    load_policy_example,
)
from caretrace_api.workflow_store import WorkflowStore

_REVIEW_DATE = date(2025, 7, 1)


def _citation_id(obligation: ObligationCandidate) -> UUID:
    return uuid5(obligation.obligation_id, "source-citation")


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
    citation_id = _citation_id(source.obligation)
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


def record_synthetic_override(
    database: Database,
    review: ReviewRecord,
    label: CoverageLabel,
    supporting_ids: tuple[UUID, ...] = (),
) -> UUID:
    policy = load_policy_example(PolicyExample.AMBIGUOUS)
    comparison = assess_surveillance_policy(policy, _REVIEW_DATE)
    if comparison.status == "insufficient_evidence":
        raise ValueError("verified evidence is unavailable for the synthetic review")
    source = comparison.source
    section = find_verified_section(_REVIEW_DATE, source.obligation.source)
    if section is None:
        raise ValueError(
            "verified source section is unavailable for the synthetic review"
        )

    decision = build_override(comparison, review, label, supporting_ids)
    with database.session() as session:
        store = WorkflowStore(session, policy.document.tenant_id)
        original_id = decision.original.id
        if store.get_override(original_id) is not None:
            raise ValueError("an override already exists for this assessment")
        citation_id = store_verified_source(SourceStore(session), source, section)
        store_original_comparison(store, comparison, policy.text, citation_id)
        store.record_override(decision, uuid4())
    return original_id


def load_saved_decision(
    store: WorkflowStore, original_id: UUID
) -> tuple[ReviewerOverride, AuditEvent] | None:
    decision = store.get_override(original_id)
    if decision is None:
        return None
    if (
        store.get_assessment(original_id) != decision.original
        or store.get_assessment(decision.revised.id) != decision.revised
    ):
        raise ValueError("saved review assessments do not match the decision")

    events = tuple(
        event
        for event in store.list_events()
        if event.action is AuditAction.COVERAGE_OVERRIDDEN
        and event.subject_id == decision.revised.id
    )
    if len(events) != 1:
        raise ValueError("saved review requires exactly one coverage override event")
    (event,) = events
    if (event.actor_id, event.occurred_at) != (
        decision.review.reviewer_id,
        decision.review.reviewed_at,
    ):
        raise ValueError(
            "saved audit event does not match the recorded reviewer decision"
        )
    return decision, event


def load_saved_source(
    store: SourceStore, obligation: ObligationCandidate, as_of: date
) -> tuple[SourceDocument, SourceVersion, SourceSection]:
    citation = obligation.source
    version = store.get_version(citation.source_version_id)
    section = store.get_section(citation.section_id)
    if (
        version is None
        or version.is_effective_on(as_of) is not True
        or section is None
        or not citation.matches(section)
        or store.get_citation(_citation_id(obligation)) != citation
    ):
        raise ValueError("saved source evidence does not match the review citation")
    document = store.get_document(version.document_id)
    if document is None:
        raise ValueError("saved source document is unavailable")
    return document, version, section
