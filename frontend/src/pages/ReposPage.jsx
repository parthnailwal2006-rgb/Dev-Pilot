import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import toast from "react-hot-toast";
import Layout from "../components/Layout";
import RepoCard from "../components/RepoCard";
import { apiRequest } from "../api/httpClient";

const INDEX_POLL_INTERVAL_MS = 5000;

export default function ReposPage() {
  const [repos, setRepos] = useState([]);
  const [query, setQuery] = useState("");
  const [indexingIds, setIndexingIds] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const staleNotifiedRef = useRef(new Set());
  const navigate = useNavigate();

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const data = await apiRequest("/api/repos");
        if (active) setRepos(Array.isArray(data) ? data : data?.repos || []);
      } catch (err) {
        if (active) {
          setError(err.message);
          toast.error(err.message, { id: "repos-load-error" });
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => { active = false; };
  }, []);

  const indexingRepoIdsKey = useMemo(
    () =>
      repos
        .filter((r) => r.index_status === "indexing")
        .map((r) => r.id)
        .sort()
        .join(","),
    [repos]
  );

  useEffect(() => {
    if (!indexingRepoIdsKey) return undefined;
    const ids = indexingRepoIdsKey.split(",").filter(Boolean);
    let active = true;
    let inFlight = false;

    async function pollStatuses() {
      if (!active || inFlight) return;
      inFlight = true;
      try {
        const results = await Promise.allSettled(
          ids.map((id) => apiRequest(`/api/repos/${encodeURIComponent(id)}/status`))
        );
        if (!active) return;

        const updates = new Map();
        const completedToasts = [];
        const failedToasts = [];
        const staleToasts = [];

        results.forEach((result, idx) => {
          if (result.status !== "fulfilled" || !result.value) return;
          const data = result.value;
          const repoId = data.repo_id || ids[idx];
          if (!repoId || typeof data.index_status !== "string") return;

          updates.set(repoId, data);

          if (data.index_status === "indexed") {
            staleNotifiedRef.current.delete(repoId);
            const shortSha = data.last_indexed_sha ? data.last_indexed_sha.slice(0, 7) : null;
            completedToasts.push({ repoId, shortSha });
          } else if (data.index_status === "failed") {
            staleNotifiedRef.current.delete(repoId);
            failedToasts.push({ repoId });
          } else if (data.index_status === "indexing" && data.is_stale_indexing) {
            if (!staleNotifiedRef.current.has(repoId)) {
              staleNotifiedRef.current.add(repoId);
              staleToasts.push({ repoId });
            }
          }
        });

        if (updates.size > 0) {
          setRepos((prev) =>
            prev.map((r) => {
              const u = updates.get(r.id);
              if (!u) return r;
              return {
                ...r,
                index_status: u.index_status,
                last_indexed_sha: u.last_indexed_sha ?? r.last_indexed_sha,
                chunk_count: typeof u.chunk_count === "number" ? u.chunk_count : r.chunk_count,
                updated_at: u.updated_at ?? r.updated_at,
                is_stale_indexing: Boolean(u.is_stale_indexing),
              };
            })
          );
        }

        // Fire notifications outside state updaters (safe under React StrictMode).
        for (const item of completedToasts) {
          toast.success(
            item.shortSha
              ? `Indexing finished at commit ${item.shortSha}.`
              : "Indexing finished.",
            { id: `repo-index-done-${item.repoId}` }
          );
        }
        for (const item of failedToasts) {
          toast.error("Repository indexing failed. You can retry from this page.", {
            id: `repo-index-failed-${item.repoId}`,
          });
        }
        for (const item of staleToasts) {
          toast("Indexing appears stuck (>15 min). You can retry safely.", {
            id: `repo-index-stale-${item.repoId}`,
          });
        }
      } finally {
        inFlight = false;
      }
    }

    const timer = setInterval(pollStatuses, INDEX_POLL_INTERVAL_MS);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [indexingRepoIdsKey]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return repos;
    return repos.filter(
      (r) =>
        (r.full_name || "").toLowerCase().includes(q) ||
        (r.primary_language || "").toLowerCase().includes(q)
    );
  }, [repos, query]);

  async function handleIndex(repoId) {
    if (indexingIds.includes(repoId)) return;
    setError(null);
    setNotice(null);
    setIndexingIds((prev) => (prev.includes(repoId) ? prev : [...prev, repoId]));
    const toastId = toast.loading("Starting incremental AST indexing...");
    try {
      const data = await apiRequest(`/api/repos/${repoId}/index`, { method: "POST" });
      staleNotifiedRef.current.delete(repoId);
      setRepos((prev) =>
        prev.map((r) =>
          r.id === repoId
            ? {
                ...r,
                index_status: "indexing",
                is_stale_indexing: false,
                updated_at: data?.updated_at ?? new Date().toISOString(),
              }
            : r
        )
      );
      const msg = "Incremental AST indexing started. Unchanged files reuse cached embeddings.";
      setNotice(msg);
      toast.success(msg, { id: toastId });
    } catch (err) {
      setError(err.message);
      toast.error(err.message, { id: toastId });
    } finally {
      setIndexingIds((prev) => prev.filter((id) => id !== repoId));
    }
  }

  function handleSelect(repo) {
    navigate(`/runs/new?repoId=${encodeURIComponent(repo.id)}`);
  }

  return (
    <Layout>
      <div className="stack">
        <div className="space-between">
          <div>
            <h1 style={{ margin: 0 }}>GitHub Repositories</h1>
            <p className="muted" style={{ margin: "4px 0 0" }}>
              Read-only connection via GitHub MCP. Incremental indexing uses content hashing (<code>ADR-003</code>).
            </p>
          </div>
          <input
            className="input"
            style={{ maxWidth: 280 }}
            placeholder="Filter by name or language..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>

        {error && <div className="alert-error">{error}</div>}
        {notice && <div className="card" style={{ borderColor: "var(--ok)" }}>{notice}</div>}

        {loading ? (
          <div className="card muted">Loading repositories from GitHub...</div>
        ) : filtered.length === 0 ? (
          <div className="card muted">No matching repositories found.</div>
        ) : (
          <div className="stack">
            {filtered.map((repo) => (
              <RepoCard
                key={repo.id}
                repo={repo}
                isSubmitting={indexingIds.includes(repo.id)}
                isIndexing={indexingIds.includes(repo.id) || repo.index_status === "indexing"}
                onIndex={handleIndex}
                onSelect={handleSelect}
              />
            ))}
          </div>
        )}
      </div>
    </Layout>
  );
}
