import { formatDetail } from "./format";

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

const BASE = "/api";

async function request(path, { method = "GET", body, keepalive = false } = {}) {
  const response = await fetch(BASE + path, {
    method,
    headers: body !== undefined ? { "Content-Type": "application/json" } : undefined,
    body: body !== undefined ? JSON.stringify(body) : undefined,
    credentials: "same-origin",
    keepalive,
  });
  let data = null;
  try {
    data = await response.json();
  } catch {
    /* empty or non-JSON body */
  }
  if (!response.ok) {
    if (response.status === 401 && !path.startsWith("/auth/")) {
      window.dispatchEvent(new Event("auth:expired")); // session ended: send the user to the login page
    }
    throw new ApiError(response.status, formatDetail(data?.detail));
  }
  return data;
}

export const api = {
  me: () => request("/auth/me"),
  login: (email, password) => request("/auth/login", { method: "POST", body: { email, password } }),
  register: (full_name, email, password) =>
    request("/auth/register", { method: "POST", body: { full_name, email, password } }),
  logout: () => request("/auth/logout", { method: "POST" }),

  problems: () => request("/problems"),
  problem: (id) => request(`/problems/${id}`),
  problemStatus: () => request("/my/problem-status"),

  run: (id, payload) => request(`/problems/${id}/run`, { method: "POST", body: payload }),
  submit: (id, payload) => request(`/problems/${id}/submissions`, { method: "POST", body: payload }),
  submission: (id) => request(`/submissions/${id}`),
  submissions: (problemId) => request(`/submissions?problem_id=${problemId}`),

  getDraft: (id, language) => request(`/problems/${id}/draft/${language}`),
  saveDraft: (id, language, code) =>
    request(`/problems/${id}/draft/${language}`, { method: "PUT", body: { code }, keepalive: true }),
};
