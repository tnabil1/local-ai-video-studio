import { useEffect, useRef, useState, type ReactNode } from "react";

/** Menu déroulant discret : se ferme avec Échap ou un clic à l'extérieur. */
export function Menu({ bouton, classeBouton, label, haut = false, children }: {
  bouton: ReactNode; classeBouton: string; label: string; haut?: boolean; children: (fermer: () => void) => ReactNode;
}) {
  const [ouvert, setOuvert] = useState(false);
  const zone = useRef<HTMLDivElement>(null);
  const declencheur = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!ouvert) return;
    const clic = (e: PointerEvent) => { if (!zone.current?.contains(e.target as Node)) setOuvert(false); };
    const touche = (e: KeyboardEvent) => { if (e.key === "Escape") { setOuvert(false); declencheur.current?.focus(); } };
    document.addEventListener("pointerdown", clic);
    document.addEventListener("keydown", touche);
    return () => { document.removeEventListener("pointerdown", clic); document.removeEventListener("keydown", touche); };
  }, [ouvert]);
  return (
    <div ref={zone} className="relative">
      <button ref={declencheur} type="button" aria-label={label} aria-expanded={ouvert} className={classeBouton} onClick={() => setOuvert(!ouvert)}>{bouton}</button>
      {ouvert && (
        <div className={`absolute left-0 z-30 w-max min-w-full max-w-[min(320px,calc(100vw-24px))] rounded-xl border border-trait bg-fond p-1.5 shadow-sm ${haut ? "bottom-full mb-1.5" : "top-full mt-1.5"}`}>
          {children(() => setOuvert(false))}
        </div>
      )}
    </div>
  );
}
