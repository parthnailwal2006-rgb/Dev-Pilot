import { Toaster } from "react-hot-toast";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import { RunnerStatusProvider } from "./context/RunnerStatusContext";
import ProtectedRoute from "./components/ProtectedRoute";
import LoginPage from "./pages/LoginPage";
import DashboardPage from "./pages/DashboardPage";
import ReposPage from "./pages/ReposPage";
import NewRunPage from "./pages/NewRunPage";
import RunDetailPage from "./pages/RunDetailPage";
import ReviewReportPage from "./pages/ReviewReportPage";
import ApprovalPage from "./pages/ApprovalPage";

export default function App() {
  return (
    <AuthProvider>
      <RunnerStatusProvider>
        <Toaster
          position="top-right"
          toastOptions={{
            duration: 4000,
            style: {
              background: "var(--surface)",
              color: "var(--text)",
              border: "1px solid var(--border)",
            },
            success: {
              iconTheme: {
                primary: "#10b981",
                secondary: "#0f172a",
              },
            },
            error: {
              iconTheme: {
                primary: "#ef4444",
                secondary: "#0f172a",
              },
            },
          }}
        />
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/" element={<ProtectedRoute><DashboardPage /></ProtectedRoute>} />
            <Route path="/repos" element={<ProtectedRoute><ReposPage /></ProtectedRoute>} />
            <Route path="/runs/new" element={<ProtectedRoute><NewRunPage /></ProtectedRoute>} />
            <Route path="/runs/:runId" element={<ProtectedRoute><RunDetailPage /></ProtectedRoute>} />
            <Route path="/runs/:runId/review" element={<ProtectedRoute><ReviewReportPage /></ProtectedRoute>} />
            <Route path="/runs/:runId/approval" element={<ProtectedRoute><ApprovalPage /></ProtectedRoute>} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </RunnerStatusProvider>
    </AuthProvider>
  );
}
