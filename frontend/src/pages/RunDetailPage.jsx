import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { StopCircle } from "lucide-react";
import toast from "react-hot-toast";
import Layout from "../components/Layout";
import AgentTimeline from "../components/AgentTimeline";
import LogViewer from "../components/LogViewer";
import { useRunnerStatus } from "../context/RunnerStatusContext";
import { apiRequest, isSafeHttpUrl } from "../api/httpClient";

const MAX_LOG_LINES = 1000;

export default function RunDetailPage() {
  const { runId } = useParams();
  const { subscribe, wsConnected } = useRunnerStatus();
  const [run, setRun] = useState(null);
  const [logState, setLogState] = useState({ lines: [], truncatedCount: 0 });
  const [loading, setLoading] = useState(true);
  const [cancelling, setCancelling] = useState(false);
  const [error, setError] = useState(null);
  const reqIdRef = useRef(0);
  const logSeqRef = useRef(0);

  const loadRun = useCallback(async () => {
    const reqId = ++reqIdRef.current;
    try {
      const data = await apiRequest(`/api/runs/${runId}`);
      if (reqId !== reqIdRef.current) return;
      setRun(data);
      setError(null);
    } catch (err) {
      if (reqId !== reqIdRef.current) return;
      setError(err.message);
      toast.error(err.message, { id: `run-load-error-${runId}` });
    } finally {
      if (reqId === reqIdRef.current) setLoading(false);
    }
  }, [runId]);

  useEffect(() => {
    const reqId = ++reqIdRef.current;
    (async () => {
      setRun(null);
      setLogState({ lines: [], truncatedCount: 0 });
      setLoading(true);
      setError(null);
      try {
        const data = await apiRequest(`/api/runs/${runId}`);
        if (reqId === reqIdRef.current) {
          setRun(data);
          setError(null);
        }
      } catch (err) {
        if (reqId === reqIdRef.current) {
          setError(err.message);
          toast.error(err.message, { id: `run-load-error-${runId}` });
        }
      } finally {
        if (reqId === reqIdRef.current) setLoading(false);
      }
    })();
    return () => { reqIdRef.current += 1; };
  }, [runId]);

  useEffect(() => {
    return subscribe((msg) => {
      if (msg.type === "job.log" && msg.run_id === runId) {
        const entry = { ...msg, _seq: ++logSeqRef.current };
        setLogState((prev) => {
          if (prev.lines.length >= MAX_LOG_LINES) {
            return {
              lines: [...prev.lines.slice(-(MAX_LOG_LINES - 1)), entry],
              truncatedCount: prev.truncatedCount + 1,
            };
          }
          return { lines: [...prev.lines, entry], truncatedCount: prev.truncatedCount };
        });
      }
      if (
        (msg.type === "run.node_update" ||
          msg.type === "run.approval_required" ||
          msg.type === "run.completed") &&
        msg.run_id === runId
      ) {
        if (msg.type === "run.approval_required") {
          toast(
            msg.stage === "confirm_pr"
              ? "Confirmation required before generating docs and preparing PR."
              : "Human approval required before creating PR.",
            {
              icon: "⚠️",
              id: `approval-required-${runId}`,
            }
          );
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

  const canCancel = run && ["queued", "running", "awaiting_doc_consent", "awaiting_approval"].includes(run.status);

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
            {run?.status === "awaiting_doc_consent" && (
              <Link to={`/runs/${runId}/approval?stage=confirm_pr`}>
                <button type="button" className="btn btn-primary">Confirm Docs &amp; PR</button>
              </Link>
            )}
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
                {run.pr_url && isSafeHttpUrl(run.pr_url) && (
                  <a href={run.pr_url} target="_blank" rel="noopener noreferrer">Open Pull Request</a>
                )}
              </div>
              <p className="muted" style={{ marginBottom: 0 }}>{run.prompt}</p>
            </div>
            <AgentTimeline stepStatuses={run.step_statuses || {}} />
            <LogViewer logs={logState.lines} wsConnected={wsConnected} truncatedCount={logState.truncatedCount} />
          </>
        )}
      </div>
    </Layout>
  );
}
