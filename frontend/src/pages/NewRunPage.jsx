import { useEffect, useState } from "react";
import { useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { Play } from "lucide-react";
import toast from "react-hot-toast";
import Layout from "../components/Layout";
import RepoSelector from "../components/RepoSelector";
import { apiRequest, isSafeHttpUrl } from "../api/httpClient";

const EXAMPLE_PROMPT =
  "Analyze the authentication module for potential bugs and security vulnerabilities, suggest improvements, write unit tests, run them, and prepare a pull request.";

export default function NewRunPage() {
  const [searchParams] = useSearchParams();
  const location = useLocation();
  const urlRepoId = searchParams.get("repoId") || "";
  const [repos, setRepos] = useState([]);
  const [repoId, setRepoId] = useState(urlRepoId);
  const [prevUrlRepoId, setPrevUrlRepoId] = useState(urlRepoId);
  const [prompt, setPrompt] = useState("");
  const [runConcolic, setRunConcolic] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);
  const navigate = useNavigate();
  const lastPrUrl = location.state?.lastPrUrl;

  if (urlRepoId !== prevUrlRepoId) {
    setPrevUrlRepoId(urlRepoId);
    if (urlRepoId) setRepoId(urlRepoId);
  }

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const data = await apiRequest("/api/repos");
        if (active) setRepos(Array.isArray(data) ? data : data?.repos || []);
      } catch (err) {
        if (active) {
          setError(err.message);
          toast.error(err.message, { id: "new-run-repos-error" });
        }
      }
    })();
    return () => { active = false; };
  }, []);

  async function handleSubmit(e) {
    e.preventDefault();
    setError(null);

    if (!repoId) {
      const msg = "Please select a target repository.";
      setError(msg);
      toast.error(msg);
      return;
    }
    if (prompt.trim().length < 10) {
      const msg = "Please describe the task clearly (at least 10 characters).";
      setError(msg);
      toast.error(msg);
      return;
    }

    setSubmitting(true);
    const toastId = toast.loading("Starting analysis run...");
    try {
      const created = await apiRequest("/api/runs", {
        method: "POST",
        body: JSON.stringify({
          repo_id: repoId,
          prompt: prompt.trim(),
          include_docs: false,
          run_concolic: runConcolic,
        }),
      });
      if (!created?.run_id) {
        throw new Error("Server did not return a run ID.");
      }
      toast.success("Analysis run started!", { id: toastId });
      navigate(`/runs/${created.run_id}`);
    } catch (err) {
      setError(err.message);
      toast.error(err.message, { id: toastId });
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Layout>
      <div className="stack" style={{ maxWidth: 760, margin: "0 auto" }}>
        <div>
          <h1 style={{ margin: 0 }}>New Engineering Task</h1>
          <p className="muted" style={{ margin: "4px 0 0" }}>
            DevPilot will plan subtasks, retrieve relevant code, run static/concolic/dynamic checks in Docker,
            and pause for your approval before creating any PR.
          </p>
        </div>

        <form className="card stack" onSubmit={handleSubmit}>
          {lastPrUrl && isSafeHttpUrl(lastPrUrl) && (
            <div
              className="row space-between"
              style={{
                padding: "10px 12px",
                borderRadius: 8,
                border: "1px solid #10b981",
                background: "rgba(16, 185, 129, 0.12)",
              }}
            >
              <span>Previous task completed! Your Pull Request is ready.</span>
              <a href={lastPrUrl} target="_blank" rel="noopener noreferrer">
                <strong>Open Pull Request</strong>
              </a>
            </div>
          )}
          {error && <div role="alert" className="alert-error">{error}</div>}

          <RepoSelector repos={repos} value={repoId} onChange={setRepoId} disabled={submitting} />

          <div className="stack" style={{ gap: 6 }}>
            <div className="space-between">
              <label htmlFor="task-prompt"><strong>Task Request</strong></label>
              <button
                type="button"
                className="btn"
                onClick={() => {
                  setPrompt(EXAMPLE_PROMPT);
                  toast.success("Example prompt loaded");
                }}
              >
                Use Example
              </button>
            </div>
            <textarea
              id="task-prompt"
              className="textarea"
              rows={5}
              placeholder="Describe what you want DevPilot AI to investigate, test, or improve..."
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              disabled={submitting}
            />
          </div>

          <div className="stack" style={{ gap: 8 }}>
            <label className="row" style={{ cursor: "pointer" }}>
              <input
                type="checkbox"
                checked={runConcolic}
                onChange={(e) => setRunConcolic(e.target.checked)}
                disabled={submitting}
              />
              <span>
                Run Python concolic testing (CrossHair, capped at <strong>&le; 10 AST branches</strong> per function)
              </span>
            </label>
            <p className="muted" style={{ margin: 0, fontSize: "0.9rem" }}>
              After analysis, DevPilot will pause for your approval before generating documentation updates or creating a Pull Request.
            </p>
          </div>

          <div className="row">
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              <Play size={16} />
              {submitting ? "Starting Run..." : "Start Analysis"}
            </button>
          </div>
        </form>
      </div>
    </Layout>
  );
}
