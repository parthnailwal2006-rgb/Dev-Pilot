import { useEffect } from "react";
import { Github, ShieldCheck } from "lucide-react";
import toast from "react-hot-toast";
import { Navigate, useLocation } from "react-router-dom";
import { getLoginUrl } from "../api/httpClient";
import { useAuth } from "../context/AuthContext";

const ERROR_MESSAGES = {
  forbidden: "This GitHub account is not allowlisted for this DevPilot AI instance.",
  state_mismatch: "OAuth security check failed. Please try signing in again.",
  oauth_failed: "GitHub sign-in failed. Please try again.",
};

export default function LoginPage() {
  const { isAuthenticated, loading, error } = useAuth();
  const location = useLocation();
  const params = new URLSearchParams(location.search);
  const queryError = params.get("error");
  const displayError = queryError
    ? (ERROR_MESSAGES[queryError] || "Sign-in failed. Please try again.")
    : error;

  useEffect(() => {
    if (queryError && displayError) {
      toast.error(displayError, { id: "login-query-error" });
    }
  }, [queryError, displayError]);

  if (!loading && isAuthenticated) {
    return <Navigate to="/" replace />;
  }

  return (
    <main className="container" style={{ maxWidth: 460, marginTop: "12vh" }}>
      <div className="card stack" style={{ textAlign: "center" }}>
        <div className="row" style={{ justifyContent: "center" }}>
          <ShieldCheck size={28} color="var(--primary)" />
          <h1 style={{ margin: 0 }}>DevPilot AI</h1>
        </div>
        <p className="muted" style={{ margin: 0 }}>
          Autonomous Software Engineering Platform — Single-user workspace backed by
          isolated local Docker execution.
        </p>

        {displayError && (
          <div role="alert" className="alert-error">
            {displayError}
          </div>
        )}

        <a href={getLoginUrl()} style={{ textDecoration: "none" }}>
          <button type="button" className="btn btn-primary" style={{ width: "100%", justifyContent: "center" }}>
            <Github size={18} />
            Sign in with GitHub
          </button>
        </a>

        <p className="muted" style={{ fontSize: "0.8rem", margin: 0 }}>
          Read-only by default. Pull requests always require your explicit approval.
        </p>
      </div>
    </main>
  );
}
