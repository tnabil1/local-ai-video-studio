# Interface de Local AI Video Studio

React 19, TypeScript et Tailwind CSS 4 (Vite). Interface conversationnelle en français, thèmes clair et sombre.

## Utilisation
Le backend sert l'interface compilée (`dist/`) : lancez `scripts\lancer_studio.ps1`, puis ouvrez http://127.0.0.1:8000/.

## Développement
```powershell
cd frontend; npm install; npm run dev      # http://localhost:5173
npm run build                              # vérifie les types puis recompile dist/
```

## Organisation de `src/`
| Fichier | Rôle |
|---|---|
| `index.css` | Couleurs des deux thèmes, police, styles communs |
| `App.tsx` | Barre supérieure, accueil, conversation, navigation |
| `composants/Lateral.tsx` | Barre latérale, recherche, filtre, profil |
| `composants/Saisie.tsx` | Barre de saisie et ajout de fichier texte |
| `composants/Reglages.tsx` | Modèle, qualité, format, son, dialogue, musique, ambiance |
| `composants/Echange.tsx` | Demande, progression, vidéo, mixage, détails |
| `etat/brouillon.ts` | Validation, estimation et envoi |
| `etat/conversations.ts` | Regroupement des générations en conversations et par date |
| `format.ts` | Noms neutres des modèles affichés dans l'interface |
| `pages/` | État du système, modèles installés (noms réels et licences) |

Le backend ne connaît que des générations. Le regroupement en conversations, le nom affiché et le thème
sont enregistrés dans le navigateur.
