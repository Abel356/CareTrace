from datetime import date
from pathlib import Path

import pytest
from caretrace_api.public_snapshot import read_snapshot_sections
from caretrace_api.synthetic_coverage import resolve_surveillance_obligation
from caretrace_contracts.assessment import ObligationReviewStatus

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
