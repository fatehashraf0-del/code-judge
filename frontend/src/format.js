// Small pure helpers (easy to unit test).

export const SUPPORTED_LANGUAGES = ["python"]; // more are added with the compiled-language runners

export const LANGUAGE_LABELS = { python: "Python 3" };

export const MONACO_LANGUAGE = { python: "python", c: "c", cpp: "cpp", java: "java", javascript: "javascript" };

const VERDICTS = {
  accepted: { label: "Accepted", tone: "good", icon: "✓" },
  completed: { label: "Completed", tone: "good", icon: "✓" },
  wrong_answer: { label: "Wrong Answer", tone: "bad", icon: "✗" },
  runtime_error: { label: "Runtime Error", tone: "bad", icon: "✗" },
  compilation_error: { label: "Compilation Error", tone: "bad", icon: "✗" },
  time_limit_exceeded: { label: "Time Limit Exceeded", tone: "warn", icon: "⏱" },
  memory_limit_exceeded: { label: "Memory Limit Exceeded", tone: "warn", icon: "▲" },
  output_limit_exceeded: { label: "Output Limit Exceeded", tone: "warn", icon: "▲" },
  internal_error: { label: "Internal Error (not your fault)", tone: "neutral", icon: "!" },
};

// Tone is never shown by colour alone: every badge also has an icon and a text label.
export function verdictInfo(verdict) {
  return VERDICTS[verdict] ?? { label: verdict ?? "Unknown", tone: "neutral", icon: "?" };
}

export function statusText(status) {
  return { queued: "Queued, waiting for a judge…", running: "Judging your code…", finished: "Finished" }[status] ?? status;
}

export const PROBLEM_STATUS = {
  solved: { label: "Solved", tone: "good", icon: "✓" },
  attempted: { label: "Attempted", tone: "warn", icon: "•" },
  not_attempted: { label: "Not attempted", tone: "neutral", icon: "–" },
};

// FastAPI sends errors as a string, a list of strings, or a list of validation objects.
export function formatDetail(detail, fallback = "Something went wrong. Please try again.") {
  if (typeof detail === "string" && detail) return detail;
  if (Array.isArray(detail) && detail.length) {
    return detail
      .map((item) => {
        if (typeof item === "string") return item;
        if (item && item.msg) {
          const where = Array.isArray(item.loc) ? item.loc.filter((p) => p !== "body").join(".") : "";
          return where ? `${where}: ${item.msg}` : item.msg;
        }
        return null;
      })
      .filter(Boolean)
      .join("; ") || fallback;
  }
  return fallback;
}

export function saveStateText(state) {
  return { idle: "", saving: "Saving…", saved: "All changes saved", error: "Could not save, will retry" }[state] ?? "";
}
