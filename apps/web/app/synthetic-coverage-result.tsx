import {
  coverageLabels,
  type SyntheticCoverage,
} from "../lib/synthetic-coverage";

export function SyntheticCoverageResult({
  result,
}: {
  result: SyntheticCoverage;
}) {
  if (result.status === "unavailable") {
    return <p role="status">Policy comparison is unavailable. Try again.</p>;
  }
  if (result.status === "insufficient_evidence") {
    return (
      <p role="status">
        Insufficient evidence for this review date in the curated IPAC
        snapshots.
      </p>
    );
  }

  const { assessment, policy, searched_excerpts, source } = result;
  const { citation_url, document, locator, obligation, version } = source;
  const supportingIds = new Set(
    assessment.supporting_passages.map(({ id }) => id),
  );
  return (
    <section
      className="citation-result"
      aria-labelledby="coverage-result-heading"
    >
      <div className="card-header">
        <h3 id="coverage-result-heading">Provisional policy coverage</h3>
        <p className="status">{coverageLabels[assessment.label]}</p>
      </div>
      <p>Review date {assessment.as_of}</p>
      <figure>
        <blockquote cite={citation_url}>{obligation.source.quote}</blockquote>
        <figcaption>
          <a href={citation_url}>
            Ontario e-Laws, {document.title}, {locator} ({version.version})
          </a>
          <p>
            Ontario ({document.jurisdiction}) · Effective from{" "}
            {version.effective_from} until {version.effective_until} (exclusive)
          </p>
        </figcaption>
      </figure>
      <section
        className="coverage-policy"
        aria-labelledby="coverage-policy-heading"
      >
        <h4 id="coverage-policy-heading">Searched policy passages</h4>
        <p>
          {policy.title} · {policy.version} example
        </p>
        {searched_excerpts.map(({ id, quote }) => (
          <figure key={id}>
            <blockquote>{quote}</blockquote>
            {supportingIds.has(id) ? (
              <figcaption>Supporting policy excerpt</figcaption>
            ) : null}
          </figure>
        ))}
        {supportingIds.size === 0 ? (
          <p>No supporting excerpt was identified.</p>
        ) : null}
      </section>
    </section>
  );
}
