import { Link } from "react-router-dom";

export default function RepoSelector({ repos, value, onChange, disabled = false }) {
  const selected = repos.find((r) => String(r.id) === String(value));

  return (
    <div className="stack" style={{ gap: 8 }}>
      <label htmlFor="repo-selector"><strong>Target Repository</strong></label>
      <select
        id="repo-selector"
        className="select"
        value={value}
        disabled={disabled || repos.length === 0}
        onChange={(e) => onChange(e.target.value)}
      >
        <option value="">— Select a GitHub repository —</option>
        {repos.map((repo) => (
          <option key={repo.id} value={repo.id}>
            {repo.full_name} ({repo.primary_language || "Mixed"}) — {repo.index_status || "idle"}
          </option>
        ))}
      </select>

      {selected && selected.index_status !== "indexed" && (
        <p className="muted" style={{ color: "var(--static)", margin: 0 }}>
          This repository is not indexed yet (status: {selected.index_status || "idle"}).{" "}
          <Link to="/repos">Index it first</Link> for AST-aware hybrid RAG retrieval.
        </p>
      )}
    </div>
  );
}
