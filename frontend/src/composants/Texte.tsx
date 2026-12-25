import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";

/** Affiche un texte Markdown (listes, code, tableaux). Le HTML brut n'est pas interprété. */
export function Texte({ children }: { children: string }) {
  return <div className="prose-texte min-w-0 break-words"><Markdown remarkPlugins={[remarkGfm]}>{children}</Markdown></div>;
}
