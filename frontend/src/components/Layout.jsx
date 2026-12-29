import { Link, useNavigate } from "react-router-dom";
import { AlertTriangle, LogOut, RefreshCw, ShieldCheck } from "lucide-react";
import toast from "react-hot-toast";
import { getLoginUrl } from "../api/httpClient";
import { useAuth } from "../context/AuthContext";
import { useRunnerStatus } from "../context/RunnerStatusContext";
import RunnerStatusBadge from "./RunnerStatusBadge";

export default function Layout({ runnerStatus: propStatus, children }) {
  const { user, logout, githubAuthExpired } = useAuth();
  const { runnerStatus: liveStatus } = useRunnerStatus();
  const effectiveStatus = propStatus ?? liveStatus;
  const navigate = useNavigate();

  async function handleLogout() {
    try {
      await logout();
      toast.success("Signed out successfully");
    } catch {
      toast.error("Session cleared locally");
    }
    navigate("/login", { replace: true });
  }

  return (
    <div>
      <header className="topbar space-between">
        <div className="row">
          <Link to="/" className="row" style={{ color: "var(--text)", fontWeight: 700, textDecoration: "none" }}>
            <ShieldCheck size={20} color="var(--primary)" />
            DevPilot AI
          </Link>
          <nav className="row" style={{ marginLeft: 16 }}>
            <Link to="/">Dashboard</Link>
            <Link to="/repos">Repositories</Link>
            <Link to="/runs/new">New Task</Link>
          </nav>
        </div>

        <div className="row">
          <RunnerStatusBadge status={effectiveStatus} />
          {user && <span className="muted">@{user.github_login}</span>}
          <button type="button" className="btn" onClick={handleLogout}>
            <LogOut size={16} />
            Logout
          </button>
        </div>
      </header>
      <main className="container">
        {githubAuthExpired && (
          <div
            role="alert"
            className="alert-error space-between"
            style={{ marginBottom: 16, gap: 12, flexWrap: "wrap", alignItems: "center" }}
          >
            <span className="row" style={{ gap: 8 }}>
              <AlertTriangle size={18} />
              <span>
                Your GitHub token has expired or been revoked. You can still view past runs,
                but reconnect GitHub to load repositories or start new tasks.
              </span>
            </span>
            <a href={getLoginUrl()} className="btn btn-primary" style={{ textDecoration: "none" }}>
              <RefreshCw size={15} />
              Reconnect GitHub
            </a>
          </div>
        )}
        {children}
      </main>
    </div>
  );
}
