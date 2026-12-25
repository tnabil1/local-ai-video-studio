# Développer LOCAL AI VIDEO STUDIO dans VS Code

## Ouvrir le projet
VS Code, menu **Fichier > Ouvrir le dossier**, choisir le dossier du projet.
Accepter les extensions recommandées (Python, Pylance, Tailwind CSS IntelliSense, ESLint).

## Où se trouve quoi
| Dossier | Contenu | Langage |
|---|---|---|
| `frontend/src/App.tsx` | Barre supérieure, accueil, conversation | React + TypeScript |
| `frontend/src/composants/` | Barre latérale, barre de saisie, réglages, messages, mixage | React + TypeScript |
| `frontend/src/etat/` | Brouillon, conversations, préférences du navigateur | TypeScript |
| `frontend/src/pages/` | État du système, modèles installés | React + TypeScript |
| `frontend/src/index.css` | Couleurs des thèmes clair et sombre, police | Tailwind CSS 4 |
| `frontend/src/api.ts` | Appels à l'API et types partagés | TypeScript |
| `backend/app/main.py` | Points d'entrée de l'API | Python / FastAPI |
| `backend/app/worker.py` | File d'attente GPU, étapes d'une génération | Python |
| `backend/app/presets.py` | Résolutions, durées, estimations | Python |
| `backend/app/engines/ltx_workflow.py` | Workflows LTX-2.5 envoyés à ComfyUI | Python |
| `backend/app/engines/comfyui.py` | Pilotage de ComfyUI et du TTS | Python |
| `backend/tests/` | Tests automatiques | pytest |
| `engine/tts_dialogue.py` | Génération des voix (Qwen3-TTS) | Python |

## Deux façons de lancer
- **Utilisation normale** : `scripts\lancer_studio.ps1`, interface sur http://127.0.0.1:8000/ (version compilée).
- **Développement** : menu **Terminal > Exécuter la tâche > Studio : mode développement complet**,
  puis ouvrir http://localhost:5173/. Chaque modification d'un fichier de `frontend/src` s'affiche
  immédiatement ; chaque modification de `backend/app` redémarre l'API automatiquement.
  Première fois seulement : tâche **Studio : installer les paquets de l'interface (npm install)**.

Attention : un redémarrage de l'API arrête aussi ComfyUI ; la génération suivante recharge les modèles
(environ 15 s de plus). Évitez de modifier le backend pendant une génération.

## Après une modification
- Interface : tâche **Studio : compiler l'interface (dist)** pour mettre à jour la version normale.
- Backend : tâche **Studio : tests du backend** (27 tests, sans GPU) ou l'onglet Tests de VS Code.
- Débogage : onglet **Exécuter et déboguer**, configuration **Déboguer le backend** (points d'arrêt).
