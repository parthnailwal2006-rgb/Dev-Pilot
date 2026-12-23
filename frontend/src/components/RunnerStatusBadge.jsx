import { CircleDot } from "lucide-react";

const STATUS_META = {
  online: { label: "Runner Online (Docker Ready)", className: "badge badge-ok" },
  docker_unhealthy: { label: "Runner Online (Docker Unhealthy)", className: "badge badge-static" },
  offline: { label: "Runner Offline", className: "badge badge-verified" },
};

export default function RunnerStatusBadge({ status = "offline" }) {
  const meta = STATUS_META[status] || STATUS_META.offline;
  return (
    <span className={meta.className} title="Local Windows 11 Docker Execution Agent">
      <CircleDot size={14} />
      {meta.label}
    </span>
  );
}
