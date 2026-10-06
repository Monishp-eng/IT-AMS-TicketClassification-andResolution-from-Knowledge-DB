import { useAuth } from "./context/AuthContext.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import UserView from "./pages/UserView.jsx";
import AnalystView from "./pages/AnalystView.jsx";
import AdminView from "./pages/AdminView.jsx";
import { ROLE_LABELS } from "./constants";

const VIEWS = { user: UserView, analyst: AnalystView, admin: AdminView };

export default function App() {
  const { user, restoring, logout } = useAuth();

  if (restoring) return <div className="page-center muted">Loading…</div>;
  if (!user) return <LoginPage />;

  // The role comes from the token — there is no role switcher.
  const View = VIEWS[user.role];

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true" />
          Service Desk
        </div>
        <div className="topbar-user">
          <span className="user-name">{user.full_name}</span>
          <span className="user-role">{ROLE_LABELS[user.role] ?? user.role}</span>
          <button type="button" className="btn btn-secondary btn-sm" onClick={logout}>
            Sign out
          </button>
        </div>
      </header>
      <main className="app-main">
        {View ? <View /> : <div className="panel">Unknown role: {user.role}</div>}
      </main>
    </div>
  );
}
