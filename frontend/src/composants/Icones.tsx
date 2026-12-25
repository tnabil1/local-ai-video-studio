import type { ReactNode } from "react";

const Svg = ({ children, taille = 20 }: { children: ReactNode; taille?: number }) => (
  <svg width={taille} height={taille} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.6}
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{children}</svg>
);
type P = { taille?: number };

export const IPanneau = (p: P) => <Svg {...p}><rect x="3.5" y="4.5" width="17" height="15" rx="2.5" /><path d="M9.5 4.5v15" /></Svg>;
export const INouveau = (p: P) => <Svg {...p}><path d="M12 5H7a2.5 2.5 0 0 0-2.5 2.5V17A2.5 2.5 0 0 0 7 19.5h9.5A2.5 2.5 0 0 0 19 17v-5" /><path d="m10 14 .6-2.8L18 3.8a1.55 1.55 0 0 1 2.2 2.2l-7.4 7.4z" /></Svg>;
export const IRecherche = (p: P) => <Svg {...p}><circle cx="11" cy="11" r="6" /><path d="m15.5 15.5 4 4" /></Svg>;
export const IPlus = (p: P) => <Svg {...p}><path d="M12 5.5v13M5.5 12h13" /></Svg>;
export const IEnvoi = (p: P) => <Svg {...p}><path d="M12 18.5v-13M6.5 11 12 5.5l5.5 5.5" /></Svg>;
export const IReglages = (p: P) => <Svg {...p}><path d="M4 8h9M18 8h2M4 16h2M11 16h9" /><circle cx="15.5" cy="8" r="2.3" /><circle cx="8.5" cy="16" r="2.3" /></Svg>;
export const ISoleil = (p: P) => <Svg {...p}><circle cx="12" cy="12" r="3.8" /><path d="M12 3.5v1.7M12 18.8v1.7M3.5 12h1.7M18.8 12h1.7M6 6l1.2 1.2M16.8 16.8 18 18M18 6l-1.2 1.2M7.2 16.8 6 18" /></Svg>;
export const ILune = (p: P) => <Svg {...p}><path d="M19.5 14.2A8 8 0 0 1 9.8 4.5a8 8 0 1 0 9.7 9.7z" /></Svg>;
export const IChevron = (p: P) => <Svg {...p}><path d="m7.5 10 4.5 4.5 4.5-4.5" /></Svg>;
export const ICoche = (p: P) => <Svg {...p}><path d="m5.5 12.5 4 4 9-9" /></Svg>;
export const ICroix = (p: P) => <Svg {...p}><path d="m6.5 6.5 11 11M17.5 6.5l-11 11" /></Svg>;
export const ITelecharger = (p: P) => <Svg {...p}><path d="M12 4.5v10.5M7.5 11 12 15.5 16.5 11M5 19.5h14" /></Svg>;
export const ISousTitres = (p: P) => <Svg {...p}><rect x="3.5" y="5.5" width="17" height="13" rx="2.5" /><path d="M7 14.5h4M14 14.5h3M7 11.5h2M12 11.5h5" /></Svg>;
