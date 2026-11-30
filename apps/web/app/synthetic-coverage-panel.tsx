import type { components } from "@caretrace/contracts/api";
import { isCalendarDate } from "../lib/calendar-date";
import { getSyntheticCoverage } from "../lib/synthetic-coverage";
import { SyntheticCoverageResult } from "./synthetic-coverage-result";

type PolicyExample = components["schemas"]["PolicyExample"];
const examples = {
  direct: "Direct support",
  partial: "Partial support",
  unrelated: "Unrelated policy",
  ambiguous: "Ambiguous wording",
} satisfies Record<PolicyExample, string>;

function isPolicyExample(
  value: string | string[] | undefined,
): value is PolicyExample {
  return typeof value === "string" && Object.hasOwn(examples, value);
}

export async function SyntheticCoveragePanel({
  searchParams,
}: Pick<PageProps<"/">, "searchParams">) {
  const { coverage_as_of, coverage_example } = await searchParams;
  const example = isPolicyExample(coverage_example) ? coverage_example : "";
  const date =
    typeof coverage_as_of === "string" && isCalendarDate(coverage_as_of)
      ? coverage_as_of
      : "";
  const submitted =
    coverage_example !== undefined || coverage_as_of !== undefined;
  const result =
    example && date
      ? await getSyntheticCoverage({ example, as_of: date })
      : null;

  return (
    <section
      id="synthetic-coverage"
      aria-labelledby="synthetic-coverage-heading"
      className="card citation-panel"
      tabIndex={-1}
    >
      <h2 id="synthetic-coverage-heading">
        Synthetic surveillance policy comparison
      </h2>
      <p id="synthetic-coverage-scope">
        Compare a bundled policy example with verified historical IPAC evidence.
      </p>
      <form
        action="/#synthetic-coverage"
        method="get"
        className="citation-form"
        aria-describedby="synthetic-coverage-scope"
      >
        <label>
          Policy example
          <select name="coverage_example" defaultValue={example} required>
            <option value="">Choose an example</option>
            {Object.entries(examples).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Review date
          <input
            type="date"
            name="coverage_as_of"
            defaultValue={date}
            required
          />
        </label>
        <button type="submit">Compare policy</button>
      </form>
      {result ? (
        <SyntheticCoverageResult result={result} />
      ) : submitted ? (
        <p role="status">
          Choose a bundled policy example and enter a valid review date.
        </p>
      ) : null}
    </section>
  );
}
