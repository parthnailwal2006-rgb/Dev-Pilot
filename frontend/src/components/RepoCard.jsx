import { Database, GitBranch, RefreshCw } from "lucide-react";

const INDEX_BADGE = {
  indexed: "badge badge-ok",
  indexing: "badge badge-hypothesis",
  failed: "badge badge-verified",
  idle: "badge badge-static",
};

export default function RepoCard({
  repo,
  isIndexing,
  isSubmitting = false,
  onIndex,
  onSelect,
}) {
  const shortSha = repo.last_indexed_sha ? repo.last_indexed_sha.slice(0, 7) : "Not indexed";
  const isStaleIndexing = repo.index_status === "indexing" && Boolean(repo.is_stale_indexing) && !isSubmitting;
  const buttonDisabled = Boolean(isSubmitting) || (Boolean(isIndexing) && !isStaleIndexing);
  const badgeClass = isStaleIndexing
    ? "badge badge-verified"
    : INDEX_BADGE[repo.index_status] || INDEX_BADGE.idle;
  const badgeLabel = isStaleIndexing
    ? "indexing (stale)"
    : isIndexing || isSubmitting
      ? "indexing"
      : repo.index_status || "idle";
  const actionLabel = isStaleIndexing
    ? "Retry Re-index"
    : repo.last_indexed_sha
      ? "Re-index"
      : "Index Repo";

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
        <span className={badgeClass}>
          {badgeLabel}
        </span>
      </div>

      {isStaleIndexing && (
        <div className="muted" style={{ fontSize: "0.85rem" }}>
          Indexing has been running for over 15 minutes and may be stuck (for example, after a server restart). You can retry safely.
        </div>
      )}
      {repo.index_status === "failed" && (
        <div className="muted" style={{ fontSize: "0.85rem" }}>
          The last indexing attempt failed. Click {repo.last_indexed_sha ? "Re-index" : "Index Repo"} to try again.
        </div>
      )}

      <div className="row">
        <button
          type="button"
          className="btn"
          disabled={buttonDisabled}
          onClick={() => onIndex(repo.id)}
        >
          <RefreshCw size={15} />
          {actionLabel}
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
