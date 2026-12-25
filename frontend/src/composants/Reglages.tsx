import type { Brouillon } from "../etat/brouillon";
import { MODELE, neutre, nombre } from "../format";
import { ICroix } from "./Icones";
import { Segments } from "./Segments";

const SON: Record<string, { label: string; aide: string }> = {
  natif: { label: "Son d'origine", aide: "Voix, bruits et ambiance créés avec l'image. Les paroles peuvent être approximatives." },
  dialogue: { label: "Dialogue exact", aide: "Vos répliques, mot pour mot, avec une voix par personnage." },
  aucun: { label: "Sans son", aide: "Seules la musique et l'ambiance choisies ci-dessous sont ajoutées." },
};

/** Tous les réglages d'une génération, ouverts depuis la barre de saisie. */
export function Reglages({ b, fermer }: { b: Brouillon; fermer: () => void }) {
  const noms = b.characters.map((c) => c.name.trim()).filter(Boolean);
  return (
    <section aria-label="Réglages de la vidéo" className="flex max-h-[min(52vh,520px)] flex-col rounded-2xl border border-trait bg-fond">
      <header className="flex items-center justify-between py-2 pr-2 pl-5">
        <h2 className="text-sm font-semibold">Réglages de la vidéo</h2>
        <button type="button" className="bouton-icone" aria-label="Fermer les réglages" onClick={fermer}><ICroix taille={18} /></button>
      </header>
      <div className="space-y-6 overflow-y-auto px-5 pb-5">
        <div>
          <Segments label="Modèle" value={b.videoModel} onChange={b.setVideoModel} options={(b.presets?.models ?? []).map((m) => ({
            value: m.id, label: MODELE[m.id].nom, disabled: b.caps ? !m.modes.some((x) => b.caps![`${m.id}:${x.id}`]) : false,
            hint: m.modes.map((x) => b.reasons[`${m.id}:${x.id}`]).find(Boolean) }))} />
          <p className="aide mt-1.5">{MODELE[b.videoModel].description}</p>
        </div>

        <div className="flex flex-wrap gap-x-8 gap-y-5">
          {b.modelInfo && b.modelInfo.modes.length > 1 && (
            <Segments label="Qualité" value={b.mode} onChange={b.setMode} options={b.modelInfo.modes.map((m) => ({
              value: m.id, label: m.label, disabled: b.caps ? !b.caps[`${b.videoModel}:${m.id}`] : false, hint: b.reasons[`${b.videoModel}:${m.id}`] ?? m.description }))} />
          )}
          <Segments label="Format" value={b.aspect} onChange={b.setAspect} options={[{ value: "16:9", label: "Paysage 16:9" }, { value: "9:16", label: "Vertical 9:16" }]} />
          <div className="min-w-52 flex-1">
            <label className="etiquette" htmlFor="res">Résolution</label>
            <select id="res" className="champ" value={b.resolution} onChange={(e) => b.setResolution(e.target.value)}>
              {b.resolutions.map((r) => <option key={r.id} value={r.id}>{r.width}×{r.height}, {r.label}</option>)}
            </select>
          </div>
        </div>

        <div>
          <Segments label="Son" value={b.audioMode} onChange={b.setAudioMode} options={(b.modelInfo?.audio_modes ?? []).map((a) => ({
            value: a, label: SON[a].label, disabled: a === "dialogue" && b.caps ? !b.caps.dialogue : false, hint: a === "dialogue" ? b.reasons.dialogue : undefined }))} />
          <p className="aide mt-1.5">{SON[b.audioMode].aide}</p>
        </div>

        {b.audioMode !== "dialogue" ? (
          <div className="grid gap-5 sm:grid-cols-2">
            <div>
              <label className="etiquette" htmlFor="duree">Durée : {nombre(b.duration)} s</label>
              <input id="duree" type="range" min={b.presets?.duration_min ?? 1} max={b.maxDuration} step={0.5} value={b.duration}
                onChange={(e) => b.setDuration(Number(e.target.value))} className="w-full" />
            </div>
            {b.audioMode === "natif" && (
              <label className="flex items-start gap-2.5 text-sm">
                <input type="checkbox" className="mt-1" checked={b.endSilence} onChange={(e) => b.setEndSilence(e.target.checked)} />
                <span>Silence après la dernière réplique<span className="aide block">Évite les paroles inventées en fin de plan.</span></span>
              </label>
            )}
          </div>
        ) : (
          <div className="space-y-5">
            <p className="aide">
              {b.videoModel === "ltx25"
                ? "L'image est animée à partir des voix. Citez aussi les répliques dans la description pour indiquer qui parle."
                : `Ce modèle ne synchronise pas les lèvres. Le dialogue doit tenir en ${b.maxDuration} s.`} La durée du plan suit celle des répliques.
            </p>
            <div className="space-y-2">
              <h3 className="text-sm font-medium">Personnages</h3>
              {b.characters.map((c, i) => (
                <div key={i} className="grid grid-cols-[minmax(0,1fr)_auto] gap-2 sm:grid-cols-[150px_minmax(0,1fr)_auto]">
                  <input className="champ" aria-label="Nom du personnage" placeholder="Nom" value={c.name}
                    onChange={(e) => {
                      const avant = c.name.trim(), apres = e.target.value;
                      b.setCharacters(b.characters.map((x, k) => k === i ? { ...x, name: apres } : x));
                      if (avant) b.setLines(b.lines.map((l) => l.character === avant ? { ...l, character: apres.trim() } : l));
                    }} />
                  <input className="champ order-last col-span-2 sm:order-none sm:col-span-1" aria-label="Description de la voix" placeholder="Voix : âge, timbre, rythme, émotion" value={c.voice}
                    onChange={(e) => b.setCharacters(b.characters.map((x, k) => k === i ? { ...x, voice: e.target.value } : x))} />
                  <button type="button" className="bouton-icone" aria-label="Retirer ce personnage" onClick={() => b.setCharacters(b.characters.filter((_, k) => k !== i))}><ICroix taille={18} /></button>
                </div>
              ))}
              <button type="button" className="bouton bouton-bord" onClick={() => b.setCharacters([...b.characters, { name: "", voice: "" }])}>Ajouter un personnage</button>
            </div>
            <div className="space-y-2">
              <h3 className="text-sm font-medium">Répliques, dans l'ordre</h3>
              {b.lines.map((l, i) => (
                <div key={i} className="grid grid-cols-[minmax(0,1fr)_auto] gap-2 sm:grid-cols-[150px_minmax(0,1fr)_auto]">
                  <select className="champ" aria-label="Personnage qui parle" value={l.character} onChange={(e) => b.setLines(b.lines.map((x, k) => k === i ? { ...x, character: e.target.value } : x))}>
                    <option value="">Qui parle ?</option>
                    {noms.map((n, k) => <option key={k} value={n}>{n}</option>)}
                  </select>
                  <input className="champ order-last col-span-2 sm:order-none sm:col-span-1" aria-label="Texte de la réplique" placeholder="Texte de la réplique" maxLength={400} value={l.text}
                    onChange={(e) => b.setLines(b.lines.map((x, k) => k === i ? { ...x, text: e.target.value } : x))} />
                  <button type="button" className="bouton-icone" aria-label="Retirer cette réplique" onClick={() => b.setLines(b.lines.filter((_, k) => k !== i))}><ICroix taille={18} /></button>
                </div>
              ))}
              <button type="button" className="bouton bouton-bord" disabled={noms.length === 0 || b.lines.length >= 20}
                onClick={() => b.setLines([...b.lines, { character: noms[b.lines.length % noms.length] ?? "", text: "" }])}>Ajouter une réplique</button>
            </div>
          </div>
        )}

        <Couche titre="Musique" aide="Elle baisse automatiquement quand quelqu'un parle." exemple="Valse douce, accordéon et cordes pincées"
          on={b.musicOn} setOn={b.setMusicOn} valeur={b.musicPrompt} setValeur={b.setMusicPrompt} bloque={b.caps ? !b.caps.music : false} raison={b.reasons.music} />
        <Couche titre="Ambiance et bruitages" aide="Décrivez le lieu et ses sons." exemple="Cuisine la nuit, soupe qui frémit, vaisselle au loin"
          on={b.ambOn} setOn={b.setAmbOn} valeur={b.ambPrompt} setValeur={b.setAmbPrompt} bloque={b.caps ? !b.caps.ambience : false} raison={b.reasons.ambience} />

        <div className="grid gap-4 sm:grid-cols-2">
          <div><label className="etiquette" htmlFor="titre">Titre</label>
            <input id="titre" className="champ" maxLength={120} value={b.title} onChange={(e) => b.setTitle(e.target.value)} placeholder="Repris de la description" /></div>
          <div><label className="etiquette" htmlFor="graine">Graine</label>
            <input id="graine" className="champ" inputMode="numeric" value={b.seed} onChange={(e) => b.setSeed(e.target.value)} placeholder="Aléatoire" /></div>
        </div>
        {b.estimate && <p className="aide">{neutre(b.estimate.note)}</p>}
      </div>
    </section>
  );
}

function Couche({ titre, aide, exemple, on, setOn, valeur, setValeur, bloque, raison }: {
  titre: string; aide: string; exemple: string; on: boolean; setOn: (v: boolean) => void; valeur: string; setValeur: (v: string) => void; bloque: boolean; raison?: string;
}) {
  return (
    <div>
      <label className="flex items-start gap-2.5 text-sm">
        <input type="checkbox" className="mt-1" checked={on} disabled={bloque} onChange={(e) => setOn(e.target.checked)} />
        <span><span className="font-medium">{titre}</span><span className="aide block">{bloque ? raison : aide}</span></span>
      </label>
      {on && <input className="champ mt-2" aria-label={`Description : ${titre}`} maxLength={600} value={valeur} onChange={(e) => setValeur(e.target.value)} placeholder={exemple} />}
    </div>
  );
}
