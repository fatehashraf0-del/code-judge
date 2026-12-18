import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError } from "../api";
import { StatusBadge } from "../components/Badge";

export default function Problems() {
  const [problems, setProblems] = useState(null);
  const [status, setStatus] = useState({});
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([api.problems(), api.problemStatus()])
      .then(([list, st]) => { setProblems(list); setStatus(st); })
      .catch((e) => setError(e instanceof ApiError ? e.message : "Could not load problems."));
  }, []);

  if (error) return <main className="page"><p className="error" role="alert">{error}</p></main>;
  if (!problems) return <main className="page"><p className="muted" role="status">Loading problems…</p></main>;

  return (
    <main className="page">
      <h1>Problems</h1>
      {problems.length === 0 ? (
        <p className="muted">No problems are published yet.</p>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>#</th><th>Title</th><th>Difficulty</th><th>Marks</th><th>Your status</th></tr>
            </thead>
            <tbody>
              {problems.map((p) => (
                <tr key={p.id}>
                  <td>{p.id}</td>
                  <td><Link to={`/problems/${p.id}`}>{p.title}</Link></td>
                  <td className="capitalize">{p.difficulty}</td>
                  <td>{p.marks}</td>
                  <td><StatusBadge status={status[String(p.id)] ?? "not_attempted"} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </main>
  );
}
