import { useEffect, useState } from "react";
import { api, type Job, type Track } from "../api";
import { MODELE, MODE_LABEL, duree, neutre, nombre } from "../format";
import { useLive } from "../live";
import { IReglages, ISousTitres, ITelecharger } from "./Icones";
import { Texte } from "./Texte";

const PISTE: Record<string, string> = { son_video: "Son d'origine" };

/** Une demande (bulle à droite) et sa réponse (sans bulle) : progression, erreur ou vidéo. */
export function Echange({ job, rattacher }: { job: Job; rattacher: (id: string) => void }) {
  const p = job.params;
  const taille = p.resolution ?? (job.estimate ? `${job.estimate.width}x${job.estimate.height}` : "");
  const reglages = [`${MODELE[p.video_model ?? "ltx25"].nom} ${MODE_LABEL[p.mode]}`, taille.replace("x", "×"),
    p.audio_mode === "dialogue" ? "dialogue" : `${nombre(p.duration_s)} s`, p.music && "musique", p.ambience && "ambiance"].filter(Boolean).join(", ");
  return (
    <article className="space-y-6">
      <div className="flex flex-col items-end">
        <div className="max-w-[85%] rounded-[20px] bg-bulle px-4 py-2.5 sm:max-w-[75%]">
          <Texte>{p.prompt}</Texte>
          {p.dialogue.length > 0 && (
            <ul className="mt-3 space-y-1 border-t border-trait pt-3 text-[15px]">
              {p.dialogue.map((l, i) => <li key={i}><span className="text-doux">{l.character} :</span> {l.text}</li>)}
            </ul>
          )}
        </div>
        <p className="mt-1.5 px-1 text-right text-[13px] text-doux">{reglages}</p>
      </div>
      <Reponse job={job} rattacher={rattacher} />
    </article>
  );
}

function Reponse({ job, rattacher }: { job: Job; rattacher: (id: string) => void }) {
  const { upsert } = useLive();
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [volet, setVolet] = useState<"mixage" | "details" | null>(null);
  const r = job.result;
  const agir = async (f: () => Promise<void>) => {
    setBusy(true); setErr(null);
    try { await f(); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };
  const annuler = () => agir(async () => { await api.cancel(job.id); });
  const reessayer = () => agir(async () => { const n = await api.retry(job.id); rattacher(n.id); upsert(n); });

  return (
    <div>
      {job.status === "queued" && (
        <p>En attente{job.queue_position ? `, position ${job.queue_position}` : ""}.
          {job.estimate && <span className="text-doux"> Environ {duree(job.estimate.seconds)} de calcul une fois lancée.</span>}</p>
      )}
      {job.status === "running" && <Progression job={job} />}
      {(job.status === "failed" || job.status === "interrupted") && (
        <div role="alert">
          <p>{job.message ? neutre(job.message) : "La génération a échoué."}</p>
          {job.error && <pre className="mt-3 max-h-48 overflow-auto rounded-lg border border-trait p-3 text-[13px] leading-normal whitespace-pre-wrap text-doux">{neutre(job.error)}</pre>}
        </div>
      )}
      {job.status === "cancelled" && <p className="text-doux">Génération annulée.</p>}

      {r && (
        <>
          <p className="mb-3">Votre vidéo est prête.</p>
          <video key={r.video_url} controls preload="metadata" src={r.video_url} className="rounded-xl bg-black"
            style={{ aspectRatio: `${r.width} / ${r.height}`, width: `min(100%, ${Math.round((560 * r.width) / r.height)}px)` }} />
        </>
      )}

      <div className="mt-2 -ml-2 flex flex-wrap items-center gap-0.5 text-doux">
        {(job.status === "queued" || job.status === "running") && <button className="bouton hover:text-texte" disabled={busy} onClick={annuler}>Annuler</button>}
        {(job.status === "failed" || job.status === "interrupted" || job.status === "cancelled") && <button className="bouton hover:text-texte" disabled={busy} onClick={reessayer}>Réessayer</button>}
        {r && <a className="bouton hover:text-texte" href={r.video_url} download><ITelecharger taille={18} />Télécharger</a>}
        {r?.subtitles_url && <a className="bouton hover:text-texte" href={r.subtitles_url} download><ISousTitres taille={18} />Sous-titres</a>}
        {r?.tracks && r.tracks.length > 0 && (
          <button className={`bouton hover:text-texte ${volet === "mixage" ? "bg-survol text-texte" : ""}`} aria-expanded={volet === "mixage"} onClick={() => setVolet(volet === "mixage" ? null : "mixage")}><IReglages taille={18} />Mixage</button>
        )}
        {r && <button className={`bouton hover:text-texte ${volet === "details" ? "bg-survol text-texte" : ""}`} aria-expanded={volet === "details"} onClick={() => setVolet(volet === "details" ? null : "details")}>Détails</button>}
      </div>
      {err && <p role="alert" className="mt-2 text-sm text-alerte">{err}</p>}

      {r && volet === "mixage" && r.tracks && <Mixage job={job} pistes={r.tracks} />}
      {r && volet === "details" && (
        <div className="mt-3 text-sm">
          <ul className="space-y-1">
            <li><span className="text-doux">Vidéo :</span> {r.media.width}×{r.media.height}, {nombre(r.media.duration_s, 1)} s, {nombre(r.media.size_mb)} Mo</li>
            <li><span className="text-doux">Temps de calcul :</span> {duree(r.elapsed_s)}</li>
            <li><span className="text-doux">Mémoire vidéo maximale :</span> {r.gpu.vram_used_mib ? `${nombre(r.gpu.vram_used_mib.max / 1024, 1)} Go` : "non mesurée"}</li>
            <li><span className="text-doux">Graine :</span> {r.seed}</li>
          </ul>
          {r.dialogue && <ol className="mt-3 space-y-1">{r.dialogue.map((l, i) => <li key={i}><span className="text-doux">{nombre(l.debut_s, 1)} s, {l.personnage} :</span> {l.texte}</li>)}</ol>}
        </div>
      )}
    </div>
  );
}

function Progression({ job }: { job: Job }) {
  const pct = Math.round(job.progress * 100);
  const etape = neutre(job.step ?? "Préparation");
  return (
    <div className="max-w-md">
      <p className="flex justify-between gap-4"><span aria-live="polite">{etape}</span><span className="text-doux tabular-nums">{pct} %</span></p>
      <div role="progressbar" aria-label="Progression de la génération" aria-valuemin={0} aria-valuemax={100} aria-valuenow={pct} className="mt-2 h-1 overflow-hidden rounded-full bg-survol">
        <div className="h-full rounded-full bg-texte transition-[width] duration-500" style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

/** Volumes par piste. « Appliquer » refait le mixage en quelques secondes, sans recalculer la vidéo. */
function Mixage({ job, pistes }: { job: Job; pistes: Track[] }) {
  const { upsert } = useLive();
  const [vol, setVol] = useState<Record<string, number>>({});
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const cle = pistes.map((t) => `${t.id}:${t.volume}`).join();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { setVol(Object.fromEntries(pistes.map((t) => [t.id, t.volume]))); }, [cle]);
  const v = (t: Track) => vol[t.id] ?? t.volume;
  const change = pistes.some((t) => Math.abs(v(t) - t.volume) > 0.001);
  const appliquer = async () => {
    setBusy(true); setMsg(null);
    try { upsert(await api.mix(job.id, vol)); setMsg("Mixage appliqué."); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  return (
    <div className="mt-3 max-w-md space-y-3 text-sm">
      {pistes.map((t) => (
        <label key={t.id} className="grid grid-cols-[minmax(0,130px)_minmax(0,1fr)_48px] items-center gap-3">
          <span>{PISTE[t.id] ?? t.label}</span>
          <input type="range" min={0} max={2} step={0.05} value={v(t)} onChange={(e) => { setMsg(null); setVol({ ...vol, [t.id]: Number(e.target.value) }); }} />
          <span className="text-right text-doux tabular-nums">{Math.round(v(t) * 100)} %</span>
        </label>
      ))}
      <div className="flex items-center gap-3">
        <button className="bouton bouton-bord" disabled={!change || busy} onClick={appliquer}>{busy ? "Mixage en cours" : "Appliquer le mixage"}</button>
        {msg && <span role="status" className="text-doux">{msg}</span>}
      </div>
    </div>
  );
}
