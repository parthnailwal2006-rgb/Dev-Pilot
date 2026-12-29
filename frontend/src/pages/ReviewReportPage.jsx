import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import toast from "react-hot-toast";
import Layout from "../components/Layout";
import FindingCard from "../components/FindingCard";
import { apiRequest } from "../api/httpClient";

const SEVERITY_ORDER = { critical: 0, high: 1, medium: 2, low: 3, info: 4 };

function sortFindingsBySeverity(list) {
  return [...list].sort(
    (a, b) =>
      (SEVERITY_ORDER[(a?.severity || "info").toLowerCase()] ?? 5) -
      (SEVERITY_ORDER[(b?.severity || "info").toLowerCase()] ?? 5)
  );
}

export default function ReviewReportPage() {
  const { runId } = useParams();
  const [report, setReport] = useState(null);
  const [runStatus, setRunStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    (async () => {
      setReport(null);
      setRunStatus(null);
      setLoading(true);
      setError(null);
      try {
        const [data, runData] = await Promise.all([
          apiRequest(`/api/runs/${runId}/report`),
          apiRequest(`/api/runs/${runId}`).catch(() => null),
        ]);
        if (active) {
          setReport(data);
          setRunStatus(runData?.status || null);
        }
      } catch (err) {
        if (active) {
          setError(err.message);
          toast.error(err.message, { id: `report-load-error-${runId}` });
        }
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => { active = false; };
  }, [runId]);

  const verified = Array.isArray(report?.verified_failures) ? report.verified_failures : [];
  const staticItems = Array.isArray(report?.static_findings) ? report.static_findings : [];
  const llmItems = Array.isArray(report?.llm_hypotheses) ? report.llm_hypotheses : [];
  const allFindings = sortFindingsBySeverity([...verified, ...staticItems, ...llmItems]);
  const testSum = report?.test_summary || {};
  const concolicSum = report?.concolic_summary || {};
  const limitations = Array.isArray(report?.execution_limitations) ? report.execution_limitations : [];
  const risks = Array.isArray(report?.remaining_risks) ? report.remaining_risks : [];
  const needsApproval = runStatus === "awaiting_doc_consent" || runStatus === "awaiting_approval";

  return (
    <Layout>
      <div className="stack">
        <div className="space-between" style={{ flexWrap: "wrap", gap: 8 }}>
          <div>
            <h1 style={{ margin: 0 }}>Errors Found &amp; Proposed Fixes</h1>
            <p className="muted" style={{ margin: "4px 0 0" }}>
              Review the issues found and their suggested fixes.
            </p>
          </div>
          <div className="row">
            {needsApproval && (
              <Link
                to={
                  runStatus === "awaiting_doc_consent"
                    ? `/runs/${runId}/approval?stage=confirm_pr`
                    : `/runs/${runId}/approval`
                }
              >
                <button type="button" className="btn btn-primary">
                  {runStatus === "awaiting_doc_consent" ? "Confirm Docs & PR" : "Review & Approve PR"}
                </button>
              </Link>
            )}
            <Link to={`/runs/${runId}`}>
              <button type="button" className="btn">Back to Run</button>
            </Link>
          </div>
        </div>

        {error && <div className="alert-error">{error}</div>}

        {loading ? (
          <div className="card muted">Loading report...</div>
        ) : !report ? (
          <div className="card muted">Report not ready yet.</div>
        ) : (
          <>
            <div className="card row" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: 12 }}>
              <div><strong>Errors Found:</strong> {allFindings.length}</div>
              <div><strong>Checks Run:</strong> {testSum.executed ?? 0}</div>
              <div style={{ color: "var(--ok)" }}><strong>Passed:</strong> {testSum.passed ?? 0}</div>
              <div style={{ color: "var(--verified)" }}><strong>Failed:</strong> {testSum.failed ?? 0}</div>
              <div className="muted"><strong>Skipped:</strong> {testSum.skipped ?? 0}</div>
              <div><strong>Coverage:</strong> {testSum.coverage != null ? `${testSum.coverage}%` : "N/A"}</div>
            </div>

            {allFindings.length === 0 ? (
              <div className="card muted">No errors found.</div>
            ) : (
              <div className="stack">
                {allFindings.map((f, idx) => (
                  <FindingCard key={f.id || idx} finding={f} />
                ))}
              </div>
            )}

            {(concolicSum.skipped_branch_cap?.length > 0 || limitations.length > 0 || risks.length > 0) && (
              <details className="card">
                <summary style={{ cursor: "pointer", fontWeight: 600 }}>
                  Technical Details &amp; Limitations
                </summary>
                <div className="stack" style={{ gap: 10, marginTop: 10 }}>
                  {concolicSum.skipped_branch_cap?.length > 0 && (
                    <div>
                      <strong>Skipped Concolic Functions (&gt; 10 AST branches):</strong>
                      <ul>
                        {concolicSum.skipped_branch_cap.map((fn, i) => (
                          <li key={i} className="muted">
                            {fn.name} ({fn.branches} branches) — {fn.reason}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {limitations.length > 0 && (
                    <div>
                      <strong>Execution Limitations:</strong>
                      <ul>
                        {limitations.map((l, i) => <li key={i} className="muted">{l}</li>)}
                      </ul>
                    </div>
                  )}
                  {risks.length > 0 && (
                    <div>
                      <strong>Remaining Risks:</strong>
                      <ul>
                        {risks.map((r, i) => <li key={i} className="muted">{r}</li>)}
                      </ul>
                    </div>
                  )}
                </div>
              </details>
            )}
          </>
        )}
      </div>
    </Layout>
  );
}
