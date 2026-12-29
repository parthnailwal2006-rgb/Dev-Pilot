import { useEffect, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { Check, X } from "lucide-react";
import toast from "react-hot-toast";
import Layout from "../components/Layout";
import DiffViewer, { MAX_DIFF_LINES } from "../components/DiffViewer";
import { apiRequest } from "../api/httpClient";

export default function ApprovalPage() {
  const { runId } = useParams();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const [runStatus, setRunStatus] = useState(null);
  const [approval, setApproval] = useState(null);
  const [branchName, setBranchName] = useState("");
  const [prTitle, setPrTitle] = useState("");
  const [comment, setComment] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);
  const [confirmFullDiffReviewed, setConfirmFullDiffReviewed] = useState(false);

  const stageHint = searchParams.get("stage");
  const isDocConsentStage =
    runStatus !== null ? runStatus === "awaiting_doc_consent" : stageHint === "confirm_pr";

  useEffect(() => {
    let active = true;
    (async () => {
      setRunStatus(null);
      setApproval(null);
      setBranchName("");
      setPrTitle("");
      setComment("");
      setConfirmFullDiffReviewed(false);
      setLoading(true);
      setError(null);
      try {
        const runData = await apiRequest(`/api/runs/${runId}`);
        if (!active) return;
        setRunStatus(runData?.status || null);
        if (runData?.status === "awaiting_doc_consent") {
          setApproval({ approval_status: "pending", diffs: "" });
          return;
        }
        const data = await apiRequest(`/api/runs/${runId}/approval`);
        if (!active) return;
        setApproval(data);
        setBranchName(data?.proposed_branch || "");
        setPrTitle(data?.proposed_pr_title || "");
      } catch (err) {
        if (active) {
          setError(err.message);
          toast.error(err.message, { id: `approval-load-error-${runId}` });
        }
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => { active = false; };
  }, [runId, stageHint]);

  async function submitDecision(decision) {
    if (!approval) return;
    setError(null);
    if (!isDocConsentStage && decision === "approve" && (!branchName.trim() || !prTitle.trim())) {
      const msg = "Branch name and PR title are required before approving.";
      setError(msg);
      toast.error(msg);
      return;
    }
    setSubmitting(true);
    const toastId = toast.loading(
      isDocConsentStage
        ? decision === "approve"
          ? "Confirming documentation & PR preparation..."
          : "Skipping documentation & finishing run..."
        : decision === "approve"
          ? "Approving & creating PR..."
          : "Rejecting proposed changes..."
    );
    try {
      const payload = isDocConsentStage
        ? {
            decision,
            stage: "confirm_pr",
            comment: comment.trim() || undefined,
          }
        : {
            decision,
            stage: "pr_approval",
            branch_name: branchName.trim(),
            pr_title: prTitle.trim(),
            comment: comment.trim() || undefined,
          };
      await apiRequest(`/api/runs/${runId}/approval`, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      toast.success(
        isDocConsentStage
          ? decision === "approve"
            ? "Confirmed! Generating docs and preparing PR."
            : "Docs and PR skipped."
          : decision === "approve"
            ? "Approved! Resuming workflow to create PR."
            : "Changes rejected.",
        { id: toastId }
      );
      navigate(`/runs/${runId}`);
    } catch (err) {
      setError(err.message);
      toast.error(err.message, { id: toastId });
    } finally {
      setSubmitting(false);
    }
  }

  const alreadyDecided = approval && approval.approval_status && approval.approval_status !== "pending";
  const isDiffTruncated =
    typeof approval?.diffs === "string" && approval.diffs.split("\n").length > MAX_DIFF_LINES;
  const approveBlocked = submitting || (isDiffTruncated && !confirmFullDiffReviewed);

  return (
    <Layout>
      <div className="stack">
        <div>
          <h1 style={{ margin: 0 }}>Human Approval Gate</h1>
          <p className="muted" style={{ margin: "4px 0 0" }}>
            Nothing is written to GitHub until you click Approve. DevPilot never pushes directly to <code>main</code>.
          </p>
        </div>

        {error && <div role="alert" className="alert-error">{error}</div>}

        {loading ? (
          <div className="card muted">Loading proposed changes...</div>
        ) : !approval ? (
          <div className="card muted">No pending approval found for this run.</div>
        ) : isDocConsentStage ? (
          <>
            <div className="card stack">
              <div className="space-between">
                <strong>Step 1 of 2: Documentation &amp; PR Confirmation</strong>
                <span className="badge badge-static">Status: {runStatus || "awaiting_doc_consent"}</span>
              </div>
              <p className="muted" style={{ margin: 0 }}>
                Your report and code fix are ready. Confirm whether DevPilot should generate documentation
                updates and prepare a Pull Request for your final review.
              </p>
              <label>
                <strong>Comment (optional)</strong>
                <textarea
                  className="textarea"
                  rows={2}
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                  disabled={submitting}
                />
              </label>
            </div>

            <div className="row">
              <button
                type="button"
                className="btn btn-success"
                disabled={submitting}
                onClick={() => submitDecision("approve")}
              >
                <Check size={16} />
                {submitting ? "Submitting..." : "Generate Docs & Prepare PR"}
              </button>
              <button
                type="button"
                className="btn btn-danger"
                disabled={submitting}
                onClick={() => submitDecision("reject")}
              >
                <X size={16} />
                Skip Docs &amp; Finish
              </button>
            </div>
          </>
        ) : (
          <>
            <div className="card stack">
              <div className="space-between">
                <strong>Proposed Branch &amp; PR Metadata</strong>
                <span className="badge badge-static">Status: {approval.approval_status}</span>
              </div>
              <label>
                <strong>Branch Name</strong>
                <input
                  className="input"
                  value={branchName}
                  onChange={(e) => setBranchName(e.target.value)}
                  disabled={submitting || alreadyDecided}
                />
              </label>
              <label>
                <strong>PR Title</strong>
                <input
                  className="input"
                  value={prTitle}
                  onChange={(e) => setPrTitle(e.target.value)}
                  disabled={submitting || alreadyDecided}
                />
              </label>
              <label>
                <strong>Comment (optional)</strong>
                <textarea
                  className="textarea"
                  rows={2}
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                  disabled={submitting || alreadyDecided}
                />
              </label>
            </div>

            <div className="stack" style={{ gap: 8 }}>
              <h3 style={{ margin: 0 }}>Proposed Unified Diff</h3>
              <DiffViewer diff={approval.diffs} />
            </div>

            {!alreadyDecided && (
              <div className="stack" style={{ gap: 10 }}>
                {isDiffTruncated && (
                  <label className="row" style={{ gap: 8, cursor: "pointer" }}>
                    <input
                      type="checkbox"
                      checked={confirmFullDiffReviewed}
                      onChange={(e) => setConfirmFullDiffReviewed(e.target.checked)}
                      disabled={submitting}
                    />
                    <span className="muted" style={{ fontSize: 13 }}>
                      I have downloaded and reviewed the full diff (more than {MAX_DIFF_LINES} lines).
                    </span>
                  </label>
                )}
                <div className="row">
                  <button
                    type="button"
                    className="btn btn-success"
                    disabled={approveBlocked}
                    onClick={() => submitDecision("approve")}
                  >
                    <Check size={16} />
                    {submitting ? "Submitting..." : "Approve & Create PR"}
                  </button>
                  <button
                    type="button"
                    className="btn btn-danger"
                    disabled={submitting}
                    onClick={() => submitDecision("reject")}
                  >
                    <X size={16} />
                    Reject
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </Layout>
  );
}
