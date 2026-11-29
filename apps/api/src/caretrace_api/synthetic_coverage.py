import argparse
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime
from enum import StrEnum
from hashlib import sha256
from typing import Annotated, Literal
from uuid import NAMESPACE_URL, uuid5

from caretrace_contracts.assessment import (
    CoverageAssessment,
    CoverageLabel,
    ObligationCandidate,
    PolicyClassification,
    PolicyDocument,
    PolicyExcerpt,
)
from caretrace_contracts.common import Contract, SourceUrl
from caretrace_contracts.sources import CitationSpan, SourceDocument, SourceVersion
from pydantic import Field

from caretrace_api.citation_lookup import InsufficientEvidence
from caretrace_api.public_ipac import lookup

_SUBSECTION = "s. 102 (2)"
_CLAUSE = f"{_SUBSECTION} (a)"
_EXPECTED_PREFIX = (
    "The licensee shall implement, (a) any surveillance protocols issued by the Director "
    "for a particular communicable disease or disease of public health significance; and"
)
_DEMO_TIME = datetime(2026, 11, 28, tzinfo=UTC)
_DEMO_TENANT = uuid5(NAMESPACE_URL, "https://caretrace.invalid/synthetic/ipac")
_DEMO_DOCUMENT = uuid5(_DEMO_TENANT, "surveillance-policy")

_DIRECTIVE = "The home implements Director-issued surveillance protocols"
_DIRECT_SUPPORT = f"{_DIRECTIVE} for communicable diseases and diseases of public health significance."
_PARTIAL_SUPPORT = f"{_DIRECTIVE}."
_TRAINING_PASSAGE = "The home keeps an orientation schedule for new staff."
_INVENTORY_PASSAGE = "The home checks its supply inventory each Friday."


class PolicyExample(StrEnum):
    DIRECT = "direct"
    PARTIAL = "partial"
    UNRELATED = "unrelated"
    AMBIGUOUS = "ambiguous"


_EXAMPLE_PASSAGES = {
    PolicyExample.DIRECT: _DIRECT_SUPPORT,
    PolicyExample.PARTIAL: _PARTIAL_SUPPORT,
    PolicyExample.UNRELATED: _INVENTORY_PASSAGE,
    PolicyExample.AMBIGUOUS: "The home may use disease surveillance protocols as appropriate.",
}


@dataclass(frozen=True)
class SyntheticPolicy:
    document: PolicyDocument
    text: str
    excerpts: tuple[PolicyExcerpt, ...]

    def validate_excerpts(self) -> None:
        if self.document.classification is not PolicyClassification.SYNTHETIC:
            raise ValueError("offline coverage requires a synthetic policy")
        if (
            sha256(self.text.encode("utf-8")).hexdigest()
            != self.document.original_sha256
        ):
            raise ValueError("policy text does not match the version checksum")
        excerpt_ids = {excerpt.id for excerpt in self.excerpts}
        if not excerpt_ids or len(excerpt_ids) != len(self.excerpts):
            raise ValueError("policy must supply nonempty excerpts with unique IDs")
        if any(
            not excerpt.matches(self.document, self.text) for excerpt in self.excerpts
        ):
            raise ValueError(
                "each excerpt must match its tenant, policy version and text"
            )


def load_policy_example(example: PolicyExample) -> SyntheticPolicy:
    text = f"{_TRAINING_PASSAGE}\n\n{_EXAMPLE_PASSAGES[example]}"
    digest = sha256(text.encode("utf-8")).hexdigest()
    version_id = uuid5(_DEMO_DOCUMENT, digest)
    document = PolicyDocument(
        tenant_id=_DEMO_TENANT,
        version_id=version_id,
        document_id=_DEMO_DOCUMENT,
        title="Synthetic surveillance policy",
        version=example,
        classification=PolicyClassification.SYNTHETIC,
        registered_at=_DEMO_TIME,
        original_sha256=digest,
    )
    excerpts = tuple(
        PolicyExcerpt(
            id=uuid5(version_id, f"{passage.start()}:{passage.end()}"),
            tenant_id=document.tenant_id,
            policy_version_id=version_id,
            start=passage.start(),
            end=passage.end(),
            quote=passage[0],
        )
        for passage in re.finditer(r"[^\n]+", text)
    )
    return SyntheticPolicy(document=document, text=text, excerpts=excerpts)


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


class SyntheticCoverageResult(Contract):
    status: Literal["assessed"] = "assessed"
    source: SurveillanceObligation
    policy: PolicyDocument
    searched_excerpts: tuple[PolicyExcerpt, ...]
    assessment: CoverageAssessment


type CoverageComparison = Annotated[
    SyntheticCoverageResult | InsufficientEvidence, Field(discriminator="status")
]


def _assess_passages(
    excerpts: tuple[PolicyExcerpt, ...],
) -> tuple[CoverageLabel, tuple[PolicyExcerpt, ...]]:
    relevant = tuple(
        excerpt
        for excerpt in excerpts
        if excerpt.quote not in {_TRAINING_PASSAGE, _INVENTORY_PASSAGE}
    )
    if not relevant:
        return CoverageLabel.NO_SUPPORT, ()
    if any(
        excerpt.quote not in {_DIRECT_SUPPORT, _PARTIAL_SUPPORT} for excerpt in relevant
    ):
        return CoverageLabel.NEEDS_REVIEW, ()
    complete = tuple(
        excerpt for excerpt in relevant if excerpt.quote == _DIRECT_SUPPORT
    )
    if complete:
        return CoverageLabel.ADDRESSED, complete
    return CoverageLabel.PARTIAL, relevant


def assess_surveillance_policy(
    policy: SyntheticPolicy, as_of: date
) -> SyntheticCoverageResult | InsufficientEvidence:
    policy.validate_excerpts()
    source = resolve_surveillance_obligation(as_of)
    if source is None:
        return InsufficientEvidence(status="insufficient_evidence")

    label, supporting = _assess_passages(policy.excerpts)
    document = policy.document
    obligation_id = source.obligation.obligation_id
    return SyntheticCoverageResult(
        source=source,
        policy=document,
        searched_excerpts=policy.excerpts,
        assessment=CoverageAssessment(
            id=uuid5(
                document.version_id, f"{document.tenant_id}/{obligation_id}/{as_of}"
            ),
            tenant_id=document.tenant_id,
            obligation_id=obligation_id,
            policy_version_id=document.version_id,
            as_of=as_of,
            assessed_at=_DEMO_TIME,
            label=label,
            searched_excerpt_ids=tuple(excerpt.id for excerpt in policy.excerpts),
            supporting_passages=supporting,
        ),
    )


def compare_policy_example(example: PolicyExample, as_of: date) -> CoverageComparison:
    return assess_surveillance_policy(load_policy_example(example), as_of)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compare a synthetic policy with one verified IPAC citation offline"
    )
    parser.add_argument("--as-of", type=date.fromisoformat, required=True)
    parser.add_argument(
        "--example", type=PolicyExample, choices=list(PolicyExample), required=True
    )
    args = parser.parse_args()
    result = compare_policy_example(args.example, args.as_of)
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
