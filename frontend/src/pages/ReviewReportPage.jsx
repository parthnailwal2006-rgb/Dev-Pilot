import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import toast from "react-hot-toast";
import Layout from "../components/Layout";
import FindingCard from "../components/FindingCard";
import { apiRequest } from "../api/httpClient";

const TABS = [
  { key: "verified_failures", label: "Verified Failures" },
  { key: "static_findings", label: "Static Findings" },
  { key: "llm_hypotheses", label: "LLM Hypotheses" },
];

export default function ReviewReportPage() {
  const { runId } = useParams();
  const [report, setReport] = useState(null);
  const [activeTab, setActiveTab] = useState("verified_failures");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    (async () => {
      setReport(null);
      setLoading(true);
      setError(null);
      try {
        const data = await apiRequest(`/api/runs/${runId}/report`);
        if (active) setReport(data);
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

  const items = Array.isArray(report?.[activeTab]) ? report[activeTab] : [];
  const testSum = report?.test_summary || {};
  const concolicSum = report?.concolic_summary || {};
  const limitations = Array.isArray(report?.execution_limitations) ? report.execution_limitations : [];
  const risks = Array.isArray(report?.remaining_risks) ? report.remaining_risks : [];

  return (
    <Layout>
      <div className="stack">
        <div className="space-between">
          <div>
            <h1 style={{ margin: 0 }}>Analysis &amp; Test Report</h1>
            <p className="muted" style={{ margin: "4px 0 0" }}>
              Passing tests do not prove absence of bugs. Findings are separated by confidence.
            </p>
          </div>
          <Link to={`/runs/${runId}`}>
            <button type="button" className="btn">Back to Run</button>
          </Link>
        </div>

        {error && <div className="alert-error">{error}</div>}

        {loading ? (
          <div className="card muted">Loading report...</div>
        ) : !report ? (
          <div className="card muted">Report not ready yet.</div>
        ) : (
          <>
            <div className="card row" style={{ justifyContent: "space-between" }}>
              <div><strong>Executed:</strong> {testSum.executed ?? 0}</div>
              <div style={{ color: "var(--ok)" }}><strong>Passed:</strong> {testSum.passed ?? 0}</div>
              <div style={{ color: "var(--verified)" }}><strong>Failed:</strong> {testSum.failed ?? 0}</div>
              <div className="muted"><strong>Skipped:</strong> {testSum.skipped ?? 0}</div>
              <div><strong>Coverage:</strong> {testSum.coverage != null ? `${testSum.coverage}%` : "N/A"}</div>
            </div>

            <div className="row">
              {TABS.map((tab) => (
                <button
                  key={tab.key}
                  type="button"
                  className={activeTab === tab.key ? "btn btn-primary" : "btn"}
                  onClick={() => setActiveTab(tab.key)}
                >
                  {tab.label} ({(report[tab.key] || []).length})
                </button>
              ))}
            </div>

            {items.length === 0 ? (
              <div className="card muted">No items in this category.</div>
            ) : (
              <div className="stack">
                {items.map((f, idx) => (
                  <FindingCard key={f.id || idx} finding={f} />
                ))}
              </div>
            )}

            {(concolicSum.skipped_branch_cap?.length > 0 || limitations.length > 0 || risks.length > 0) && (
              <div className="card stack" style={{ gap: 10 }}>
                <h3 style={{ margin: 0 }}>Limitations &amp; Remaining Risks</h3>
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
            )}
          </>
        )}
      </div>
    </Layout>
  );
}
