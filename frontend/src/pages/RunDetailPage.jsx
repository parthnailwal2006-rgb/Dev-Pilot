import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { StopCircle } from "lucide-react";
import toast from "react-hot-toast";
import Layout from "../components/Layout";
import AgentTimeline from "../components/AgentTimeline";
import LogViewer from "../components/LogViewer";
import { useRunnerStatus } from "../context/RunnerStatusContext";
import { apiRequest, isSafeHttpUrl } from "../api/httpClient";

const MAX_LOG_LINES = 1000;
const LOG_FLUSH_INTERVAL_MS = 100;

export default function RunDetailPage() {
  const { runId } = useParams();
  const navigate = useNavigate();
  const { subscribe, wsConnected } = useRunnerStatus();
  const [run, setRun] = useState(null);
  const [logState, setLogState] = useState({ lines: [], truncatedCount: 0 });
  const [loading, setLoading] = useState(true);
  const [cancelling, setCancelling] = useState(false);
  const [error, setError] = useState(null);
  const reqIdRef = useRef(0);
  const logSeqRef = useRef(0);
  const logBufferRef = useRef([]);
  const logFlushTimerRef = useRef(null);
  const redirectTimerRef = useRef(null);
  const repoIdRef = useRef(null);

  const flushLogBuffer = useCallback(() => {
    logFlushTimerRef.current = null;
    const pending = logBufferRef.current;
    if (!pending.length) return;
    logBufferRef.current = [];
    setLogState((prev) => {
      const combined = prev.lines.concat(pending);
      if (combined.length > MAX_LOG_LINES) {
        const overflow = combined.length - MAX_LOG_LINES;
        return {
          lines: combined.slice(overflow),
          truncatedCount: prev.truncatedCount + overflow,
        };
      }
      return { lines: combined, truncatedCount: prev.truncatedCount };
    });
  }, []);

  const loadRun = useCallback(async () => {
    const reqId = ++reqIdRef.current;
    try {
      const data = await apiRequest(`/api/runs/${runId}`);
      if (reqId !== reqIdRef.current) return null;
      setRun(data);
      if (data?.repo_id) repoIdRef.current = data.repo_id;
      if (Array.isArray(data?.job_logs) && data.job_logs.length > 0) {
        setLogState((prev) =>
          prev.lines.length > 0
            ? prev
            : { lines: data.job_logs.map((entry) => ({ ...entry, _seq: ++logSeqRef.current })), truncatedCount: 0 }
        );
      }
      setError(null);
      return data;
    } catch (err) {
      if (reqId !== reqIdRef.current) return null;
      setError(err.message);
      toast.error(err.message, { id: `run-load-error-${runId}` });
      return null;
    } finally {
      if (reqId === reqIdRef.current) setLoading(false);
    }
  }, [runId]);

  useEffect(() => {
    const reqId = ++reqIdRef.current;
    logBufferRef.current = [];
    if (logFlushTimerRef.current !== null) {
      clearTimeout(logFlushTimerRef.current);
      logFlushTimerRef.current = null;
    }
    (async () => {
      setRun(null);
      setLogState({ lines: [], truncatedCount: 0 });
      setLoading(true);
      setError(null);
      try {
        const data = await apiRequest(`/api/runs/${runId}`);
        if (reqId === reqIdRef.current) {
          setRun(data);
          repoIdRef.current = data?.repo_id || null;
          if (Array.isArray(data?.job_logs) && data.job_logs.length > 0) {
            setLogState({
              lines: data.job_logs.map((entry) => ({ ...entry, _seq: ++logSeqRef.current })),
              truncatedCount: 0,
            });
          }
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
    return () => {
      reqIdRef.current += 1;
      if (logFlushTimerRef.current !== null) {
        clearTimeout(logFlushTimerRef.current);
        logFlushTimerRef.current = null;
      }
      if (redirectTimerRef.current !== null) {
        clearTimeout(redirectTimerRef.current);
        redirectTimerRef.current = null;
      }
      logBufferRef.current = [];
    };
  }, [runId]);

  useEffect(() => {
    return subscribe((msg) => {
      if (msg.type === "job.log" && msg.run_id === runId) {
        logBufferRef.current.push({ ...msg, _seq: ++logSeqRef.current });
        if (logFlushTimerRef.current === null) {
          logFlushTimerRef.current = setTimeout(flushLogBuffer, LOG_FLUSH_INTERVAL_MS);
        }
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
          if (msg.status === "failed") {
            toast.error("Analysis run failed.", {
              id: `run-completed-${runId}`,
            });
          } else if (msg.status === "cancelled") {
            toast("Analysis run cancelled.", {
              icon: "⚠️",
              id: `run-completed-${runId}`,
            });
          } else {
            toast.success("Analysis run completed!", {
              id: `run-completed-${runId}`,
            });
            loadRun().then((data) => {
              const targetRepoId = data?.repo_id || repoIdRef.current;
              // Only redirect back to New Task after a PR was actually created.
              // Otherwise keep the user on Run Details so they can inspect findings/limitations.
              if (data?.pr_url && targetRepoId) {
                if (redirectTimerRef.current !== null) {
                  clearTimeout(redirectTimerRef.current);
                }
                redirectTimerRef.current = setTimeout(() => {
                  navigate(`/runs/new?repoId=${encodeURIComponent(targetRepoId)}`, {
                    state: { lastPrUrl: data.pr_url, lastRunId: runId },
                  });
                }, 1500);
              }
            });
            return;
          }
        }
        loadRun();
      }
    });
  }, [subscribe, runId, loadRun, flushLogBuffer, navigate]);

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

        {(run?.status === "awaiting_doc_consent" || run?.status === "awaiting_approval") && (
          <div
            role="alert"
            className="card space-between"
            style={{
              borderColor: "#f59e0b",
              background: "rgba(245, 158, 11, 0.12)",
              gap: 12,
              flexWrap: "wrap",
            }}
          >
            <div>
              <strong>
                {run.status === "awaiting_doc_consent"
                  ? "Action Required: Confirm Docs & Pull Request"
                  : "Action Required: Review & Approve Pull Request"}
              </strong>
              <p className="muted" style={{ margin: "4px 0 0" }}>
                {run.status === "awaiting_doc_consent"
                  ? "Analysis and code fixes are ready. Choose whether DevPilot should generate docs and prepare a PR."
                  : "Your proposed patch is ready. Review the diff and approve before anything is pushed to GitHub."}
              </p>
            </div>
            <Link
              to={
                run.status === "awaiting_doc_consent"
                  ? `/runs/${runId}/approval?stage=confirm_pr`
                  : `/runs/${runId}/approval`
              }
            >
              <button type="button" className="btn btn-primary">
                {run.status === "awaiting_doc_consent" ? "Confirm Docs & PR" : "Review & Approve PR"}
              </button>
            </Link>
          </div>
        )}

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
