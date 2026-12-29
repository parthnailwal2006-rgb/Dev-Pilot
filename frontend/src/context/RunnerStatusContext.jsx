import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import toast from "react-hot-toast";
import { apiRequest, getWsBaseUrl } from "../api/httpClient";
import { useAuth } from "./AuthContext";

const RunnerStatusContext = createContext(null);

export function RunnerStatusProvider({ children }) {
  const { isAuthenticated } = useAuth();
  const [runnerStatus, setRunnerStatus] = useState("offline");
  const [wsConnected, setWsConnected] = useState(false);
  const [lastHeartbeatAt, setLastHeartbeatAt] = useState(null);
  const listenersRef = useRef(new Set());
  const prevStatusRef = useRef(null);

  const subscribe = useCallback((fn) => {
    listenersRef.current.add(fn);
    return () => listenersRef.current.delete(fn);
  }, []);

  useEffect(() => {
    if (!isAuthenticated) {
      prevStatusRef.current = null;
      return undefined;
    }

    let ws = null;
    let timer = null;
    let attempt = 0;
    let cancelled = false;

    function scheduleReconnect() {
      if (cancelled) return;
      const delay = Math.min(30000, 2000 * 2 ** attempt) + Math.floor(Math.random() * 500);
      attempt += 1;
      timer = window.setTimeout(connect, delay);
    }

    async function connect() {
      if (cancelled) return;
      let ticket = null;
      try {
        const res = await apiRequest("/api/auth/ws-ticket", { method: "POST" });
        ticket = res?.ticket || null;
      } catch (err) {
        if (cancelled) return;
        if (err?.status === 401 || err?.status === 403) return;
        scheduleReconnect();
        return;
      }
      if (cancelled) return;
      if (!ticket) {
        scheduleReconnect();
        return;
      }
      const url = `${getWsBaseUrl()}/ws/ui?ticket=${encodeURIComponent(ticket)}`;
      ws = new WebSocket(url);

      ws.onopen = () => {
        attempt = 0;
        setWsConnected(true);
      };

      ws.onmessage = (event) => {
        let msg;
        try {
          msg = JSON.parse(event.data);
        } catch {
          return;
        }
        if (!msg || typeof msg !== "object") return;
        if (msg.type === "runner.status") {
          const nextStatus = msg.status || "offline";
          if (prevStatusRef.current !== null && prevStatusRef.current !== nextStatus) {
            if (nextStatus === "online") {
              toast.success("Local Docker runner is online", { id: "runner-status" });
            } else if (nextStatus === "docker_unhealthy") {
              toast.error("Local Docker runner reported unhealthy Docker daemon", { id: "runner-status" });
            } else {
              toast.error("Local Docker runner went offline", { id: "runner-status" });
            }
          }
          prevStatusRef.current = nextStatus;
          setRunnerStatus(nextStatus);
          setLastHeartbeatAt(msg.last_heartbeat_at || null);
        }
        listenersRef.current.forEach((fn) => {
          try {
            fn(msg);
          } catch (err) {
            console.error("WebSocket listener error:", err);
          }
        });
      };

      ws.onclose = (event) => {
        setWsConnected(false);
        if (cancelled) return;
        if (event?.code === 1008 || event?.code === 4401 || event?.code === 4403) return;
        scheduleReconnect();
      };

      ws.onerror = () => {
        ws.close();
      };
    }

    connect();
    return () => {
      cancelled = true;
      if (timer) window.clearTimeout(timer);
      if (ws) ws.close();
    };
  }, [isAuthenticated]);

  return (
    <RunnerStatusContext.Provider
      value={{
        runnerStatus: isAuthenticated ? runnerStatus : "offline",
        wsConnected: isAuthenticated && wsConnected,
        lastHeartbeatAt,
        subscribe,
      }}
    >
      {children}
    </RunnerStatusContext.Provider>
  );
}

export function useRunnerStatus() {
  const ctx = useContext(RunnerStatusContext);
  if (!ctx) throw new Error("useRunnerStatus must be used inside <RunnerStatusProvider>");
  return ctx;
}
