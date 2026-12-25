// Petites préférences conservées dans le navigateur (jamais envoyées au backend).
import { useCallback, useEffect, useState } from "react";

export function lire<T>(cle: string, defaut: T): T {
  try { const v = localStorage.getItem(cle); return v === null ? defaut : (JSON.parse(v) as T); } catch { return defaut; }
}
export function ecrire(cle: string, v: unknown) {
  try { localStorage.setItem(cle, JSON.stringify(v)); } catch { /* stockage indisponible */ }
}

export type Theme = "clair" | "sombre" | "systeme";
const lireTheme = (): Theme => {
  try { const t = localStorage.getItem("lais.theme"); return t === "clair" || t === "sombre" ? t : "systeme"; } catch { return "systeme"; }
};

export function useTheme() {
  const [theme, setTheme] = useState<Theme>(lireTheme);
  const [sombre, setSombre] = useState(() => document.documentElement.classList.contains("dark"));
  useEffect(() => {
    const mq = matchMedia("(prefers-color-scheme: dark)");
    const appliquer = () => {
      const d = theme === "sombre" || (theme === "systeme" && mq.matches);
      document.documentElement.classList.toggle("dark", d);
      setSombre(d);
    };
    try { localStorage.setItem("lais.theme", theme); } catch { /* stockage indisponible */ }
    appliquer();
    mq.addEventListener("change", appliquer);
    return () => mq.removeEventListener("change", appliquer);
  }, [theme]);
  return { theme, setTheme, sombre };
}

/** Rattache chaque génération à une conversation. Le backend ne connaît que des générations :
    sans rattachement enregistré ici, une génération forme sa propre conversation. */
export function useRattachements() {
  const [liens, setLiens] = useState<Record<string, string>>(() => lire("lais.conversations", {}));
  const rattacher = useCallback((job: string, conversation: string) => {
    if (job === conversation) return;
    setLiens((l) => { const n = { ...l, [job]: conversation }; ecrire("lais.conversations", n); return n; });
  }, []);
  return { liens, rattacher };
}
