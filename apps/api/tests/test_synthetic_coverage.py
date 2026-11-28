from dataclasses import replace
from datetime import date
from pathlib import Path
from uuid import uuid5

import pytest
from caretrace_api import public_ipac, synthetic_coverage
from caretrace_api.public_snapshot import read_snapshot_sections
from caretrace_api.synthetic_coverage import (
    PolicyExample,
    assess_surveillance_policy,
    load_policy_example,
    resolve_surveillance_obligation,
)
from caretrace_contracts.assessment import CoverageLabel, ObligationReviewStatus

_CORPUS = Path(__file__).resolve().parents[3] / "corpus/ontario/220246"


@pytest.mark.parametrize(
    ("as_of", "version"), [(date(2025, 6, 30), "v28"), (date(2025, 7, 1), "v29")]
)
def test_provisional_obligation_cites_exact_clause(as_of: date, version: str) -> None:
    result = resolve_surveillance_obligation(as_of)
    assert result is not None
    assert result.version.version == version
    assert result.locator == "s. 102 (2) (a)"
    assert str(result.citation_url) == (
        f"https://www.ontario.ca/laws/regulation/220246/{version}#BK129"
    )

    obligation = result.obligation
    assert obligation.review_status is ObligationReviewStatus.PROVISIONAL
    assert obligation.effective_date == result.version.effective_from
    assert obligation.source.source_version_id == result.version.id
    section, _ = read_snapshot_sections(
        _CORPUS / version / "source.txt", result.version
    )
    assert obligation.source.start == len("(2) ")
    assert obligation.source.end == section.index("\n(b)")
    assert obligation.source.matches_text(section)


@pytest.mark.parametrize(
    ("example", "label", "has_support"),
    [
        (PolicyExample.DIRECT, CoverageLabel.ADDRESSED, True),
        (PolicyExample.PARTIAL, CoverageLabel.PARTIAL, True),
        (PolicyExample.UNRELATED, CoverageLabel.NO_SUPPORT, False),
        (PolicyExample.AMBIGUOUS, CoverageLabel.NEEDS_REVIEW, False),
    ],
)
def test_assessment_reports_exact_policy_evidence(
    example: PolicyExample, label: CoverageLabel, has_support: bool
) -> None:
    policy = load_policy_example(example)
    review_date = date(2025, 7, 1)
    result = assess_surveillance_policy(policy, review_date)
    assert result.status == "assessed"
    assert result == assess_surveillance_policy(
        load_policy_example(example), review_date
    )
    assert result.assessment.label is label
    assert result.assessment.obligation_id == result.source.obligation.obligation_id
    assert result.assessment.tenant_id == result.policy.tenant_id
    assert result.assessment.policy_version_id == result.policy.version_id
    assert result.assessment.searched_excerpt_ids == tuple(
        excerpt.id for excerpt in result.searched_excerpts
    )
    first, second = result.searched_excerpts
    assert f"{first.quote}\n\n{second.quote}" == policy.text
    assert first.start == 0 and second.start == first.end + 2
    assert all(e.matches(result.policy, policy.text) for e in result.searched_excerpts)
    assert result.assessment.supporting_passages == ((second,) if has_support else ())


@pytest.mark.parametrize("field", ["tenant_id", "policy_version_id"])
def test_assessment_rejects_excerpts_outside_policy_scope(field: str) -> None:
    policy = load_policy_example(PolicyExample.DIRECT)
    training, surveillance = policy.excerpts
    foreign = surveillance.model_copy(update={field: uuid5(surveillance.id, "foreign")})
    assert foreign.matches_text(policy.text)
    with pytest.raises(ValueError, match="tenant, policy version and text"):
        assess_surveillance_policy(
            replace(policy, excerpts=(training, foreign)), date(2025, 6, 30)
        )


def test_assessment_rejects_altered_policy_bytes_and_quotes() -> None:
    policy = load_policy_example(PolicyExample.DIRECT)
    review_date = date(2025, 7, 1)
    with pytest.raises(ValueError, match="version checksum"):
        assess_surveillance_policy(
            replace(policy, text=policy.text.upper()), review_date
        )

    training, surveillance = policy.excerpts
    altered = surveillance.model_copy(update={"quote": surveillance.quote.upper()})
    with pytest.raises(ValueError, match="tenant, policy version and text"):
        assess_surveillance_policy(
            replace(policy, excerpts=(training, altered)), review_date
        )


@pytest.mark.parametrize("as_of", [date(2025, 6, 26), date(2025, 8, 1)])
def test_assessment_abstains_without_an_effective_revision(as_of: date) -> None:
    result = assess_surveillance_policy(
        load_policy_example(PolicyExample.DIRECT), as_of
    )
    assert result.model_dump() == {"status": "insufficient_evidence"}


def test_assessment_abstains_without_a_verifiable_snapshot(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(public_ipac, "_SNAPSHOTS", (_CORPUS / "v28", tmp_path))
    result = assess_surveillance_policy(
        load_policy_example(PolicyExample.DIRECT), date(2025, 6, 30)
    )
    assert result.status == "insufficient_evidence"


def test_assessment_abstains_when_the_verified_wording_changes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    review_date = date(2025, 7, 1)
    public = public_ipac.lookup("surveillance", review_date)
    assert public.status == "matched"
    (passage,) = public.passages
    changed = passage.span.model_copy(
        update={"quote": passage.span.quote.replace("shall", "could")}
    )
    revised = public.model_copy(
        update={"passages": (passage.model_copy(update={"span": changed}),)}
    )
    monkeypatch.setattr(synthetic_coverage, "lookup", lambda query, as_of: revised)
    result = assess_surveillance_policy(
        load_policy_example(PolicyExample.DIRECT), review_date
    )
    assert result.status == "insufficient_evidence"
