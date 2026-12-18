import Editor from "@monaco-editor/react";
import { useCallback, useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import { Link, useParams } from "react-router-dom";
import { api, ApiError } from "../api";
import { VerdictBadge } from "../components/Badge";
import RunResults from "../components/RunResults";
import SubmissionStatus from "../components/SubmissionStatus";
import { LANGUAGE_LABELS, MONACO_LANGUAGE, SUPPORTED_LANGUAGES, saveStateText } from "../format";

const SAVE_DELAY_MS = 1200;
const errorText = (e) => (e instanceof ApiError ? e.message : "Could not reach the server.");

export default function Solve() {
  const problemId = Number(useParams().id);

  const [problem, setProblem] = useState(null);
  const [loadError, setLoadError] = useState("");
  const [language, setLanguage] = useState(SUPPORTED_LANGUAGES[0]);
  const [code, setCode] = useState("");
  const [ready, setReady] = useState(false); // the draft for this language has been loaded
  const [saveState, setSaveState] = useState("idle");

  const [useCustom, setUseCustom] = useState(false);
  const [customInput, setCustomInput] = useState("");
  const [running, setRunning] = useState(false);
  const [runResult, setRunResult] = useState(null);
  const [runError, setRunError] = useState("");

  const [submitting, setSubmitting] = useState(false);
  const [submission, setSubmission] = useState(null);
  const [submitError, setSubmitError] = useState("");
  const [history, setHistory] = useState([]);
  const [tab, setTab] = useState("run"); // which result panel is shown

  // ---- autosave (stored on the server, so it survives reloads and other devices) ----
  const dirty = useRef(false);
  const latest = useRef({ language, code });
  latest.current = { language, code };

  const saveNow = useCallback(async () => {
    if (!dirty.current) return;
    const { language: lang, code: text } = latest.current;
    dirty.current = false;
    setSaveState("saving");
    try {
      await api.saveDraft(problemId, lang, text);
      setSaveState("saved");
    } catch {
      dirty.current = true; // try again on the next change or flush
      setSaveState("error");
    }
  }, [problemId]);

  useEffect(() => {
    if (!ready || !dirty.current) return;
    const timer = setTimeout(saveNow, SAVE_DELAY_MS);
    return () => clearTimeout(timer);
  }, [code, ready, saveNow]);

  useEffect(() => {
    window.addEventListener("pagehide", saveNow);
    return () => {
      window.removeEventListener("pagehide", saveNow);
      saveNow(); // leaving this page: save what is pending
    };
  }, [saveNow]);

  // ---- load problem + history ----
  const refreshHistory = useCallback(
    () => api.submissions(problemId).then(setHistory).catch(() => {}),
    [problemId]
  );

  useEffect(() => {
    let cancelled = false;
    setProblem(null);
    setLoadError("");
    setSubmission(null);
    api.problem(problemId)
      .then((p) => !cancelled && setProblem(p))
      .catch((e) => !cancelled && setLoadError(errorText(e)));
    api.submissions(problemId)
      .then(async (list) => {
        if (cancelled) return;
        setHistory(list);
        if (list.length > 0) {
          // show the latest submission; if it is still being judged, polling resumes by itself
          const latestSub = await api.submission(list[0].id);
          if (!cancelled) setSubmission(latestSub);
        }
      })
      .catch(() => {});
    return () => { cancelled = true; };
  }, [problemId]);

  // ---- load the draft (or starter code) whenever the problem or language changes ----
  useEffect(() => {
    if (!problem) return;
    let cancelled = false;
    setReady(false);
    api.getDraft(problemId, language)
      .then((d) => d.code ?? problem.starter_code?.[language] ?? "")
      .catch(() => problem.starter_code?.[language] ?? "")
      .then((text) => {
        if (cancelled) return;
        dirty.current = false;
        setCode(text);
        setSaveState("idle");
        setReady(true);
      });
    return () => { cancelled = true; };
  }, [problem, problemId, language]);

  async function changeLanguage(next) {
    await saveNow(); // never lose work when switching language
    setLanguage(next);
  }

  // ---- live status of the current submission ----
  const activeId = submission && submission.status !== "finished" ? submission.id : null;
  useEffect(() => {
    if (!activeId) return;
    let cancelled = false;
    let timer;
    let polls = 0;
    const tick = async () => {
      try {
        const s = await api.submission(activeId);
        if (cancelled) return;
        setSubmission(s);
        if (s.status === "finished") { refreshHistory(); return; }
      } catch { /* network hiccup: keep trying */ }
      polls += 1;
      timer = setTimeout(tick, polls < 20 ? 1000 : 2000);
    };
    timer = setTimeout(tick, 700);
    return () => { cancelled = true; clearTimeout(timer); };
  }, [activeId, refreshHistory]);

  // ---- actions ----
  async function handleRun() {
    setTab("run");
    setRunError("");
    setRunning(true);
    try {
      setRunResult(await api.run(problemId, { language, code, custom_input: useCustom && customInput ? customInput : null }));
    } catch (e) {
      setRunResult(null);
      setRunError(errorText(e));
    } finally {
      setRunning(false);
    }
  }

  async function handleSubmit() {
    setTab("submit");
    setSubmitError("");
    setSubmitting(true);
    try {
      await saveNow();
      setSubmission(await api.submit(problemId, { language, code }));
      refreshHistory();
    } catch (e) {
      setSubmitError(errorText(e));
    } finally {
      setSubmitting(false);
    }
  }

  async function openSubmission(id) {
    setTab("submit");
    setSubmitError("");
    try { setSubmission(await api.submission(id)); } catch (e) { setSubmitError(errorText(e)); }
  }

  if (loadError) return <main className="page"><p className="error" role="alert">{loadError}</p><Link to="/problems">← Back to problems</Link></main>;
  if (!problem) return <main className="page"><p className="muted" role="status">Loading problem…</p></main>;

  const busy = submission && submission.status !== "finished";

  return (
    <div className="solve">
      {/* LEFT: statement */}
      <section className="pane statement" aria-label="Problem statement">
        <Link to="/problems">← All problems</Link>
        <h1>{problem.title}</h1>
        <p className="meta muted">
          <span className="capitalize">{problem.difficulty}</span> · {problem.marks} marks ·
          {" "}{problem.time_limit_ms} ms · {problem.memory_limit_mb} MB
        </p>
        <ReactMarkdown>{problem.statement}</ReactMarkdown>
        {problem.input_format && (<><h2>Input</h2><ReactMarkdown>{problem.input_format}</ReactMarkdown></>)}
        {problem.output_format && (<><h2>Output</h2><ReactMarkdown>{problem.output_format}</ReactMarkdown></>)}
        {problem.constraints && (<><h2>Constraints</h2><ReactMarkdown>{problem.constraints}</ReactMarkdown></>)}
        {problem.public_tests.map((t, i) => (
          <div key={i}>
            <h2>Example {i + 1}</h2>
            <div className="blocks">
              <div className="block"><div className="block-label">Input</div><pre>{t.input_data}</pre></div>
              <div className="block"><div className="block-label">Output</div><pre>{t.expected_output}</pre></div>
            </div>
          </div>
        ))}
      </section>

      {/* RIGHT: editor + results */}
      <section className="pane work" aria-label="Code editor and results">
        <div className="toolbar">
          <label className="inline">Language
            <select value={language} onChange={(e) => changeLanguage(e.target.value)}>
              {SUPPORTED_LANGUAGES.map((l) => <option key={l} value={l}>{LANGUAGE_LABELS[l] ?? l}</option>)}
            </select>
          </label>
          <span className="save-state muted" role="status">{saveStateText(saveState)}</span>
          <span className="spacer" />
          <button onClick={handleRun} disabled={running || !ready}>{running ? "Running…" : "Run"}</button>
          <button className="primary" onClick={handleSubmit} disabled={submitting || busy || !ready}>
            {submitting ? "Submitting…" : busy ? "Judging…" : "Submit"}
          </button>
        </div>

        <div className="editor-box">
          <Editor
            height="100%"
            language={MONACO_LANGUAGE[language]}
            theme="vs-dark"
            value={code}
            onChange={(value) => { dirty.current = true; setCode(value ?? ""); }}
            options={{ minimap: { enabled: false }, fontSize: 14, scrollBeyondLastLine: false, automaticLayout: true, ariaLabel: "Code editor" }}
            loading={<p className="muted pad">Loading editor…</p>}
          />
        </div>
        <p className="muted small">Keyboard tip: press Esc, then Tab, to leave the editor.</p>

        <label className="inline custom-toggle">
          <input type="checkbox" checked={useCustom} onChange={(e) => setUseCustom(e.target.checked)} />
          Also run on my own input
        </label>
        {useCustom && (
          <textarea className="custom-input" rows={3} value={customInput} maxLength={100000}
                    onChange={(e) => setCustomInput(e.target.value)} aria-label="Custom input" placeholder="Type your input here" />
        )}

        <div className="tabs" role="tablist" aria-label="Output panels">
          <button role="tab" aria-selected={tab === "run"} className={tab === "run" ? "tab active" : "tab"} onClick={() => setTab("run")}>Run results</button>
          <button role="tab" aria-selected={tab === "submit"} className={tab === "submit" ? "tab active" : "tab"} onClick={() => setTab("submit")}>Submission</button>
          <button role="tab" aria-selected={tab === "history"} className={tab === "history" ? "tab active" : "tab"} onClick={() => setTab("history")}>History ({history.length})</button>
        </div>
        <div className="panel">
          {tab === "run" && <RunResults result={runResult} error={runError} running={running} />}
          {tab === "submit" && <SubmissionStatus submission={submission} error={submitError} />}
          {tab === "history" && (
            history.length === 0 ? <p className="muted">No submissions yet.</p> : (
              <ul className="history">
                {history.map((h) => (
                  <li key={h.id}>
                    <button className="link" onClick={() => openSubmission(h.id)}>#{h.id}</button>{" "}
                    {h.status === "finished"
                      ? <><VerdictBadge verdict={h.verdict} /> <span className="muted">{h.passed_count}/{h.total_count} · {new Date(h.created_at).toLocaleString()}</span></>
                      : <span className="muted">{h.status}…</span>}
                  </li>
                ))}
              </ul>
            )
          )}
        </div>
      </section>
    </div>
  );
}
