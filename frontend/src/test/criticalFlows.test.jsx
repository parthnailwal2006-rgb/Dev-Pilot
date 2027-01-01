import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, act } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { Toaster } from "react-hot-toast";
import RunDetailPage from "../pages/RunDetailPage";
import ApprovalPage from "../pages/ApprovalPage";
import ReposPage from "../pages/ReposPage";
import { AuthProvider } from "../context/AuthContext";
import * as httpClient from "../api/httpClient";

const subscribers = new Set();

vi.mock("../api/httpClient", async () => {
  const actual = await vi.importActual("../api/httpClient");
  return {
    ...actual,
    apiRequest: vi.fn(),
  };
});

vi.mock("../context/RunnerStatusContext", () => ({
  useRunnerStatus: () => ({
    status: "online",
    wsConnected: true,
    subscribe: (fn) => {
      subscribers.add(fn);
      return () => subscribers.delete(fn);
    },
  }),
  RunnerStatusProvider: ({ children }) => children,
}));

function emitWs(msg) {
  act(() => {
    for (const fn of subscribers) {
      fn(msg);
    }
  });
}

function renderWithRouter(ui, initialEntries) {
  return render(
    <AuthProvider>
      <Toaster />
      <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
    </AuthProvider>
  );
}

describe("Critical Frontend Flows", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    subscribers.clear();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("RunDetailPage branches run.completed toast on msg.status and batches job.log frames", async () => {
    httpClient.apiRequest.mockImplementation((path) => {
      if (path === "/api/auth/me") return Promise.resolve({ github_login: "parth" });
      if (path === "/api/runs/run-42") {
        return Promise.resolve({
          id: "run-42",
          status: "running",
          prompt: "Audit authentication flow",
          step_statuses: {},
        });
      }
      return Promise.resolve(null);
    });

    renderWithRouter(
      <Routes>
        <Route path="/runs/:runId" element={<RunDetailPage />} />
      </Routes>,
      ["/runs/run-42"]
    );

    expect(await screen.findByText(/Audit authentication flow/i)).toBeInTheDocument();

    emitWs({ type: "run.completed", run_id: "run-42", status: "failed" });
    expect(await screen.findByText("Analysis run failed.")).toBeInTheDocument();

    emitWs({ type: "run.completed", run_id: "run-42", status: "cancelled" });
    expect(await screen.findByText("Analysis run cancelled.")).toBeInTheDocument();

    emitWs({ type: "run.completed", run_id: "run-42", status: "completed" });
    expect(await screen.findByText("Analysis run completed!")).toBeInTheDocument();

    emitWs({ type: "job.log", run_id: "run-42", line: "pytest line 1", stream: "stdout" });
    emitWs({ type: "job.log", run_id: "run-42", line: "pytest line 2", stream: "stdout" });
    await waitFor(
      () => {
        expect(screen.getByText(/pytest line 1/)).toBeInTheDocument();
        expect(screen.getByText(/pytest line 2/)).toBeInTheDocument();
      },
      { timeout: 1000 }
    );
  });

  it("RunDetailPage does not auto-redirect when completed run has no PR", async () => {
    vi.useFakeTimers();
    try {
      httpClient.apiRequest.mockImplementation((path) => {
        if (path === "/api/auth/me") return Promise.resolve({ github_login: "parth" });
        if (path === "/api/runs/run-no-pr") {
          return Promise.resolve({
            id: "run-no-pr",
            repo_id: "repo-1",
            status: "completed",
            prompt: "Inspect repo",
            pr_url: null,
          });
        }
        return Promise.resolve(null);
      });

      renderWithRouter(
        <Routes>
          <Route path="/runs/:runId" element={<RunDetailPage />} />
          <Route path="/runs/new" element={<div>NEW_TASK_PAGE</div>} />
        </Routes>,
        ["/runs/run-no-pr"]
      );

      await vi.waitFor(() => {
        expect(screen.getByText(/Inspect repo/i)).toBeInTheDocument();
      });

      emitWs({ type: "run.completed", run_id: "run-no-pr", status: "completed" });
      await vi.advanceTimersByTimeAsync(2000);

      expect(screen.getByText(/Inspect repo/i)).toBeInTheDocument();
      expect(screen.queryByText("NEW_TASK_PAGE")).not.toBeInTheDocument();
    } finally {
      vi.useRealTimers();
    }
  });

  it("ApprovalPage executes Step 1 (confirm_pr) and Step 2 (pr_approval) HITL flows", async () => {
    const calls = [];
    httpClient.apiRequest.mockImplementation((path, options) => {
      calls.push({ path, method: options?.method || "GET", body: options?.body });
      if (path === "/api/auth/me") return Promise.resolve({ github_login: "parth" });
      if (path === "/api/runs/run-hitl-1") {
        return Promise.resolve({ id: "run-hitl-1", status: "awaiting_doc_consent" });
      }
      if (path === "/api/runs/run-hitl-1/approval" && options?.method === "POST") {
        return Promise.resolve({ ok: true });
      }
      return Promise.resolve(null);
    });

    const { unmount } = renderWithRouter(
      <Routes>
        <Route path="/runs/:runId/approval" element={<ApprovalPage />} />
        <Route path="/runs/:runId" element={<div>Run Detail Redirect</div>} />
      </Routes>,
      ["/runs/run-hitl-1/approval?stage=confirm_pr"]
    );

    expect(await screen.findByText(/Step 1 of 2: Choose PR Preparation/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Code-Only PR \(Skip Docs\)/i })).toBeInTheDocument();
    expect(screen.queryByText(/Comment \(optional\)/i)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Generate Docs & Prepare PR/i }));

    await waitFor(() => {
      const postCall = calls.find((c) => c.method === "POST" && c.path === "/api/runs/run-hitl-1/approval");
      expect(postCall).toBeTruthy();
      expect(JSON.parse(postCall.body)).toMatchObject({
        decision: "approve",
        stage: "confirm_pr",
        include_docs: true,
      });
      // Stays on approval page preparing Step 2 instead of bouncing back to Run Details.
      expect(screen.getByText(/Preparing Step 2 of 2: Final Diff Review/i)).toBeInTheDocument();
      expect(screen.queryByText("Run Detail Redirect")).not.toBeInTheDocument();
    });
    unmount();

    // Verify Code-Only PR button sends include_docs: false
    calls.length = 0;
    const { unmount: unmountCodeOnly } = renderWithRouter(
      <Routes>
        <Route path="/runs/:runId/approval" element={<ApprovalPage />} />
        <Route path="/runs/:runId" element={<div>Run Detail Redirect</div>} />
      </Routes>,
      ["/runs/run-hitl-1/approval?stage=confirm_pr"]
    );
    expect(await screen.findByText(/Step 1 of 2: Choose PR Preparation/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Code-Only PR \(Skip Docs\)/i }));
    await waitFor(() => {
      const postCall = calls.find((c) => c.method === "POST" && c.path === "/api/runs/run-hitl-1/approval");
      expect(postCall).toBeTruthy();
      expect(JSON.parse(postCall.body)).toMatchObject({
        decision: "approve",
        stage: "confirm_pr",
        include_docs: false,
      });
    });
    unmountCodeOnly();

    calls.length = 0;
    httpClient.apiRequest.mockImplementation((path, options) => {
      calls.push({ path, method: options?.method || "GET", body: options?.body });
      if (path === "/api/auth/me") return Promise.resolve({ github_login: "parth" });
      if (path === "/api/runs/run-hitl-2") {
        return Promise.resolve({ id: "run-hitl-2", status: "awaiting_approval" });
      }
      if (path === "/api/runs/run-hitl-2/approval" && (!options || options.method !== "POST")) {
        return Promise.resolve({
          approval_status: "pending",
          proposed_branch: "devpilot/fix-auth",
          proposed_pr_title: "Fix auth validation bug",
          diffs: "--- a/auth.py\n+++ b/auth.py\n@@ -1 +1 @@\n-pass\n+return True",
        });
      }
      if (path === "/api/runs/run-hitl-2/approval" && options?.method === "POST") {
        return Promise.resolve({ ok: true });
      }
      return Promise.resolve(null);
    });

    renderWithRouter(
      <Routes>
        <Route path="/runs/:runId/approval" element={<ApprovalPage />} />
        <Route path="/runs/:runId" element={<div>Run Detail Redirect</div>} />
      </Routes>,
      ["/runs/run-hitl-2/approval"]
    );

    expect(await screen.findByDisplayValue("devpilot/fix-auth")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Approve & Create PR/i }));

    await waitFor(() => {
      const postCall = calls.find((c) => c.method === "POST" && c.path === "/api/runs/run-hitl-2/approval");
      expect(postCall).toBeTruthy();
      expect(JSON.parse(postCall.body)).toMatchObject({
        decision: "approve",
        stage: "pr_approval",
        branch_name: "devpilot/fix-auth",
        pr_title: "Fix auth validation bug",
      });
    });
  });

  it("ReposPage renders repos and triggers incremental indexing", async () => {
    const calls = [];
    httpClient.apiRequest.mockImplementation((path, options) => {
      calls.push({ path, method: options?.method || "GET" });
      if (path === "/api/auth/me") return Promise.resolve({ github_login: "parth" });
      if (path === "/api/repos") {
        return Promise.resolve([
          { id: "repo-1", full_name: "parth/devpilot", primary_language: "Python", index_status: "idle" },
        ]);
      }
      if (path === "/api/repos/repo-1/index" && options?.method === "POST") {
        return Promise.resolve({ status: "indexing" });
      }
      return Promise.resolve(null);
    });

    renderWithRouter(<ReposPage />, ["/repos"]);

    expect(await screen.findByText("parth/devpilot")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Index Repo/i }));

    await waitFor(() => {
      expect(calls.some((c) => c.method === "POST" && c.path === "/api/repos/repo-1/index")).toBe(true);
      expect(screen.getAllByText(/Incremental AST indexing started/i).length).toBeGreaterThanOrEqual(1);
    });
  });

  it("ReposPage polls status endpoint for indexing repos and updates when done", async () => {
    vi.useFakeTimers();
    try {
      const calls = [];
      let statusChecks = 0;
      httpClient.apiRequest.mockImplementation((path, options) => {
        calls.push({ path, method: options?.method || "GET" });
        if (path === "/api/auth/me") return Promise.resolve({ github_login: "parth" });
        if (path === "/api/repos") {
          return Promise.resolve({
            repos: [
              {
                id: "repo-1",
                full_name: "parth/devpilot",
                primary_language: "Python",
                index_status: "indexing",
                last_indexed_sha: "1111111aaaa",
                chunk_count: 10,
                is_stale_indexing: false,
              },
            ],
          });
        }
        if (path === "/api/repos/repo-1/status") {
          statusChecks += 1;
          return Promise.resolve({
            repo_id: "repo-1",
            index_status: "indexed",
            last_indexed_sha: "2222222bbbb",
            chunk_count: 25,
            is_stale_indexing: false,
          });
        }
        return Promise.resolve(null);
      });

      renderWithRouter(<ReposPage />, ["/repos"]);
      await vi.waitFor(() => {
        expect(screen.getByText("parth/devpilot")).toBeInTheDocument();
      });

      expect(screen.getByRole("button", { name: /Re-index/i })).toBeDisabled();

      await vi.advanceTimersByTimeAsync(5000);

      await vi.waitFor(() => {
        expect(statusChecks).toBe(1);
        expect(screen.getByText("indexed")).toBeInTheDocument();
        expect(screen.getByText("2222222")).toBeInTheDocument();
        expect(screen.getByText(/Indexing finished at commit 2222222/i)).toBeInTheDocument();
        expect(screen.getByText("25 chunks")).toBeInTheDocument();
        expect(screen.getByRole("button", { name: /Re-index/i })).not.toBeDisabled();
      });

      // Stops polling once repo leaves indexing state.
      await vi.advanceTimersByTimeAsync(10000);
      expect(statusChecks).toBe(1);
    } finally {
      vi.useRealTimers();
    }
  });

  it("ReposPage unlocks Retry Re-index when indexing is stale (>15 min)", async () => {
    const calls = [];
    httpClient.apiRequest.mockImplementation((path, options) => {
      calls.push({ path, method: options?.method || "GET" });
      if (path === "/api/auth/me") return Promise.resolve({ github_login: "parth" });
      if (path === "/api/repos") {
        return Promise.resolve({
          repos: [
            {
              id: "repo-stale",
              full_name: "parth/stuck-repo",
              primary_language: "Python",
              index_status: "indexing",
              last_indexed_sha: "aaaaaaa1111",
              is_stale_indexing: true,
            },
          ],
        });
      }
      if (path === "/api/repos/repo-stale/index" && options?.method === "POST") {
        return Promise.resolve({
          repo_id: "repo-stale",
          status: "indexing",
          is_stale_indexing: false,
          updated_at: "2027-01-01T11:00:00+00:00",
        });
      }
      return Promise.resolve(null);
    });

    renderWithRouter(<ReposPage />, ["/repos"]);

    expect(await screen.findByText("indexing (stale)")).toBeInTheDocument();
    expect(screen.getByText(/over 15 minutes/i)).toBeInTheDocument();

    const retryBtn = screen.getByRole("button", { name: /Retry Re-index/i });
    expect(retryBtn).not.toBeDisabled();
    fireEvent.click(retryBtn);

    await waitFor(() => {
      expect(calls.some((c) => c.method === "POST" && c.path === "/api/repos/repo-stale/index")).toBe(true);
      expect(screen.getByRole("button", { name: /Re-index/i })).toBeDisabled();
    });
  });
});
