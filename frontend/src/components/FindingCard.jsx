const CATEGORY_META = {
  verified_failure: { label: "Verified Failure", className: "badge badge-verified" },
  static_finding: { label: "Static Finding", className: "badge badge-static" },
  llm_hypothesis: { label: "LLM Hypothesis", className: "badge badge-hypothesis" },
};

export default function FindingCard({ finding }) {
  const meta = CATEGORY_META[finding.category] || CATEGORY_META.llm_hypothesis;

  return (
    <div className="card stack" style={{ gap: 8 }}>
      <div className="space-between">
        <strong>{finding.title}</strong>
        <div className="row">
          <span className={meta.className}>{meta.label}</span>
          <span className="badge" style={{ borderColor: "var(--border)" }}>
            {finding.severity || "info"}
          </span>
        </div>
      </div>

      <div className="muted" style={{ fontFamily: "var(--mono)", fontSize: "0.82rem" }}>
        {finding.file_path}
        {finding.line_start ? `:${finding.line_start}` : ""}
        {" • "}tool: {finding.source_tool}
        {finding.rule_id ? ` (${finding.rule_id})` : ""}
      </div>

      <p style={{ margin: 0 }}>{finding.evidence}</p>

      {finding.suggested_fix && (
        <div className="mono-box">
          <strong>Suggested Fix:</strong>{"\n"}
          {finding.suggested_fix}
        </div>
      )}
    </div>
  );
}
