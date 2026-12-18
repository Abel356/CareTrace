import type {
  getSyntheticPacket,
  PacketQuery,
} from "../../lib/synthetic-packet";

type Preview = Awaited<ReturnType<typeof getSyntheticPacket>>;

export function PacketResult({
  result,
  scope,
}: {
  result: Preview;
  scope: PacketQuery;
}) {
  if (result.status === "insufficient_evidence") {
    return (
      <p role="status">
        Insufficient evidence for this packet. Check the demo IDs and the local
        API configuration.
      </p>
    );
  }
  if (result.status === "unavailable") {
    return <p role="status">Packet preview is unavailable. Try again.</p>;
  }

  const { item, document, section, version } = result.citation;
  const receipt =
    result.approval.status === "recorded" ? result.approval.receipt : null;
  const approval = receipt?.packet.approval;
  return (
    <section
      className="citation-result packet-result"
      aria-labelledby="packet-result-heading"
    >
      <h2 id="packet-result-heading">Provisional packet</h2>
      <p role="status">Reviewed evidence item · As of {result.content.as_of}</p>
      <h3>{item.description}</h3>
      <p>{item.rationale}</p>
      <figure>
        <blockquote cite={section.citation_url}>{item.source.quote}</blockquote>
        <figcaption>
          <a href={section.citation_url}>
            {document.title}, {section.locator} ({version.version})
          </a>
        </figcaption>
      </figure>
      <dl>
        <dt>{approval ? "Approved packet" : "Packet"} digest (SHA-256)</dt>
        <dd>
          <code>{approval?.packet_sha256 ?? result.content_sha256}</code>
        </dd>
      </dl>
      <section aria-labelledby="packet-approval-heading">
        <h3 id="packet-approval-heading">Export approval</h3>
        {receipt && approval ? (
          <dl>
            <dt>Reviewer ID</dt>
            <dd>
              <code>{approval.review.reviewer_id}</code>
            </dd>
            <dt>Decision time (UTC)</dt>
            <dd>
              <time dateTime={approval.review.reviewed_at}>
                {approval.review.reviewed_at}
              </time>
            </dd>
            <dt>Approval audit event</dt>
            <dd>
              <code>{receipt.audit_event.id}</code> (sequence{" "}
              {receipt.audit_event.sequence})
            </dd>
          </dl>
        ) : (
          <p role="status">
            {result.approval.status === "absent"
              ? "No verified approval matches this packet."
              : "Approval receipt is unavailable. Try again."}
          </p>
        )}
        {receipt ? (
          <a href={`/synthetic-packet/markdown?${new URLSearchParams(scope)}`}>
            Download approved Markdown
          </a>
        ) : null}
      </section>
    </section>
  );
}
