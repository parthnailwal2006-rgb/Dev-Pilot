import { Link, useNavigate } from "react-router-dom";
import { LogOut, ShieldCheck } from "lucide-react";
import toast from "react-hot-toast";
import { useAuth } from "../context/AuthContext";
import { useRunnerStatus } from "../context/RunnerStatusContext";
import RunnerStatusBadge from "./RunnerStatusBadge";

export default function Layout({ runnerStatus: propStatus, children }) {
  const { user, logout } = useAuth();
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
      <main className="container">{children}</main>
    </div>
  );
}
