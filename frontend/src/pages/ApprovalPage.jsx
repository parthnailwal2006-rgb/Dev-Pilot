import { useEffect, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { Check, Code2, X } from "lucide-react";
import toast from "react-hot-toast";
import Layout from "../components/Layout";
import DiffViewer, { MAX_DIFF_LINES } from "../components/DiffViewer";
import { apiRequest } from "../api/httpClient";

const STEP2_POLL_INTERVAL_MS = 1500;

export default function ApprovalPage() {
  const { runId } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const [runStatus, setRunStatus] = useState(null);
  const [approval, setApproval] = useState(null);
  const [branchName, setBranchName] = useState("");
  const [prTitle, setPrTitle] = useState("");
  const [comment, setComment] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [preparingStep2, setPreparingStep2] = useState(false);
  const [preparingWithDocs, setPreparingWithDocs] = useState(true);
  const [error, setError] = useState(null);
  const [confirmFullDiffReviewed, setConfirmFullDiffReviewed] = useState(false);

  const stageHint = searchParams.get("stage");
  const isDocConsentStage =
    !preparingStep2 &&
    (runStatus !== null ? runStatus === "awaiting_doc_consent" : stageHint === "confirm_pr");

  useEffect(() => {
    let active = true;
    (async () => {
      setRunStatus(null);
      setApproval(null);
      setBranchName("");
      setPrTitle("");
      setComment("");
      setPreparingStep2(false);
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
  }, [runId]);

  useEffect(() => {
    if (!preparingStep2) return undefined;
    let active = true;
    let inFlight = false;

    async function pollForStep2() {
      if (!active || inFlight) return;
      inFlight = true;
      try {
        const runData = await apiRequest(`/api/runs/${runId}`);
        if (!active || !runData) return;
        const status = runData.status;
        if (status === "awaiting_approval") {
          const data = await apiRequest(`/api/runs/${runId}/approval`);
          if (!active) return;
          setRunStatus("awaiting_approval");
          setApproval(data);
          setBranchName(data?.proposed_branch || "");
          setPrTitle(data?.proposed_pr_title || "");
          setComment("");
          setConfirmFullDiffReviewed(false);
          setPreparingStep2(false);
          setSearchParams({}, { replace: true });
          toast.success("Ready for final diff review!", { id: `step2-ready-${runId}` });
          return;
        }
        if (status === "failed" || status === "cancelled" || status === "completed") {
          setPreparingStep2(false);
          if (status === "failed") {
            toast.error("Failed while preparing the PR.", { id: `step2-fail-${runId}` });
          }
          navigate(`/runs/${runId}`);
        }
      } catch {
        // Transient polling error; keep waiting for next tick.
      } finally {
        inFlight = false;
      }
    }

    pollForStep2();
    const timer = setInterval(pollForStep2, STEP2_POLL_INTERVAL_MS);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [preparingStep2, runId, navigate, setSearchParams]);

  async function submitDecision(decision, includeDocs = true) {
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
          ? includeDocs
            ? "Generating documentation & preparing PR..."
            : "Preparing code-only PR (skipping docs)..."
          : "Skipping PR & finishing run..."
        : decision === "approve"
          ? "Approving & creating PR..."
          : "Rejecting proposed changes..."
    );
    try {
      const payload = isDocConsentStage
        ? {
            decision,
            stage: "confirm_pr",
            include_docs: includeDocs,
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

      if (isDocConsentStage && decision === "approve") {
        // Stay on this page and poll cleanly until Step 2 diff review is ready (no bounce-back).
        setPreparingWithDocs(includeDocs);
        setRunStatus("running");
        setPreparingStep2(true);
        toast.success(
          includeDocs
            ? "Generating docs... final review will appear here shortly."
            : "Skipping docs... final diff review will appear here shortly.",
          { id: toastId }
        );
        return;
      }

      toast.success(
        isDocConsentStage
          ? "PR skipped."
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
            Nothing is written to GitHub until you approve Step 2. DevPilot never pushes directly to <code>main</code>.
          </p>
        </div>

        {error && <div role="alert" className="alert-error">{error}</div>}

        {loading ? (
          <div className="card muted">Loading proposed changes...</div>
        ) : preparingStep2 ? (
          <div className="card stack">
            <div className="space-between">
              <strong>Preparing Step 2 of 2: Final Diff Review</strong>
              <span className="badge badge-hypothesis">running</span>
            </div>
            <p className="muted" style={{ margin: 0 }}>
              {preparingWithDocs
                ? "Generating documentation updates and validating the final patch against GitHub HEAD. Your final approval screen will open automatically right here..."
                : "Skipping documentation (0 doc LLM calls) and validating the code patch against GitHub HEAD. Your final approval screen will open automatically right here..."}
            </p>
          </div>
        ) : !approval ? (
          <div className="card muted">No pending approval found for this run.</div>
        ) : isDocConsentStage ? (
          <>
            <div className="card stack">
              <div className="space-between">
                <strong>Step 1 of 2: Choose PR Preparation</strong>
                <span className="badge badge-static">Status: {runStatus || "awaiting_doc_consent"}</span>
              </div>
              <p className="muted" style={{ margin: 0 }}>
                Your report and code fix are ready. Choose whether DevPilot should generate documentation
                updates (1 fast LLM call) before your final diff review, skip docs for a code-only PR,
                or finish without creating a PR.
              </p>
            </div>

            <div className="row" style={{ flexWrap: "wrap" }}>
              <button
                type="button"
                className="btn btn-success"
                disabled={submitting}
                onClick={() => submitDecision("approve", true)}
              >
                <Check size={16} />
                {submitting ? "Submitting..." : "Generate Docs & Prepare PR"}
              </button>
              <button
                type="button"
                className="btn btn-primary"
                disabled={submitting}
                onClick={() => submitDecision("approve", false)}
              >
                <Code2 size={16} />
                Code-Only PR (Skip Docs)
              </button>
              <button
                type="button"
                className="btn btn-danger"
                disabled={submitting}
                onClick={() => submitDecision("reject", false)}
              >
                <X size={16} />
                Skip PR &amp; Finish
              </button>
            </div>
          </>
        ) : (
          <>
            <div className="card stack">
              <div className="space-between">
                <strong>Step 2 of 2: Final Diff Review &amp; PR Approval</strong>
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
