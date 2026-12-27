import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import toast from "react-hot-toast";
import Layout from "../components/Layout";
import RepoCard from "../components/RepoCard";
import { apiRequest } from "../api/httpClient";

export default function ReposPage() {
  const [repos, setRepos] = useState([]);
  const [query, setQuery] = useState("");
  const [indexingIds, setIndexingIds] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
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
      await apiRequest(`/api/repos/${repoId}/index`, { method: "POST" });
      setRepos((prev) =>
        prev.map((r) => (r.id === repoId ? { ...r, index_status: "indexing" } : r))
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
