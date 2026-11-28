from datetime import date
from uuid import uuid5

from caretrace_contracts.assessment import ObligationCandidate
from caretrace_contracts.common import Contract, SourceUrl
from caretrace_contracts.sources import CitationSpan, SourceDocument, SourceVersion

from caretrace_api.public_ipac import lookup

_SUBSECTION = "s. 102 (2)"
_CLAUSE = f"{_SUBSECTION} (a)"
_EXPECTED_PREFIX = (
    "The licensee shall implement, (a) any surveillance protocols issued by the Director "
    "for a particular communicable disease or disease of public health significance; and"
)


class SurveillanceObligation(Contract):
    document: SourceDocument
    version: SourceVersion
    locator: str
    citation_url: SourceUrl
    obligation: ObligationCandidate


def resolve_surveillance_obligation(as_of: date) -> SurveillanceObligation | None:
    source = lookup("surveillance", as_of)
    if source.status != "matched":
        return None
    passages = tuple(p for p in source.passages if p.locator == _SUBSECTION)
    if len(passages) != 1:
        return None

    passage = passages[0]
    quote, separator, _ = passage.span.quote.partition("\n(b)")
    if not separator or " ".join(quote.split()) != _EXPECTED_PREFIX:
        return None

    return SurveillanceObligation(
        document=source.document,
        version=source.version,
        locator=_CLAUSE,
        citation_url=passage.citation_url,
        obligation=ObligationCandidate(
            obligation_id=uuid5(source.version.id, _CLAUSE),
            source=CitationSpan(
                source_version_id=passage.span.source_version_id,
                section_id=passage.span.section_id,
                start=passage.span.start,
                end=passage.span.start + len(quote),
                quote=quote,
            ),
            actor="Licensee",
            action="Implement the surveillance protocols",
            condition=(
                "Director-issued protocols for a particular communicable disease "
                "or disease of public health significance"
            ),
            effective_date=source.version.effective_from,
        ),
    )
