import { useEffect, useRef } from "react";

export default function LogViewer({ logs = [], wsConnected = false, truncatedCount = 0 }) {
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "auto" });
  }, [logs.length]);

  return (
    <div className="card stack" style={{ gap: 8 }}>
      <div className="space-between">
        <h3 style={{ margin: 0 }}>Execution Logs</h3>
        <span className={wsConnected ? "badge badge-ok" : "badge badge-static"}>
          {wsConnected ? "Live Stream Connected" : "Reconnecting..."}
        </span>
      </div>
      {truncatedCount > 0 && (
        <div className="muted" style={{ fontSize: 12 }}>
          Earlier output truncated ({truncatedCount} older line(s) hidden).
        </div>
      )}
      <div className="mono-box">
        {logs.length === 0 ? (
          <span className="muted">Waiting for Docker runner output...</span>
        ) : (
          logs.map((entry, idx) => (
            <div
              key={entry._seq ?? idx}
              style={{ color: entry.stream === "stderr" ? "#fecaca" : "var(--text)" }}
            >
              {entry.chunk ?? entry.line ?? entry.message}
            </div>
          ))
        )}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
