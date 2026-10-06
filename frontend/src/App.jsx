import { useAuth } from "./context/AuthContext.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import UserView from "./pages/UserView.jsx";
import AnalystView from "./pages/AnalystView.jsx";
import AdminView from "./pages/AdminView.jsx";

const VIEWS = { user: UserView, analyst: AnalystView, admin: AdminView };

export default function App() {
  const { user, restoring, logout } = useAuth();

  if (restoring) return <div className="center muted">Restoring session…</div>;
  if (!user) return <LoginPage />;

  // The role comes from the token — there is no role switcher.
  const View = VIEWS[user.role];

  return (
    <div className="app">
      <header className="app-header">
        <h1>Ticket Resolution Assistant</h1>
        <div className="header-user">
          <span>{user.full_name}</span>
          <span className={`role-badge role-${user.role}`}>{user.role}</span>
          <button className="btn btn-ghost" onClick={logout}>
            Logout
          </button>
        </div>
      </header>
      <main className="app-main">
        {View ? <View /> : <div className="card">Unknown role: {user.role}</div>}
      </main>
    </div>
  );
}
