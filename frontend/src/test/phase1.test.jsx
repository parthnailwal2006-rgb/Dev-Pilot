import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { Toaster } from "react-hot-toast";
import RunnerStatusBadge from "../components/RunnerStatusBadge";
import RepoSelector from "../components/RepoSelector";
import DiffViewer from "../components/DiffViewer";
import LoginPage from "../pages/LoginPage";
import NewRunPage from "../pages/NewRunPage";
import ReviewReportPage from "../pages/ReviewReportPage";
import { AuthProvider } from "../context/AuthContext";
import { RunnerStatusProvider } from "../context/RunnerStatusContext";
import * as httpClient from "../api/httpClient";

vi.mock("../api/httpClient", async () => {
  const actual = await vi.importActual("../api/httpClient");
  return {
    ...actual,
    apiRequest: vi.fn(),
  };
});

function renderWithProviders(ui, initialEntries = ["/"]) {
  return render(
    <AuthProvider>
      <RunnerStatusProvider>
        <Toaster />
        <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
      </RunnerStatusProvider>
    </AuthProvider>
  );
}

describe("Phase 1 Frontend", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    httpClient.apiRequest.mockRejectedValue(Object.assign(new Error("Unauthorized"), { status: 401 }));
  });

  it("renders all 3 RunnerStatusBadge states", () => {
    const { rerender } = render(<RunnerStatusBadge status="online" />);
    expect(screen.getByText("Runner Online (Docker Ready)")).toBeInTheDocument();

    rerender(<RunnerStatusBadge status="docker_unhealthy" />);
    expect(screen.getByText("Runner Online (Docker Unhealthy)")).toBeInTheDocument();

    rerender(<RunnerStatusBadge status="offline" />);
    expect(screen.getByText("Runner Offline")).toBeInTheDocument();
  });

  it("shows allowlist rejection alert on /login?error=forbidden", async () => {
    renderWithProviders(
      <Routes>
        <Route path="/login" element={<LoginPage />} />
      </Routes>,
      ["/login?error=forbidden"]
    );

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/not allowlisted for this DevPilot AI instance/i);
    expect(screen.getAllByText(/not allowlisted for this DevPilot AI instance/i).length).toBeGreaterThanOrEqual(2);
  });

  it("warns when selected repository is not indexed", () => {
    const repos = [
      { id: "1", full_name: "user/demo-app", primary_language: "Python", index_status: "idle" },
    ];
    render(
      <MemoryRouter>
        <RepoSelector repos={repos} value="1" onChange={() => {}} />
      </MemoryRouter>
    );
    expect(screen.getByText(/This repository is not indexed yet/i)).toBeInTheDocument();
  });

  it("validates NewRunPage inputs and loads example prompt", async () => {
    httpClient.apiRequest.mockImplementation((path) => {
      if (path === "/api/auth/me") return Promise.resolve({ github_login: "parth" });
      if (path === "/api/repos") return Promise.resolve([]);
      return Promise.resolve(null);
    });

    renderWithProviders(<NewRunPage />);

    fireEvent.click(screen.getByRole("button", { name: /Start Analysis/i }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/Please select a target repository/i);

    fireEvent.click(screen.getByRole("button", { name: /Use Example/i }));
    const textarea = screen.getByLabelText(/Task Request/i);
    expect(textarea.value).toMatch(/authentication module/i);
  });

  it("renders ReviewReportPage confidence tabs and skipped concolic functions", async () => {
    httpClient.apiRequest.mockImplementation((path) => {
      if (path === "/api/auth/me") return Promise.resolve({ github_login: "parth" });
      if (path === "/api/runs/run-1/report") {
        return Promise.resolve({
          verified_failures: [
            {
              id: "f1",
              title: "Division by zero in calculate_rate",
              category: "verified_failure",
              severity: "high",
              file_path: "app/math.py",
              line_start: 12,
              source_tool: "pytest",
              evidence: "ZeroDivisionError when quantity == 0",
            },
          ],
          static_findings: [],
          llm_hypotheses: [],
          test_summary: { executed: 5, passed: 4, failed: 1, skipped: 0, coverage: null },
          concolic_summary: {
            skipped_branch_cap: [
              { name: "complex_router", branches: 14, reason: "Exceeded 10-branch AST cap" },
            ],
          },
          execution_limitations: [],
          remaining_risks: [],
        });
      }
      return Promise.resolve(null);
    });

    renderWithProviders(
      <Routes>
        <Route path="/runs/:runId/review" element={<ReviewReportPage />} />
      </Routes>,
      ["/runs/run-1/review"]
    );

    expect(await screen.findByText(/Division by zero in calculate_rate/i)).toBeInTheDocument();
    expect(screen.getByText(/N\/A/)).toBeInTheDocument();
    expect(screen.getByText(/complex_router \(14 branches\)/i)).toBeInTheDocument();
  });

  it("renders DiffViewer safely without HTML injection", () => {
    const xssDiff = "--- a/index.html\n+++ b/index.html\n@@ -1 +1 @@\n+<script>alert(1)</script>";
    const { container } = render(<DiffViewer diff={xssDiff} />);
    expect(container.querySelector("script")).toBeNull();
    expect(screen.getByText(/\+<script>alert\(1\)<\/script>/)).toBeInTheDocument();
  });
});
