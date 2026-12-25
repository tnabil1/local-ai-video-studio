import type { Job } from "../api";

export interface Conversation { id: string; titre: string; jobs: Job[]; derniere: string }

/** jobs : du plus récent au plus ancien. Les messages d'une conversation sont rendus dans l'ordre chronologique. */
export function regrouper(jobs: Job[], liens: Record<string, string>): Conversation[] {
  const m = new Map<string, Job[]>();
  for (const j of jobs) { const id = liens[j.id] ?? j.id; m.set(id, [j, ...(m.get(id) ?? [])]); }
  return [...m].map(([id, js]) => ({ id, jobs: js, titre: js[0].title || "Sans titre", derniere: js[js.length - 1].created_at }))
    .sort((a, b) => b.derniere.localeCompare(a.derniere));
}

export function periode(iso: string, maintenant = new Date()): string {
  const jour = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const d = new Date(iso);
  const ecart = Math.round((jour(maintenant) - jour(d)) / 86_400_000);
  if (ecart <= 0) return "Aujourd'hui";
  if (ecart === 1) return "Hier";
  if (ecart <= 7) return "7 derniers jours";
  if (ecart <= 30) return "30 derniers jours";
  const s = d.toLocaleDateString("fr-FR", { month: "long", year: "numeric" });
  return s[0].toUpperCase() + s.slice(1);
}
