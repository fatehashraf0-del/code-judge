import { Link, Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import Login from "./pages/Login";
import Problems from "./pages/Problems";
import Solve from "./pages/Solve";

function Protected({ children }) {
  const { user, loading } = useAuth();
  if (loading) return <p className="muted pad" role="status">Loading…</p>;
  if (!user) return <Navigate to="/login" replace />;
  return children;
}

function Header() {
  const { user, logout } = useAuth();
  if (!user) return null;
  return (
    <header className="topbar">
      <Link to="/problems" className="brand">Code Judge</Link>
      <span className="spacer" />
      <span className="muted">{user.full_name} ({user.role})</span>
      <button onClick={logout}>Log out</button>
    </header>
  );
}

export default function App() {
  return (
    <>
      <a className="skip-link" href="#main">Skip to content</a>
      <Header />
      <div id="main">
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/problems" element={<Protected><Problems /></Protected>} />
          <Route path="/problems/:id" element={<Protected><Solve /></Protected>} />
          <Route path="*" element={<Navigate to="/problems" replace />} />
        </Routes>
      </div>
    </>
  );
}
