import type { JobStatus, Mode, VideoModel } from "./api";

export const STATUS_LABEL: Record<JobStatus, string> = {
  queued: "En attente", running: "En cours", succeeded: "Terminée", failed: "Échec", cancelled: "Annulée", interrupted: "Interrompue",
};
export const MODE_LABEL: Record<Mode, string> = { rapide: "rapide", standard: "standard", qualite: "qualité" };

/** Noms neutres affichés dans l'interface. Les noms réels et les licences figurent sur la page « Modèles installés ». */
export const MODELE: Record<VideoModel, { nom: string; description: string }> = {
  ltx25: { nom: "Polyvalent", description: "Rapide, avec le son et la synchronisation des lèvres. Jusqu'à 20 s." },
  wan22: { nom: "Détaillé", description: "Images plus fines, calcul environ 4 fois plus long, sans son d'origine. Jusqu'à 5 s." },
};

/** Remplace, dans les textes venus du backend, les noms techniques par ceux de l'interface. */
export function neutre(t: string): string {
  return t.replace(/ \((Qwen3-TTS|ACE-Step|Stable Audio)\)/g, "")
    .replace(/LTX-2\.5/g, MODELE.ltx25.nom).replace(/Wan 2\.2/g, MODELE.wan22.nom);
}

export function duree(s: number): string {
  if (s < 60) return `${Math.round(s)} s`;
  const total = Math.round(s), m = Math.floor(total / 60), r = total % 60;
  return r ? `${m} min ${r} s` : `${m} min`;
}

export const nombre = (n: number, d?: number) => (d === undefined ? n.toString() : n.toFixed(d)).replace(".", ",");
export const go = (Mo: number) => nombre(Mo / 1024, 1);
