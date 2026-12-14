import type { getSyntheticPacket } from "../../lib/synthetic-packet";

type Preview = Awaited<ReturnType<typeof getSyntheticPacket>>;

export function PacketResult({ result }: { result: Preview }) {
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
        <dt>Packet digest (SHA-256)</dt>
        <dd>
          <code>{result.content_sha256}</code>
        </dd>
      </dl>
    </section>
  );
}
