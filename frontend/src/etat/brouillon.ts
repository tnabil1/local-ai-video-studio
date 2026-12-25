// Contenu de la barre de saisie : description, réglages, validation et estimation.
import { useEffect, useMemo, useState } from "react";
import { api, type Aspect, type AudioMode, type Estimate, type GenerationCreate, type Mode, type ModelsResponse, type Presets, type VideoModel } from "../api";
import { MODELE, MODE_LABEL, nombre } from "../format";

export interface Personnage { name: string; voice: string }
export interface Replique { character: string; text: string }

export function useBrouillon(connecte: boolean) {
  const [presets, setPresets] = useState<Presets | null>(null);
  const [models, setModels] = useState<ModelsResponse | null>(null);
  const [videoModel, setVideoModel] = useState<VideoModel>("ltx25");
  const [title, setTitle] = useState("");
  const [prompt, setPrompt] = useState("");
  const [mode, setMode] = useState<Mode>("standard");
  const [aspect, setAspect] = useState<Aspect>("16:9");
  const [resolution, setResolution] = useState("1280x704");
  const [duration, setDuration] = useState(5);
  const [audioMode, setAudioMode] = useState<AudioMode>("natif");
  const [endSilence, setEndSilence] = useState(true);
  const [seed, setSeed] = useState("");
  const [characters, setCharacters] = useState<Personnage[]>([]);
  const [lines, setLines] = useState<Replique[]>([]);
  const [musicOn, setMusicOn] = useState(false);
  const [musicPrompt, setMusicPrompt] = useState("");
  const [ambOn, setAmbOn] = useState(false);
  const [ambPrompt, setAmbPrompt] = useState("");
  const [estimate, setEstimate] = useState<Estimate | null>(null);
  const [sending, setSending] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);

  // Rechargé à chaque reconnexion : le backend peut démarrer après la page.
  useEffect(() => {
    Promise.all([api.presets(), api.models()]).then(([p, m]) => { setPresets(p); setModels(m); }).catch(() => { /* bandeau « backend arrêté » */ });
  }, [connecte]);

  const caps = models?.capabilities.features;
  const reasons = models?.capabilities.reasons ?? {};
  const modelInfo = presets?.models.find((m) => m.id === videoModel);
  const modeInfo = modelInfo?.modes.find((m) => m.id === mode);
  const resolutions = modeInfo?.resolutions[aspect] ?? [];
  const maxDuration = modelInfo?.max_duration ?? 20;

  // Quand le modèle change, on remet des valeurs qui existent pour lui.
  useEffect(() => {
    if (!modelInfo) return;
    if (!modelInfo.modes.some((m) => m.id === mode)) setMode(modelInfo.modes[modelInfo.modes.length - 1].id);
    if (!modelInfo.audio_modes.includes(audioMode)) setAudioMode(modelInfo.audio_modes[0]);
    if (duration > modelInfo.max_duration) setDuration(modelInfo.max_duration);
  }, [modelInfo, mode, audioMode, duration]);
  useEffect(() => {
    if (modeInfo && !modeInfo.resolutions[aspect].some((r) => r.id === resolution)) setResolution(modeInfo.default_resolution[aspect]);
  }, [modeInfo, aspect, resolution]);

  const body: GenerationCreate = useMemo(() => ({
    video_model: videoModel, title: title.trim() || undefined, prompt: prompt.trim(), mode, aspect, resolution, duration_s: duration,
    seed: seed.trim() === "" ? null : Number(seed), audio_mode: audioMode, end_silence: audioMode === "natif" && endSilence,
    voices: Object.fromEntries(characters.filter((c) => c.name.trim()).map((c) => [c.name.trim(), c.voice.trim()])),
    dialogue: audioMode === "dialogue" ? lines.filter((l) => l.text.trim()).map((l) => ({ character: l.character, text: l.text.trim() })) : [],
    music: musicOn && musicPrompt.trim().length >= 3 ? { prompt: musicPrompt.trim(), volume: 0.3 } : null,
    ambience: ambOn && ambPrompt.trim().length >= 3 ? { prompt: ambPrompt.trim(), volume: 0.5 } : null,
    voice_volume: 1.0,
  }), [videoModel, title, prompt, mode, aspect, resolution, duration, seed, audioMode, endSilence, characters, lines, musicOn, musicPrompt, ambOn, ambPrompt]);

  const feature = `${videoModel}:${mode}`;
  const reglagesInvalides: string[] = [];
  if (body.seed != null && (!Number.isInteger(body.seed) || body.seed < 0)) reglagesInvalides.push("La graine doit être un entier positif.");
  if (audioMode === "dialogue") {
    if (!characters.some((c) => c.name.trim())) reglagesInvalides.push("Ajoutez au moins un personnage.");
    if (characters.some((c) => c.name.trim() && !c.voice.trim())) reglagesInvalides.push("Décrivez la voix de chaque personnage.");
    if (body.dialogue.length === 0) reglagesInvalides.push("Écrivez au moins une réplique.");
    if (body.dialogue.some((l) => !body.voices[l.character])) reglagesInvalides.push("Attribuez chaque réplique à un personnage.");
  }
  if (musicOn && !body.music) reglagesInvalides.push("Décrivez la musique (au moins 3 caractères).");
  if (ambOn && !body.ambience) reglagesInvalides.push("Décrivez l'ambiance (au moins 3 caractères).");
  if (caps && !caps[feature]) reglagesInvalides.push(reasons[feature] ?? "Ce mode n'est pas disponible.");
  for (const [on, f] of [[audioMode === "dialogue", "dialogue"], [musicOn, "music"], [ambOn, "ambience"]] as const)
    if (on && caps && !caps[f]) reglagesInvalides.push(reasons[f] ?? "Option indisponible.");
  const promptCourt = body.prompt.length < 10;
  const valid = !!presets && !promptCourt && reglagesInvalides.length === 0;

  useEffect(() => {
    setEstimate(null);
    if (!valid) return;
    let actif = true;
    const t = window.setTimeout(() => { api.estimate(body).then((e) => { if (actif) setEstimate(e); }).catch(() => { /* estimation facultative */ }); }, 400);
    return () => { actif = false; window.clearTimeout(t); };
  }, [body, valid]);

  const envoyer = async () => {
    if (!valid || sending) return null;
    setSending(true); setErreur(null);
    try { const j = await api.create(body); setPrompt(""); setTitle(""); setLines([]); return j; }
    catch (e) { setErreur((e as Error).message); return null; }
    finally { setSending(false); }
  };

  const son = audioMode === "dialogue" ? `dialogue (${body.dialogue.length} réplique${body.dialogue.length > 1 ? "s" : ""})`
    : `${nombre(duration)} s, ${audioMode === "natif" ? "son d'origine" : "sans son d'origine"}`;
  const resume = [`${MODELE[videoModel].nom} ${MODE_LABEL[mode]}`, resolution.replace("x", "×"), son, musicOn && "musique", ambOn && "ambiance"].filter(Boolean).join(", ");

  return {
    presets, caps, reasons, modelInfo, modeInfo, resolutions, maxDuration, estimate, sending, erreur, setErreur, valid, promptCourt, reglagesInvalides, resume, envoyer,
    videoModel, setVideoModel, title, setTitle, prompt, setPrompt, mode, setMode, aspect, setAspect, resolution, setResolution, duration, setDuration,
    audioMode, setAudioMode, endSilence, setEndSilence, seed, setSeed, characters, setCharacters, lines, setLines,
    musicOn, setMusicOn, musicPrompt, setMusicPrompt, ambOn, setAmbOn, ambPrompt, setAmbPrompt,
  };
}
export type Brouillon = ReturnType<typeof useBrouillon>;
