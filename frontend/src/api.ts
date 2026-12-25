// Client de l'API locale (même origine en production, proxy Vite en développement).

export type VideoModel = "ltx25" | "wan22";
export type Mode = "rapide" | "standard" | "qualite";
export type Aspect = "16:9" | "9:16";
export type AudioMode = "natif" | "dialogue" | "aucun";
export type JobStatus = "queued" | "running" | "succeeded" | "failed" | "cancelled" | "interrupted";

export interface DialogueLine { character: string; text: string }

export interface GenerationCreate {
  video_model: VideoModel;
  title?: string;
  prompt: string;
  negative_prompt?: string | null;
  mode: Mode;
  aspect: Aspect;
  resolution: string;
  duration_s: number;
  seed?: number | null;
  audio_mode: AudioMode;
  end_silence: boolean;
  voices: Record<string, string>;
  dialogue: DialogueLine[];
  music: { prompt: string; volume: number } | null;
  ambience: { prompt: string; volume: number } | null;
  voice_volume: number;
}

export interface Resolution { id: string; label: string; width: number; height: number }
export interface ModeInfo { id: Mode; label: string; description: string; resolutions: Record<Aspect, Resolution[]>; default_resolution: Record<Aspect, string> }
export interface ModelPreset {
  id: VideoModel; label: string; description: string; license: string; fps: number; max_duration: number;
  audio_modes: AudioMode[]; modes: ModeInfo[];
}
export interface Presets {
  duration_min: number;
  aspects: Aspect[];
  models: ModelPreset[];
  audio_modes: { id: AudioMode; label: string; description: string }[];
}

export interface Estimate { width: number; height: number; frames: number; duration_s: number; seconds: number; vram_gb: number; risk: "normal" | "eleve" | "tres_eleve"; note: string }

export interface Stat { max: number; avg: number }
export interface Track { id: string; label: string; volume: number }
export interface JobResult {
  video_url: string; video_model?: VideoModel; fps?: number; tracks?: Track[]; mix_version?: number; subtitles_url: string | null; seed: number; width: number; height: number; frames: number; elapsed_s: number;
  media: { size_mb: number; duration_s: number; width: number; height: number; fps: string; video_codec: string; audio: { codec: string; sample_rate: string; channels: number }[] };
  gpu: { n: number; vram_used_mib: Stat | null; temperature_c: Stat | null; power_w: Stat | null };
  dialogue: { personnage: string; texte: string; debut_s: number; fin_s: number }[] | null;
}
export interface Job {
  id: string; title: string | null; status: JobStatus; step: string | null; progress: number; message: string | null;
  created_at: string; started_at: string | null; finished_at: string | null;
  params: GenerationCreate; estimate: Estimate | null; result: JobResult | null; error: string | null; queue_position: number | null;
}

export interface Gpu { available: boolean; name?: string; vram_total_mib?: number; vram_used_mib?: number; temperature_c?: number; utilization_pct?: number; power_w?: number | null }
export interface SystemInfo { gpu: Gpu; disks: { path: string; free_gb: number | null; total_gb?: number }[]; queue: { waiting: number; running: string | null } }
export interface ModelInfo { id: string; name: string; category: string; status: "installed" | "partial" | "missing"; license: string; license_note: string; used_for: string[]; size_gb: number | null; install: string }
export interface ModelsResponse { models: ModelInfo[]; capabilities: { features: Record<string, boolean>; reasons: Record<string, string>; note?: string } }

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, { headers: { "Content-Type": "application/json" }, ...init });
  } catch {
    throw new ApiError(0, "Le backend ne répond pas. Lancez scripts\\lancer_studio.ps1.");
  }
  if (!r.ok) {
    let msg = `Erreur ${r.status}`;
    try {
      const body = await r.json();
      if (typeof body.detail === "string") msg = body.detail;
      else if (Array.isArray(body.detail)) msg = body.detail.map((d: { msg: string }) => d.msg.replace(/^Value error, /, "")).join(" ");
    } catch { /* corps non JSON */ }
    throw new ApiError(r.status, msg);
  }
  return r.json() as Promise<T>;
}

export const api = {
  presets: () => call<Presets>("/api/presets"),
  models: () => call<ModelsResponse>("/api/models"),
  system: () => call<SystemInfo>("/api/system"),
  health: () => call<{ status: string; version: string; engine: string; engine_running: boolean }>("/api/health"),
  estimate: (b: GenerationCreate) => call<Estimate>("/api/estimate", { method: "POST", body: JSON.stringify(b) }),
  create: (b: GenerationCreate) => call<Job>("/api/generations", { method: "POST", body: JSON.stringify(b) }),
  list: (limit = 200) => call<Job[]>(`/api/generations?limit=${limit}`),
  cancel: (id: string) => call<{ result: string }>(`/api/generations/${id}/cancel`, { method: "POST" }),
  retry: (id: string) => call<Job>(`/api/generations/${id}/retry`, { method: "POST" }),
  mix: (id: string, volumes: Record<string, number>) => call<Job>(`/api/generations/${id}/mix`, { method: "POST", body: JSON.stringify({ volumes }) }),
};
