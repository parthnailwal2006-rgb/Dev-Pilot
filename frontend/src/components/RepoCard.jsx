import { Database, GitBranch, RefreshCw } from "lucide-react";

const INDEX_BADGE = {
  indexed: "badge badge-ok",
  indexing: "badge badge-hypothesis",
  failed: "badge badge-verified",
  idle: "badge badge-static",
};

export default function RepoCard({ repo, isIndexing, onIndex, onSelect }) {
  const shortSha = repo.last_indexed_sha ? repo.last_indexed_sha.slice(0, 7) : "Not indexed";

  return (
    <div className="card stack" style={{ gap: 10 }}>
      <div className="space-between">
        <div>
          <strong style={{ fontSize: "1.05rem" }}>{repo.full_name}</strong>
          <div className="row muted" style={{ marginTop: 4 }}>
            <span><GitBranch size={13} /> {repo.default_branch || "main"}</span>
            <span>{repo.primary_language || "Mixed"}</span>
            <span><Database size={13} /> {shortSha}</span>
            {typeof repo.chunk_count === "number" && <span>{repo.chunk_count} chunks</span>}
          </div>
        </div>
        <span className={INDEX_BADGE[repo.index_status] || INDEX_BADGE.idle}>
          {isIndexing ? "indexing" : repo.index_status || "idle"}
        </span>
      </div>

      <div className="row">
        <button
          type="button"
          className="btn"
          disabled={isIndexing}
          onClick={() => onIndex(repo.id)}
        >
          <RefreshCw size={15} />
          {repo.last_indexed_sha ? "Re-index" : "Index Repo"}
        </button>
        {onSelect && (
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => onSelect(repo)}
          >
            Select for Task
          </button>
        )}
      </div>
    </div>
  );
}
