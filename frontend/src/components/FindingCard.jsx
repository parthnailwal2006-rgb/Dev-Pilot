function cleanFixText(raw) {
  if (!raw || typeof raw !== "string") return "";
  return raw
    .replace(/^```[a-zA-Z0-9_-]*\s*\n?/gm, "")
    .replace(/```\s*$/gm, "")
    .trim();
}

export default function FindingCard({ finding }) {
  const cleanFix = cleanFixText(finding.suggested_fix);
  const showVerifiedBadge = finding.category === "verified_failure";
  const showStaticBadge = finding.category === "static_finding";

  return (
    <div className="card stack" style={{ gap: 8 }}>
      <div className="space-between" style={{ gap: 8, flexWrap: "wrap" }}>
        <strong>{finding.title}</strong>
        <div className="row" style={{ gap: 6 }}>
          {showVerifiedBadge && <span className="badge badge-verified">Verified</span>}
          {showStaticBadge && <span className="badge badge-static">Static Check</span>}
          <span className="badge" style={{ borderColor: "var(--border)" }}>
            {finding.severity || "info"}
          </span>
        </div>
      </div>

      {finding.file_path && (
        <div className="muted" style={{ fontFamily: "var(--mono)", fontSize: "0.82rem" }}>
          {finding.file_path}
          {finding.line_start ? `:${finding.line_start}` : ""}
        </div>
      )}

      {finding.evidence && (
        <p style={{ margin: 0 }}>
          <strong>Error:</strong> {finding.evidence}
        </p>
      )}

      {cleanFix && (
        <div className="mono-box" style={{ whiteSpace: "pre-wrap" }}>
          <strong>Fix:</strong>{"\n"}
          {cleanFix}
        </div>
      )}
    </div>
  );
}
