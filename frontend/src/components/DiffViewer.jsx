const MAX_DIFF_LINES = 2000;

export default function DiffViewer({ diff }) {
  if (typeof diff !== "string" || !diff.trim()) {
    return <div className="card muted">No code diff proposed for this run.</div>;
  }

  const allLines = diff.split("\n");
  const isTruncated = allLines.length > MAX_DIFF_LINES;
  const lines = isTruncated ? allLines.slice(0, MAX_DIFF_LINES) : allLines;
  return (
    <div className="mono-box" style={{ padding: 0 }}>
      {isTruncated && (
        <div className="muted" style={{ padding: "6px 12px", fontSize: 12, borderBottom: "1px solid var(--border)" }}>
          Diff truncated to first {MAX_DIFF_LINES} of {allLines.length} lines.
        </div>
      )}
      {lines.map((line, i) => {
        let background = "transparent";
        let color = "var(--text)";
        if (line.startsWith("+") && !line.startsWith("+++")) {
          background = "rgba(16, 185, 129, 0.14)";
          color = "#a7f3d0";
        } else if (line.startsWith("-") && !line.startsWith("---")) {
          background = "rgba(239, 68, 68, 0.14)";
          color = "#fecaca";
        } else if (line.startsWith("@@") || line.startsWith("diff ")) {
          color = "var(--hypothesis)";
        }
        return (
          <div key={i} style={{ padding: "1px 12px", background, color }}>
            {line || " "}
          </div>
        );
      })}
    </div>
  );
}
