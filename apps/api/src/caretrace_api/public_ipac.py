from datetime import date
from pathlib import Path

from caretrace_contracts.sources import CitationSpan, SourceSection

from caretrace_api.citation_lookup import (
    CitedPassage,
    InsufficientEvidence,
    PublicCitationLookup,
    PublicCitationMatch,
    resolve_version,
)
from caretrace_api.public_snapshot import SnapshotManifest, load_verified_snapshot

_CORPUS = Path(__file__).resolve().parents[4] / "corpus/ontario/220246"
_SNAPSHOTS = (_CORPUS / "v28", _CORPUS / "v29")


def _effective_snapshot(
    as_of: date,
) -> tuple[SnapshotManifest, tuple[SourceSection, ...]] | None:
    try:
        snapshots = tuple(load_verified_snapshot(path) for path in _SNAPSHOTS)
    except (OSError, ValueError, OverflowError):
        return None

    version = resolve_version((manifest.version for manifest, _ in snapshots), as_of)
    return next((item for item in snapshots if item[0].version == version), None)


def find_verified_section(as_of: date, citation: CitationSpan) -> SourceSection | None:
    snapshot = _effective_snapshot(as_of)
    if snapshot is None:
        return None
    _, sections = snapshot
    return next((section for section in sections if citation.matches(section)), None)


def lookup(query: str, as_of: date) -> PublicCitationLookup:
    keyword = query.strip().casefold()
    snapshot = _effective_snapshot(as_of) if keyword else None
    if snapshot is None:
        return InsufficientEvidence(status="insufficient_evidence")
    manifest, _ = snapshot

    matches = tuple(
        passage
        for passage in manifest.listed_passages()
        if keyword in passage.citation.quote.casefold()
    )
    if not matches:
        return InsufficientEvidence(status="insufficient_evidence")

    return PublicCitationMatch(
        status="matched",
        document=manifest.document,
        version=manifest.version,
        passages=tuple(
            CitedPassage(
                locator=passage.locator,
                citation_url=passage.citation_url,
                span=passage.citation,
            )
            for passage in matches
        ),
    )
