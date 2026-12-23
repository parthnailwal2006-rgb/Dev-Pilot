import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { StopCircle } from "lucide-react";
import toast from "react-hot-toast";
import Layout from "../components/Layout";
import AgentTimeline from "../components/AgentTimeline";
import LogViewer from "../components/LogViewer";
import { useRunnerStatus } from "../context/RunnerStatusContext";
import { apiRequest } from "../api/httpClient";

const MAX_LOG_LINES = 1000;

export default function RunDetailPage() {
  const { runId } = useParams();
  const { subscribe, wsConnected } = useRunnerStatus();
  const [run, setRun] = useState(null);
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [cancelling, setCancelling] = useState(false);
  const [error, setError] = useState(null);

  const loadRun = useCallback(async () => {
    try {
      const data = await apiRequest(`/api/runs/${runId}`);
      setRun(data);
      setError(null);
    } catch (err) {
      setError(err.message);
      toast.error(err.message, { id: `run-load-error-${runId}` });
    } finally {
      setLoading(false);
    }
  }, [runId]);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const data = await apiRequest(`/api/runs/${runId}`);
        if (active) {
          setRun(data);
          setError(null);
        }
      } catch (err) {
        if (active) {
          setError(err.message);
          toast.error(err.message, { id: `run-load-error-${runId}` });
        }
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => { active = false; };
  }, [runId]);

  useEffect(() => {
    return subscribe((msg) => {
      if (msg.type === "job.log" && msg.run_id === runId) {
        setLogs((prev) => [...prev.slice(-(MAX_LOG_LINES - 1)), msg]);
      }
      if (
        (msg.type === "run.node_update" ||
          msg.type === "run.approval_required" ||
          msg.type === "run.completed") &&
        msg.run_id === runId
      ) {
        if (msg.type === "run.approval_required") {
          toast("Human approval required before creating PR.", {
            icon: "⚠️",
            id: `approval-required-${runId}`,
          });
        } else if (msg.type === "run.completed") {
          toast.success("Analysis run completed!", {
            id: `run-completed-${runId}`,
          });
        }
        loadRun();
      }
    });
  }, [subscribe, runId, loadRun]);

  async function handleCancel() {
    setCancelling(true);
    setError(null);
    const toastId = toast.loading("Cancelling run...");
    try {
      await apiRequest(`/api/runs/${runId}/cancel`, { method: "POST" });
      await loadRun();
      toast.success("Run cancelled.", { id: toastId });
    } catch (err) {
      setError(err.message);
      toast.error(err.message, { id: toastId });
    } finally {
      setCancelling(false);
    }
  }

  const canCancel = run && ["queued", "running", "awaiting_approval"].includes(run.status);

  return (
    <Layout>
      <div className="stack">
        <div className="space-between">
          <div>
            <h1 style={{ margin: 0 }}>Run Details</h1>
            <p className="muted" style={{ margin: "4px 0 0" }}>Run ID: {runId}</p>
          </div>
          <div className="row">
            <Link to={`/runs/${runId}/review`}>
              <button type="button" className="btn">View Report</button>
            </Link>
            {run?.status === "awaiting_approval" && (
              <Link to={`/runs/${runId}/approval`}>
                <button type="button" className="btn btn-primary">Review &amp; Approve PR</button>
              </Link>
            )}
            {canCancel && (
              <button type="button" className="btn btn-danger" disabled={cancelling} onClick={handleCancel}>
                <StopCircle size={16} />
                {cancelling ? "Cancelling..." : "Cancel Run"}
              </button>
            )}
          </div>
        </div>

        {error && <div className="alert-error">{error}</div>}

        {loading ? (
          <div className="card muted">Loading run status...</div>
        ) : !run ? (
          <div className="card muted">Run not found.</div>
        ) : (
          <>
            <div className="card">
              <div className="space-between">
                <strong>Status: {run.status}</strong>
                {run.pr_url && (
                  <a href={run.pr_url} target="_blank" rel="noreferrer">Open Pull Request</a>
                )}
              </div>
              <p className="muted" style={{ marginBottom: 0 }}>{run.prompt}</p>
            </div>
            <AgentTimeline stepStatuses={run.step_statuses || {}} />
            <LogViewer logs={logs} wsConnected={wsConnected} />
          </>
        )}
      </div>
    </Layout>
  );
}
