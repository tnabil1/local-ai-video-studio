import { useEffect, useState } from "react";
import { api, type ModelsResponse } from "../api";
import { MODELE, nombre } from "../format";

const ETAT = { installed: "Installé", partial: "Incomplet", missing: "Absent" } as const;
const USAGE: Record<string, string> = {
  "ltx25:rapide": `${MODELE.ltx25.nom} rapide`, "ltx25:standard": `${MODELE.ltx25.nom} standard`, "wan22:qualite": MODELE.wan22.nom,
  dialogue: "dialogues", music: "musique", ambience: "ambiance et bruitages",
};

/** Seule page qui affiche les noms réels des modèles : ils sont nécessaires pour les licences et l'installation. */
export function Modeles() {
  const [data, setData] = useState<ModelsResponse | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { api.models().then(setData).catch((e) => setErr((e as Error).message)); }, []);
  return (
    <>
      <h1 className="mb-2 text-2xl font-semibold">Modèles installés</h1>
      <p className="mb-6 text-[15px] text-doux">Une option dont le modèle manque est désactivée. Le script indiqué l'installe.</p>
      {err && <p role="alert" className="text-alerte">{err}</p>}
      {!data && !err && <p className="text-doux">Vérification des fichiers</p>}
      <ul>
        {data?.models.map((m) => (
          <li key={m.id} className="border-b border-trait py-4 text-[15px]">
            <div className="flex justify-between gap-6"><span className="font-medium">{m.name}</span><span className={m.status === "installed" ? "text-doux" : "text-alerte"}>{ETAT[m.status]}</span></div>
            <p className="mt-1 text-sm text-doux">Sert à : {m.used_for.map((u) => USAGE[u] ?? u).join(", ")}{m.size_gb != null ? `. ${nombre(m.size_gb)} Go` : ""}.</p>
            <p className="text-sm text-doux">{m.license}. {m.license_note}</p>
            {m.status !== "installed" && <p className="mt-1 text-sm">Installation : <code className="font-mono text-[13px]">{m.install}</code></p>}
          </li>
        ))}
      </ul>
      {data && Object.entries(data.capabilities.reasons).length > 0 && (
        <ul className="mt-6 space-y-1 text-sm text-alerte">{Object.entries(data.capabilities.reasons).map(([k, v]) => <li key={k}>{USAGE[k] ?? k} : {v}</li>)}</ul>
      )}
    </>
  );
}
