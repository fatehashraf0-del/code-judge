import { statusText } from "../format";
import { VerdictBadge } from "./Badge";

export default function SubmissionStatus({ submission, error }) {
  // aria-live: screen readers announce each change (queued, running, finished)
  return (
    <div aria-live="polite">
      {error && <p className="error" role="alert">{error}</p>}
      {!submission && !error && <p className="muted">Press <strong>Submit</strong> to judge your code on all test cases.</p>}
      {submission && submission.status !== "finished" && (
        <p className="status-line"><span className="spinner" aria-hidden="true" /> {statusText(submission.status)}</p>
      )}
      {submission && submission.status === "finished" && (
        <div className="submission">
          <p className="status-line">
            <VerdictBadge verdict={submission.verdict} />
            {submission.verdict !== "internal_error" && (
              <strong> Passed {submission.passed_count} of {submission.total_count} tests</strong>
            )}
            {submission.time_ms != null && <span className="muted"> · slowest test {submission.time_ms} ms</span>}
          </p>
          {submission.verdict === "internal_error" && (
            <p className="muted">Our judging system had a problem. This is not caused by your code. Please submit again in a moment.</p>
          )}
          {submission.error_message && (
            <div className="block"><div className="block-label">Error message</div><pre>{submission.error_message}</pre></div>
          )}
          <ul className="test-chips" aria-label="Results per test case">
            {submission.results.map((r) => (
              <li key={r.position}>
                <VerdictBadge verdict={r.verdict} />
                <span className="muted"> Test {r.position} ({r.is_public ? "example" : "hidden"})</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
