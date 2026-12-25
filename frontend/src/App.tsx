import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Echange } from "./composants/Echange";
import { IChevron, ICoche, ILune, INouveau, IPanneau, ISoleil } from "./composants/Icones";
import { Lateral } from "./composants/Lateral";
import { Menu } from "./composants/Menu";
import { Saisie } from "./composants/Saisie";
import { useBrouillon } from "./etat/brouillon";
import { regrouper } from "./etat/conversations";
import { ecrire, lire, useRattachements, useTheme } from "./etat/stockage";
import { MODELE } from "./format";
import { useLive } from "./live";
import { Modeles } from "./pages/Modeles";
import { Systeme } from "./pages/Systeme";

type Route = { page: "accueil" | "conversation" | "systeme" | "modeles"; id: string | null };
function lireRoute(): Route {
  const h = location.hash.replace(/^#\//, "");
  if (h.startsWith("c/")) return { page: "conversation", id: h.slice(2) };
  if (h === "systeme" || h === "tableau") return { page: "systeme", id: null };
  if (h === "modeles") return { page: "modeles", id: null };
  return { page: "accueil", id: null };
}
const grandEcran = () => matchMedia("(min-width: 768px)").matches;

export default function App() {
  const { jobs, upsert, connected, backendDown, loaded } = useLive();
  const { theme, setTheme, sombre } = useTheme();
  const { liens, rattacher } = useRattachements();
  const b = useBrouillon(connected);
  const [route, setRoute] = useState<Route>(lireRoute);
  const [ouvert, setOuvert] = useState(() => grandEcran() && lire("lais.lateral", true));

  useEffect(() => { const h = () => setRoute(lireRoute()); addEventListener("hashchange", h); return () => removeEventListener("hashchange", h); }, []);
  const basculer = () => setOuvert((o) => { if (grandEcran()) ecrire("lais.lateral", !o); return !o; });
  const suivre = () => { if (!grandEcran()) setOuvert(false); };

  const conversations = useMemo(() => regrouper(jobs, liens), [jobs, liens]);
  const conv = route.page === "conversation" ? conversations.find((c) => c.id === route.id) : undefined;

  const envoyer = async () => {
    const j = await b.envoyer();
    if (!j) return;
    const id = conv?.id ?? j.id;
    rattacher(j.id, id);
    upsert(j);
    location.hash = `/c/${id}`;
  };

  // Défilement automatique : à l'ouverture, à chaque nouveau message, puis tant que l'on reste en bas.
  const defil = useRef<HTMLDivElement>(null);
  const contenu = useRef<HTMLDivElement>(null);
  const enBas = useRef(true);
  const nb = conv?.jobs.length ?? 0;
  useLayoutEffect(() => {
    enBas.current = true;
    const d = defil.current, c = contenu.current;
    if (!d || !c || !nb) return;
    const descendre = () => { if (enBas.current) d.scrollTop = d.scrollHeight; };
    descendre();
    const ro = new ResizeObserver(descendre);
    ro.observe(c); ro.observe(d);
    return () => ro.disconnect();
  }, [conv?.id, nb]);

  const sombreSuivant = sombre ? "clair" : "sombre";
  return (
    <div className="flex h-dvh overflow-hidden">
      <Lateral ouvert={ouvert} basculer={basculer} conversations={conversations} active={conv?.id ?? null} page={route.page} theme={theme} setTheme={setTheme} suivre={suivre} />
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-13 shrink-0 items-center justify-between gap-2 px-2.5">
          <div className="flex min-w-0 items-center gap-1">
            {!ouvert && <button className="bouton-icone" aria-label="Ouvrir la barre latérale" title="Conversations" onClick={basculer}><IPanneau /></button>}
            <Menu label={`Modèle : ${MODELE[b.videoModel].nom}`} classeBouton="flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-[15px] transition-colors hover:bg-survol"
              bouton={<><span className="font-medium whitespace-nowrap"><span className="hidden sm:inline">Local AI Video Studio</span><span className="sm:hidden">Studio</span></span><span className="text-doux">{MODELE[b.videoModel].nom}</span><span className="text-doux"><IChevron taille={16} /></span></>}>
              {(fermer) => (["ltx25", "wan22"] as const).map((id) => {
                const m = b.presets?.models.find((x) => x.id === id);
                const dispo = !!m && (!b.caps || m.modes.some((x) => b.caps![`${id}:${x.id}`]));
                return (
                  <button key={id} aria-pressed={b.videoModel === id} disabled={!dispo} onClick={() => { b.setVideoModel(id); fermer(); }}
                    className="flex w-full items-start justify-between gap-3 rounded-lg px-3 py-2 text-left text-sm transition-colors hover:bg-survol disabled:opacity-40">
                    <span><span className="block font-medium">{MODELE[id].nom}</span><span className="aide block">{MODELE[id].description}</span></span>
                    <span className="mt-0.5 w-4 shrink-0">{b.videoModel === id && <ICoche taille={16} />}</span>
                  </button>
                );
              })}
            </Menu>
          </div>
          <div className="flex items-center">
            <button className="bouton-icone" aria-label={`Passer au thème ${sombreSuivant}`} title={`Thème ${sombreSuivant}`} onClick={() => setTheme(sombreSuivant)}>{sombre ? <ISoleil /> : <ILune />}</button>
            <a href="#/" className="bouton-icone" aria-label="Nouvelle conversation" title="Nouvelle conversation"><INouveau /></a>
          </div>
        </header>
        {backendDown && <p role="alert" className="mx-auto w-full max-w-[800px] px-4 py-2 text-center text-sm text-alerte">Le studio ne répond pas. Lancez scripts\lancer_studio.ps1.</p>}

        {route.page === "accueil" && (
          <main className="flex min-h-0 flex-1 flex-col overflow-y-auto px-4 pb-[8vh]">
            <div className="my-auto w-full py-4">
              <h1 className="mb-7 text-center text-[28px] leading-tight font-medium">Quelle vidéo voulez-vous créer ?</h1>
              <Saisie b={b} envoyer={envoyer} accueil />
            </div>
          </main>
        )}

        {route.page === "conversation" && (
          <main className="flex min-h-0 flex-1 flex-col">
            <div ref={defil} className="min-h-0 flex-1 overflow-y-auto px-4"
              onScroll={(e) => { const d = e.currentTarget; enBas.current = d.scrollHeight - d.scrollTop - d.clientHeight < 80; }}>
              <div ref={contenu} className="mx-auto max-w-[800px] space-y-12 pt-6 pb-12">
                <h1 className="sr-only">{conv?.titre ?? "Conversation"}</h1>
                {conv?.jobs.map((j) => <Echange key={j.id} job={j} rattacher={(id) => rattacher(id, conv.id)} />)}
                {!conv && loaded && <p className="text-center text-doux">Cette conversation est introuvable.</p>}
              </div>
            </div>
            <div className="shrink-0 px-4 pb-3"><Saisie b={b} envoyer={envoyer} accueil={false} /></div>
          </main>
        )}

        {(route.page === "systeme" || route.page === "modeles") && (
          <main className="min-h-0 flex-1 overflow-y-auto px-4"><div className="mx-auto max-w-[800px] pt-6 pb-16">{route.page === "systeme" ? <Systeme /> : <Modeles />}</div></main>
        )}
      </div>
    </div>
  );
}
