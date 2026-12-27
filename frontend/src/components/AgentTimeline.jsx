import { CheckCircle2, Clock, Loader2, SkipForward, XCircle } from "lucide-react";

const STEPS = [
  { key: "plan_task", label: "Manager: Plan Task" },
  { key: "codebase_node", label: "Codebase: Hybrid AST RAG" },
  { key: "static_scan_job", label: "Docker: Static Analysis" },
  { key: "bug_detection_node", label: "Bug Detection Agent (Parallel)" },
  { key: "code_review_node", label: "Code Review Agent (Parallel)" },
  { key: "testing_subgraph", label: "Testing Agent Subgraph (max 3 iters)" },
  { key: "documentation_node", label: "Documentation Agent (Conditional)" },
  { key: "aggregate_report", label: "Manager: Aggregate Report" },
  { key: "human_approval", label: "Human Approval Gate (PR Write)" },
];

function StatusIcon({ status }) {
  if (status === "completed") return <CheckCircle2 size={16} color="var(--ok)" />;
  if (status === "running") return <Loader2 size={16} color="var(--hypothesis)" />;
  if (status === "failed") return <XCircle size={16} color="var(--verified)" />;
  if (status === "skipped") return <SkipForward size={16} color="var(--muted)" />;
  return <Clock size={16} color="var(--muted)" />;
}

export default function AgentTimeline({ stepStatuses = {} }) {
  const statuses = stepStatuses || {};
  return (
    <div className="card stack" style={{ gap: 10 }}>
      <h3 style={{ margin: 0 }}>Workflow Progress</h3>
      {STEPS.map((step) => {
        const status = statuses[step.key] || "pending";
        return (
          <div key={step.key} className="space-between" style={{ padding: "6px 0", borderBottom: "1px solid var(--border)" }}>
            <div className="row">
              <StatusIcon status={status} />
              <span>{step.label}</span>
            </div>
            <span className="muted" style={{ textTransform: "capitalize" }}>{status}</span>
          </div>
        );
      })}
    </div>
  );
}
