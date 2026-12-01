import argparse
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from uuid import UUID, uuid4, uuid5

from caretrace_contracts.assessment import (
    CoverageLabel,
    ObligationCandidate,
    PolicyClassification,
    PolicyDocument,
    PolicyExcerpt,
    ReviewRecord,
)
from caretrace_contracts.common import Contract
from caretrace_contracts.review import AuditAction, AuditEvent, ReviewerOverride
from caretrace_contracts.sources import SourceDocument, SourceSection, SourceVersion
from pydantic import ValidationError
from sqlalchemy.engine import URL
from sqlalchemy.exc import SQLAlchemyError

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


class SyntheticReviewReceipt(Contract):
    decision: ReviewerOverride
    audit_event: AuditEvent
    obligation: ObligationCandidate
    source_document: SourceDocument
    source_version: SourceVersion
    source_section: SourceSection
    policy: PolicyDocument
    searched_excerpts: tuple[PolicyExcerpt, ...]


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


def read_synthetic_override(
    database: Database, original_id: UUID
) -> SyntheticReviewReceipt | None:
    tenant = load_policy_example(PolicyExample.AMBIGUOUS).document.tenant_id
    with database.session() as session:
        store = WorkflowStore(session, tenant)
        saved = load_saved_decision(store, original_id)
        if saved is None:
            return None
        decision, event = saved
        original = decision.original
        obligation = store.get_obligation(original.obligation_id)
        policy = store.get_policy(original.policy_version_id)
        if (
            obligation is None
            or policy is None
            or policy.classification is not PolicyClassification.SYNTHETIC
        ):
            raise ValueError("saved synthetic policy or obligation is unavailable")
        document, version, section = load_saved_source(
            SourceStore(session), obligation, original.as_of
        )
        excerpts = []
        for excerpt_id in original.searched_excerpt_ids:
            excerpt = store.get_excerpt(excerpt_id)
            if excerpt is None or excerpt.policy_version_id != policy.version_id:
                raise ValueError(
                    "saved searched excerpts do not match the policy version"
                )
            excerpts.append(excerpt)
        if any(
            passage not in excerpts for passage in decision.revised.supporting_passages
        ):
            raise ValueError(
                "saved supporting passages do not match the searched excerpts"
            )
        return SyntheticReviewReceipt(
            decision=decision,
            audit_event=event,
            obligation=obligation,
            source_document=document,
            source_version=version,
            source_section=section,
            policy=policy,
            searched_excerpts=tuple(excerpts),
        )


def _open_review_database(path: Path, *, read_only: bool) -> Database:
    path = path.expanduser().resolve()
    if not path.is_file():
        raise ValueError("select an existing, migrated local SQLite database file")
    return Database(
        URL.create(
            "sqlite+pysqlite",
            database=path.as_uri(),
            query={"mode": "ro" if read_only else "rw", "uri": "true"},
        )
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Review the bundled synthetic coverage example"
    )
    parser.add_argument(
        "--database", type=Path, required=True, help="migrated local SQLite file"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    record = commands.add_parser(
        "record", help="record a decision for the ambiguous example"
    )
    record.add_argument(
        "--reviewer-id", type=UUID, required=True, help="synthetic reviewer UUID"
    )
    record.add_argument(
        "--label",
        type=CoverageLabel,
        required=True,
        choices=(
            CoverageLabel.ADDRESSED,
            CoverageLabel.PARTIAL,
            CoverageLabel.NO_SUPPORT,
        ),
    )
    record.add_argument(
        "--reason", required=True, help="reason using only synthetic details"
    )
    record.add_argument(
        "--supporting-excerpt-id", type=UUID, action="append", default=[]
    )
    show = commands.add_parser("show", help="read a saved review and audit event")
    show.add_argument("--assessment-id", type=UUID, required=True)
    args = parser.parse_args()

    try:
        database = _open_review_database(
            args.database, read_only=args.command == "show"
        )
        try:
            if args.command == "record":
                review = ReviewRecord(
                    reviewer_id=args.reviewer_id,
                    reviewed_at=datetime.now(UTC),
                    reason=args.reason,
                )
                assessment_id = record_synthetic_override(
                    database, review, args.label, tuple(args.supporting_excerpt_id)
                )
            else:
                assessment_id = args.assessment_id
            receipt = read_synthetic_override(database, assessment_id)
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

    if receipt is None:
        parser.error("no saved override for this synthetic assessment")
    print(receipt.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
