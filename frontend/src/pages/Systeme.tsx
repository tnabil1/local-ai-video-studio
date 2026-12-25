import { useEffect, useState, type ReactNode } from "react";
import { api, type SystemInfo } from "../api";
import { go, neutre, nombre } from "../format";
import { useLive } from "../live";

const Ligne = ({ nom, children }: { nom: string; children: ReactNode }) => (
  <div className="flex justify-between gap-6 border-b border-trait py-2.5"><dt className="text-doux">{nom}</dt><dd className="text-right tabular-nums">{children}</dd></div>
);

export function Systeme() {
  const { gpu: direct, jobs, connected } = useLive();
  const [sys, setSys] = useState<SystemInfo | null>(null);
  const [sante, setSante] = useState<{ version: string; engine_running: boolean } | null>(null);
  useEffect(() => {
    const charger = () => { api.system().then(setSys).catch(() => setSys(null)); api.health().then(setSante).catch(() => setSante(null)); };
    charger();
    const t = window.setInterval(charger, 5000);
    return () => window.clearInterval(t);
  }, []);
  const gpu = direct ?? sys?.gpu;
  const encours = jobs.find((j) => j.status === "running");
  const attente = jobs.filter((j) => j.status === "queued").length;
  const finies = jobs.filter((j) => j.status === "succeeded");
  return (
    <>
      <h1 className="mb-6 text-2xl font-semibold">État du système</h1>
      <dl className="text-[15px]">
        {gpu?.available ? (<>
          <Ligne nom="Carte graphique">{gpu.name}</Ligne>
          <Ligne nom="Mémoire vidéo">{go(gpu.vram_used_mib ?? 0)} sur {go(gpu.vram_total_mib ?? 0)} Go</Ligne>
          <Ligne nom="Température">{gpu.temperature_c ?? "?"} °C</Ligne>
          <Ligne nom="Puissance">{gpu.power_w != null ? `${Math.round(gpu.power_w)} W` : "non mesurée"}</Ligne>
          <Ligne nom="Charge">{gpu.utilization_pct ?? "?"} %</Ligne>
        </>) : <Ligne nom="Carte graphique">non détectée</Ligne>}
        <Ligne nom="Génération en cours">{encours ? `${encours.title}, ${neutre(encours.step ?? "préparation")}, ${Math.round(encours.progress * 100)} %` : "aucune"}</Ligne>
        <Ligne nom="En attente">{attente}</Ligne>
        <Ligne nom="Studio">{sante ? `version ${sante.version}` : "ne répond pas"}</Ligne>
        <Ligne nom="Suivi en direct">{connected ? "connecté" : "reconnexion en cours"}</Ligne>
        <Ligne nom="Moteur vidéo">{sante?.engine_running ? "démarré" : "arrêté, démarre à la prochaine génération"}</Ligne>
        {sys?.disks.map((d) => <Ligne key={d.path} nom={`Espace libre, ${d.path}`}>{d.free_gb != null ? `${nombre(d.free_gb)} Go` : "inaccessible"}</Ligne>)}
        <Ligne nom="Vidéos terminées">{finies.length}</Ligne>
        <Ligne nom="Temps de calcul cumulé">{Math.round(finies.reduce((s, j) => s + (j.result?.elapsed_s ?? 0), 0) / 60)} min</Ligne>
      </dl>
    </>
  );
}
