import { VerdictBadge } from "./Badge";

function Block({ label, text }) {
  return (
    <div className="block">
      <div className="block-label">{label}</div>
      <pre>{text === "" ? " " : text}</pre>
    </div>
  );
}

export default function RunResults({ result, error, running }) {
  if (running) return <p className="muted" role="status">Running your code…</p>;
  if (error) return <p className="error" role="alert">{error}</p>;
  if (!result) return <p className="muted">Press <strong>Run</strong> to try your code on the examples.</p>;

  return (
    <div className="results">
      {result.results.map((r) => (
        <section className="case" key={r.position} aria-label={`Example ${r.position}`}>
          <header>
            <strong>Example {r.position}</strong> <VerdictBadge verdict={r.verdict} />
            <span className="muted"> {r.time_ms} ms</span>
          </header>
          <div className="blocks">
            <Block label="Input" text={r.input_data} />
            <Block label="Expected output" text={r.expected_output} />
            <Block label="Your output" text={r.actual_output} />
          </div>
          {r.stderr && <Block label="Error message" text={r.stderr} />}
        </section>
      ))}
      {result.results.length === 0 && <p className="muted">This problem has no public examples.</p>}
      {result.custom && (
        <section className="case" aria-label="Custom input">
          <header>
            <strong>Your custom input</strong> <VerdictBadge verdict={result.custom.verdict} />
            <span className="muted"> {result.custom.time_ms} ms</span>
          </header>
          <div className="blocks">
            <Block label="Input" text={result.custom.input_data} />
            <Block label="Your output" text={result.custom.output} />
          </div>
          {result.custom.stderr && <Block label="Error message" text={result.custom.stderr} />}
        </section>
      )}
    </div>
  );
}
