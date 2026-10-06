import { useState } from "react";
import { useAuth } from "../context/AuthContext.jsx";
import { errorMessage } from "../api/client";

const DEMO_ACCOUNTS = [
  { username: "user1", password: "user123", role: "user" },
  { username: "tester1", password: "tester123", role: "user" },
  { username: "analyst1", password: "analyst123", role: "analyst" },
  { username: "admin1", password: "admin123", role: "admin" },
];

export default function LoginPage() {
  const { login } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await login(username, password);
    } catch (err) {
      setError(
        err?.response?.status === 401 ? "Incorrect username or password" : errorMessage(err)
      );
    } finally {
      setLoading(false);
    }
  }

  function fill(account) {
    setUsername(account.username);
    setPassword(account.password);
    setError("");
  }

  return (
    <div className="login-page">
      <form className="card login-card" onSubmit={handleSubmit}>
        <h1>Ticket Resolution Assistant</h1>
        <p className="muted">Sign in to raise or resolve IT tickets.</p>

        <label className="field">
          <span>Username</span>
          <input
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            autoComplete="username"
            required
            autoFocus
          />
        </label>
        <label className="field">
          <span>Password</span>
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
            required
          />
        </label>

        {error && <div className="alert alert-error">{error}</div>}

        <button className="btn btn-primary btn-block" disabled={loading}>
          {loading ? "Signing in…" : "Sign in"}
        </button>

        <div className="demo-hint">
          <strong>Demo accounts</strong> <span className="muted">(click to fill)</span>
          <ul>
            {DEMO_ACCOUNTS.map((a) => (
              <li key={a.username}>
                <button type="button" className="link" onClick={() => fill(a)}>
                  {a.username} / {a.password}
                </button>
                <span className={`role-badge role-${a.role}`}>{a.role}</span>
              </li>
            ))}
          </ul>
        </div>
      </form>
    </div>
  );
}
