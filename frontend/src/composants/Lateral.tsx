import { useState } from "react";
import type { JobStatus } from "../api";
import { periode, type Conversation } from "../etat/conversations";
import { ecrire, lire, type Theme } from "../etat/stockage";
import { STATUS_LABEL } from "../format";
import { useLive } from "../live";
import { ICoche, INouveau, IPanneau, IRecherche } from "./Icones";
import { Menu } from "./Menu";

const FILTRES: { id: string; label: string; ok: (s: JobStatus) => boolean }[] = [
  { id: "toutes", label: "Toutes", ok: () => true },
  { id: "terminees", label: "Terminées", ok: (s) => s === "succeeded" },
  { id: "actives", label: "En cours ou en attente", ok: (s) => s === "running" || s === "queued" },
  { id: "echecs", label: "Échecs et interruptions", ok: (s) => s === "failed" || s === "interrupted" || s === "cancelled" },
];
const sansAccent = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

export function Lateral({ ouvert, basculer, conversations, active, page, theme, setTheme, suivre }: {
  ouvert: boolean; basculer: () => void; conversations: Conversation[]; active: string | null; page: string; theme: Theme; setTheme: (t: Theme) => void; suivre: () => void;
}) {
  const { connected, backendDown, loaded } = useLive();
  const [q, setQ] = useState("");
  const [filtre, setFiltre] = useState("toutes");
  const [nom, setNom] = useState<string>(() => lire("lais.nom", ""));
  const f = FILTRES.find((x) => x.id === filtre)!;
  const liste = conversations.filter((c) => c.jobs.some((j) => f.ok(j.status))
    && (!q.trim() || sansAccent([c.titre, ...c.jobs.map((j) => j.params.prompt)].join(" ")).includes(sansAccent(q.trim()))));
  const groupes: [string, Conversation[]][] = [];
  for (const c of liste) {
    const p = periode(c.derniere);
    if (groupes.at(-1)?.[0] === p) groupes.at(-1)![1].push(c); else groupes.push([p, [c]]);
  }
  const affiche = nom.trim() || "Profil local";
  const entree = "flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm transition-colors hover:bg-survol";

  return (
    <>
      {ouvert && <div className="fixed inset-0 z-30 bg-black/40 md:hidden" onClick={basculer} aria-hidden="true" />}
      <aside inert={!ouvert} aria-label="Conversations"
        className={`fixed inset-y-0 left-0 z-40 shrink-0 overflow-hidden bg-lateral transition-[width] duration-200 ease-out md:static ${ouvert ? "w-[260px]" : "w-0"}`}>
        <div className="flex h-full w-[260px] flex-col border-r border-trait">
          <div className="flex h-13 items-center justify-between pr-2 pl-4.5">
            <span className="text-sm font-semibold">Conversations</span>
            <button className="bouton-icone" aria-label="Réduire la barre latérale" title="Réduire" onClick={basculer}><IPanneau /></button>
          </div>
          <div className="space-y-1 px-2 pb-2">
            <a href="#/" onClick={suivre} className={`${entree} ${page === "accueil" ? "bg-survol" : ""}`}><INouveau taille={18} />Nouvelle conversation</a>
            <label className="flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm transition-colors focus-within:bg-survol hover:bg-survol">
              <IRecherche taille={18} />
              <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Rechercher" aria-label="Rechercher une conversation" className="w-full min-w-0 bg-transparent outline-none placeholder:text-texte" />
            </label>
            <label className="block px-2.5 pt-1">
              <span className="sr-only">Afficher</span>
              <select value={filtre} onChange={(e) => setFiltre(e.target.value)} className="-ml-1 w-full rounded bg-lateral text-[13px] text-doux hover:text-texte">
                {FILTRES.map((x) => <option key={x.id} value={x.id}>{x.label} ({conversations.filter((c) => c.jobs.some((j) => x.ok(j.status))).length})</option>)}
              </select>
            </label>
          </div>

          <nav className="min-h-0 flex-1 overflow-y-auto px-2 pb-4" aria-label="Historique">
            {loaded && liste.length === 0 && <p className="px-2.5 pt-3 text-[13px] text-doux">{conversations.length ? "Aucun résultat." : "Vos vidéos apparaîtront ici."}</p>}
            {groupes.map(([p, cs]) => (
              <section key={p} className="pt-4">
                <h2 className="px-2.5 pb-1 text-xs font-medium text-doux">{p}</h2>
                <ul>
                  {cs.map((c) => {
                    const d = c.jobs[c.jobs.length - 1];
                    return (
                      <li key={c.id}>
                        <a href={`#/c/${c.id}`} onClick={suivre} title={c.titre} aria-current={active === c.id ? "page" : undefined}
                          className={`flex items-center gap-2 rounded-lg px-2.5 py-1.5 text-sm transition-colors hover:bg-survol ${active === c.id ? "bg-survol" : ""}`}>
                          <span className="min-w-0 flex-1 truncate">{c.titre}</span>
                          {d.status !== "succeeded" && <span className="shrink-0 text-xs text-doux tabular-nums">{d.status === "running" ? `${Math.round(d.progress * 100)} %` : STATUS_LABEL[d.status]}</span>}
                        </a>
                      </li>
                    );
                  })}
                </ul>
              </section>
            ))}
          </nav>

          <div className="border-t border-trait p-2">
            <Menu haut label={`Profil : ${affiche}`} classeBouton="flex w-[243px] items-center gap-2.5 rounded-lg p-2 text-left text-sm transition-colors hover:bg-survol"
              bouton={<>
                <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-plein text-[13px] font-medium text-sur-plein" aria-hidden="true">{affiche[0].toUpperCase()}</span>
                <span className="min-w-0"><span className="block truncate leading-tight">{affiche}</span>
                  <span className="block text-xs text-doux">{backendDown ? "Studio arrêté" : connected ? "Studio connecté" : "Connexion en cours"}</span></span>
              </>}>
              {(fermer) => (
                <div className="w-[230px] text-sm">
                  <label className="block px-2.5 pt-1.5 pb-2"><span className="mb-1 block text-xs text-doux">Nom affiché</span>
                    <input className="champ py-1.5 text-sm" maxLength={40} value={nom} placeholder="Votre nom" onChange={(e) => { setNom(e.target.value); ecrire("lais.nom", e.target.value); }} /></label>
                  <p className="px-2.5 pt-1 text-xs text-doux">Thème</p>
                  {([["clair", "Clair"], ["sombre", "Sombre"], ["systeme", "Comme le système"]] as const).map(([t, l]) => (
                    <button key={t} aria-pressed={theme === t} className={`${entree} w-full justify-between py-1.5`} onClick={() => setTheme(t)}>{l}{theme === t && <ICoche taille={16} />}</button>
                  ))}
                  <hr className="my-1.5 border-trait" />
                  <a href="#/systeme" className={`${entree} py-1.5`} onClick={() => { fermer(); suivre(); }}>État du système</a>
                  <a href="#/modeles" className={`${entree} py-1.5`} onClick={() => { fermer(); suivre(); }}>Modèles installés</a>
                </div>
              )}
            </Menu>
          </div>
        </div>
      </aside>
    </>
  );
}
