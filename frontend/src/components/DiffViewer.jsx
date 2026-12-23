export default function DiffViewer({ diff }) {
  if (!diff || !diff.trim()) {
    return <div className="card muted">No code diff proposed for this run.</div>;
  }

  const lines = diff.split("\n");
  return (
    <div className="mono-box" style={{ padding: 0 }}>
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
