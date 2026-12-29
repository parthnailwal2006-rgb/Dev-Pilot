export const MAX_DIFF_LINES = 2000;

function downloadFullDiff(diffText, filename = "proposed-changes.diff") {
  const blob = new Blob([diffText], { type: "text/plain;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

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
        <div
          className="space-between"
          style={{
            padding: "8px 12px",
            fontSize: 12,
            borderBottom: "1px solid var(--border)",
            background: "rgba(245, 158, 11, 0.12)",
            color: "#fde68a",
          }}
        >
          <span>
            Warning: Diff truncated to first {MAX_DIFF_LINES} of {allLines.length} lines. Download the full diff to review every line before approving.
          </span>
          <button
            type="button"
            className="btn"
            style={{ padding: "4px 10px", fontSize: 12, marginLeft: 12 }}
            onClick={() => downloadFullDiff(diff)}
          >
            Download full diff
          </button>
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
