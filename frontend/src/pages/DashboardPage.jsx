import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, Plus } from "lucide-react";
import toast from "react-hot-toast";
import Layout from "../components/Layout";
import { apiRequest, isSafeHttpUrl } from "../api/httpClient";

const RUN_BADGE = {
  completed: "badge badge-ok",
  failed: "badge badge-verified",
  cancelled: "badge badge-static",
  awaiting_approval: "badge badge-static",
  running: "badge badge-hypothesis",
  queued: "badge badge-hypothesis",
};

export default function DashboardPage() {
  const [runs, setRuns] = useState([]);
  const [runnerStatus, setRunnerStatus] = useState(undefined);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const [runsRes, runnerRes] = await Promise.allSettled([
          apiRequest("/api/runs"),
          apiRequest("/api/runner/status"),
        ]);
        if (!active) return;
        if (runsRes.status === "fulfilled") {
          const runsData = runsRes.value;
          setRuns(Array.isArray(runsData) ? runsData : runsData?.runs || []);
        } else {
          setError(runsRes.reason?.message || "Failed to load runs.");
          toast.error(runsRes.reason?.message || "Failed to load runs.", { id: "dashboard-load-error" });
        }
        if (runnerRes.status === "fulfilled") {
          setRunnerStatus(runnerRes.value?.status || "offline");
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, []);

  const pendingApprovals = runs.filter((r) => r.status === "awaiting_approval");

  return (
    <Layout runnerStatus={runnerStatus}>
      <div className="stack">
        <div className="space-between">
          <div>
            <h1 style={{ margin: 0 }}>Dashboard</h1>
            <p className="muted" style={{ margin: "4px 0 0" }}>
              Monitor your local Docker runner, active agent workflows, and pending approvals.
            </p>
          </div>
          <Link to="/runs/new">
            <button type="button" className="btn btn-primary">
              <Plus size={16} />
              New Engineering Task
            </button>
          </Link>
        </div>

        {error && <div className="alert-error">{error}</div>}

        {pendingApprovals.length > 0 && (
          <div className="card" style={{ borderColor: "var(--static)" }}>
            <div className="space-between">
              <div className="row">
                <AlertTriangle size={18} color="var(--static)" />
                <strong>{pendingApprovals.length} run(s) waiting for your approval before creating a PR.</strong>
              </div>
              <Link to={`/runs/${pendingApprovals[0].id}/approval`}>
                <button type="button" className="btn">Review Diff</button>
              </Link>
            </div>
          </div>
        )}

        <div className="card">
          <h2 style={{ marginTop: 0 }}>Recent Runs</h2>
          {loading ? (
            <p className="muted">Loading runs...</p>
          ) : runs.length === 0 ? (
            <p className="muted">
              No runs yet. <Link to="/repos">Connect &amp; index a repository</Link> or start a task.
            </p>
          ) : (
            <table className="table">
              <thead>
                <tr>
                  <th>Task</th>
                  <th>Status</th>
                  <th>PR</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((run) => {
                  const promptText = String(run.prompt || "");
                  return (
                  <tr key={run.id}>
                    <td>{promptText.length > 72 ? `${promptText.slice(0, 72)}...` : promptText}</td>
                    <td>
                      <span className={RUN_BADGE[run.status] || "badge badge-hypothesis"}>
                        {run.status}
                      </span>
                    </td>
                    <td>
                      {run.pr_url && isSafeHttpUrl(run.pr_url) ? (
                        <a href={run.pr_url} target="_blank" rel="noopener noreferrer">View PR</a>
                      ) : (
                        <span className="muted">—</span>
                      )}
                    </td>
                    <td>
                      <Link to={`/runs/${run.id}`}>Open</Link>
                    </td>
                  </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </Layout>
  );
}
