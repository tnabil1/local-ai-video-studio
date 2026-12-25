import { useEffect, useLayoutEffect, useRef, useState } from "react";
import type { Brouillon } from "../etat/brouillon";
import { duree, nombre } from "../format";
import { IEnvoi, IPlus, IReglages } from "./Icones";
import { Reglages } from "./Reglages";

const MAX = 4000;

/** Barre de saisie : fichier texte à gauche, description au centre, réglages et envoi à droite. */
export function Saisie({ b, envoyer, accueil }: { b: Brouillon; envoyer: () => void; accueil: boolean }) {
  const zone = useRef<HTMLTextAreaElement>(null);
  const fichier = useRef<HTMLInputElement>(null);
  const [reglages, setReglages] = useState(false);

  useLayoutEffect(() => {
    const t = zone.current;
    if (!t) return;
    t.style.height = "auto";
    t.style.height = `${Math.min(t.scrollHeight, 200)}px`;
  }, [b.prompt, accueil]);
  useEffect(() => { if (matchMedia("(pointer: fine)").matches) zone.current?.focus(); }, [accueil]);

  const importer = async (f: File | undefined) => {
    if (!f) return;
    b.setErreur(null);
    if (f.size > 200_000) { b.setErreur(`« ${f.name} » est trop volumineux.`); return; }
    const texte = (await f.text()).trim();
    const total = b.prompt.trim() ? `${b.prompt.trimEnd()}\n\n${texte}` : texte;
    if (!texte) b.setErreur(`« ${f.name} » est vide.`);
    else if (total.length > MAX) b.setErreur(`Avec « ${f.name} », la description dépasserait ${MAX} caractères.`);
    else { b.setPrompt(total); zone.current?.focus(); }
  };
  const lancer = () => { if (b.valid && !b.sending) { setReglages(false); envoyer(); } };

  const e = b.estimate;
  let info = b.resume;
  if (b.reglagesInvalides.length && (b.prompt.trim() || reglages)) info = b.reglagesInvalides[0];
  else if (b.prompt.trim() && b.promptCourt) info = "Décrivez la scène en 10 caractères ou plus.";
  else if (e) info = `${b.resume}. Environ ${duree(e.seconds)} de calcul pour ${nombre(e.duration_s)} s de vidéo.${e.risk === "normal" ? "" : ` ${e.risk === "eleve" ? "Rendu plus lourd que ceux déjà mesurés." : "Risque d'échec par manque de mémoire."}`}`;

  const panneau = reglages && <Reglages b={b} fermer={() => setReglages(false)} />;
  return (
    <div className="mx-auto w-full max-w-[800px]">
      {!accueil && panneau && <div className="mb-2">{panneau}</div>}
      <form onSubmit={(ev) => { ev.preventDefault(); lancer(); }}
        className="flex items-end gap-1 rounded-[24px] border border-trait bg-saisie p-1.5 shadow-[0_1px_4px_rgb(0_0_0/0.05)] transition-[border-color,box-shadow] focus-within:border-doux/60 focus-within:shadow-[0_2px_8px_rgb(0_0_0/0.07)] hover:border-doux/50">
        <input ref={fichier} type="file" accept=".txt,.md,text/plain,text/markdown" className="hidden" tabIndex={-1}
          onChange={(ev) => { importer(ev.target.files?.[0]); ev.target.value = ""; }} />
        <button type="button" className="bouton-icone rounded-full" aria-label="Ajouter un fichier texte" title="Ajouter un fichier texte (.txt, .md)" onClick={() => fichier.current?.click()}><IPlus /></button>
        <textarea ref={zone} rows={1} maxLength={MAX} value={b.prompt} aria-label="Description de la vidéo" placeholder="Décrivez votre vidéo"
          onChange={(ev) => b.setPrompt(ev.target.value)}
          onKeyDown={(ev) => { if (ev.key === "Enter" && !ev.shiftKey && !ev.nativeEvent.isComposing) { ev.preventDefault(); lancer(); } }}
          className="min-w-0 flex-1 resize-none bg-transparent px-1.5 py-1.5 leading-6 outline-none placeholder:text-doux" />
        <button type="button" className={`bouton-icone rounded-full ${reglages ? "bg-survol text-texte" : ""}`} aria-label="Réglages de la vidéo" title="Réglages" aria-expanded={reglages} onClick={() => setReglages(!reglages)}><IReglages /></button>
        <button type="submit" aria-label="Générer la vidéo" title="Générer la vidéo" disabled={!b.valid || b.sending}
          className="inline-flex size-9 shrink-0 items-center justify-center rounded-full bg-plein text-sur-plein transition-opacity hover:opacity-80 disabled:opacity-25"><IEnvoi /></button>
      </form>
      <p className={`mt-2 px-4 text-center text-[13px] leading-snug ${b.erreur ? "text-alerte" : "text-doux"}`} role={b.erreur ? "alert" : undefined}>{b.erreur ?? info}</p>
      {accueil && panneau && <div className="mt-3">{panneau}</div>}
    </div>
  );
}
