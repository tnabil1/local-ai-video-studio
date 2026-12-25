// État temps réel partagé : générations et GPU, alimentés par le WebSocket /ws.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { api, type Gpu, type Job } from "./api";

interface LiveState {
  jobs: Job[];
  gpu: Gpu | null;
  connected: boolean;
  backendDown: boolean;
  loaded: boolean;
  upsert: (j: Job) => void;
  refresh: () => Promise<void>;
}

const Ctx = createContext<LiveState | null>(null);

export function LiveProvider({ children }: { children: ReactNode }) {
  const [jobs, setJobs] = useState<Record<string, Job>>({});
  const [gpu, setGpu] = useState<Gpu | null>(null);
  const [connected, setConnected] = useState(false);
  const [backendDown, setBackendDown] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const retry = useRef(1000);

  const upsert = useCallback((j: Job) => setJobs((m) => ({ ...m, [j.id]: j })), []);
  const refresh = useCallback(async () => {
    try {
      const list = await api.list();
      setJobs(Object.fromEntries(list.map((j) => [j.id, j])));
      setBackendDown(false);
      setLoaded(true);
      const sys = await api.system();
      setGpu(sys.gpu);
    } catch {
      setBackendDown(true);
    }
  }, []);

  useEffect(() => {
    let ws: WebSocket | null = null;
    let timer: number | undefined;
    let closed = false;
    const connect = () => {
      const proto = location.protocol === "https:" ? "wss" : "ws";
      ws = new WebSocket(`${proto}://${location.host}/ws`);
      ws.onopen = () => { setConnected(true); retry.current = 1000; refresh(); };
      ws.onclose = () => {
        setConnected(false);
        if (!closed) { timer = window.setTimeout(connect, retry.current); retry.current = Math.min(retry.current * 2, 10000); }
      };
      ws.onmessage = (e) => {
        const ev = JSON.parse(e.data);
        if (ev.type === "job") upsert(ev.job);
        else if (ev.type === "gpu") setGpu(ev.gpu);
        else if (ev.type === "progress")
          setJobs((m) => (m[ev.job_id] ? { ...m, [ev.job_id]: { ...m[ev.job_id], step: ev.step, progress: ev.progress } } : m));
      };
    };
    refresh();
    connect();
    const poll = window.setInterval(async () => {
      try { setGpu((await api.system()).gpu); } catch { /* backend absent */ }
    }, 5000);
    return () => { closed = true; ws?.close(); window.clearTimeout(timer); window.clearInterval(poll); };
  }, [refresh, upsert]);

  const sorted = useMemo(() => Object.values(jobs).sort((a, b) => b.created_at.localeCompare(a.created_at)), [jobs]);
  return <Ctx.Provider value={{ jobs: sorted, gpu, connected, backendDown, loaded, upsert, refresh }}>{children}</Ctx.Provider>;
}

export function useLive() {
  const v = useContext(Ctx);
  if (!v) throw new Error("useLive hors LiveProvider");
  return v;
}
