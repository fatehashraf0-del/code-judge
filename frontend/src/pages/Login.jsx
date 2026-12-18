import { useState } from "react";
import { Navigate } from "react-router-dom";
import { ApiError } from "../api";
import { useAuth } from "../auth";

export default function Login() {
  const { user, login, register } = useAuth();
  const [mode, setMode] = useState("login");
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to="/problems" replace />;

  const set = (field) => (e) => setForm({ ...form, [field]: e.target.value });

  async function onSubmit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      if (mode === "login") await login(form.email, form.password);
      else await register(form.name, form.email, form.password);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not reach the server. Is it running?");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-page">
      <form className="card auth-card" onSubmit={onSubmit}>
        <h1>Code Judge</h1>
        <div className="tabs" role="tablist" aria-label="Login or register">
          <button type="button" role="tab" aria-selected={mode === "login"}
                  className={mode === "login" ? "tab active" : "tab"} onClick={() => setMode("login")}>Log in</button>
          <button type="button" role="tab" aria-selected={mode === "register"}
                  className={mode === "register" ? "tab active" : "tab"} onClick={() => setMode("register")}>Create account</button>
        </div>
        {mode === "register" && (
          <label>Full name
            <input value={form.name} onChange={set("name")} required maxLength={100} autoComplete="name" />
          </label>
        )}
        <label>Email
          <input type="email" value={form.email} onChange={set("email")} required autoComplete="email" />
        </label>
        <label>Password
          <input type="password" value={form.password} onChange={set("password")} required
                 minLength={mode === "register" ? 8 : undefined}
                 autoComplete={mode === "login" ? "current-password" : "new-password"} />
        </label>
        {mode === "register" && <p className="muted small">At least 8 characters.</p>}
        {error && <p className="error" role="alert">{error}</p>}
        <button className="primary" disabled={busy}>{busy ? "Please wait…" : mode === "login" ? "Log in" : "Create account"}</button>
      </form>
    </main>
  );
}
