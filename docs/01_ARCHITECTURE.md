# 01. Architecture technique

## Vue d'ensemble

```
┌──────────────────────────────────────────────────────────────┐
│  Frontend : React + TypeScript + Tailwind (Vite)             │
│  Tableau de bord, Text/Image-to-Video, Audio, Personnages,   │
│  Séries, Éditeur, Historique, suivi GPU                      │
└───────────────┬───────────────────────────┬──────────────────┘
                │ REST (JSON)               │ WebSocket (progression)
┌───────────────▼───────────────────────────▼──────────────────┐
│  Backend : Python + FastAPI                                  │
│  - API projets / personnages / séries / médias               │
│  - File d'attente GPU (1 tâche GPU à la fois)                │
│  - Gestionnaire de modèles (détection, état, instructions)   │
│  - Moniteur GPU (NVML : VRAM, température, charge)           │
│  - Journalisation, reprise des tâches interrompues           │
│  - SQLite via SQLAlchemy + Alembic (migrable vers Postgres)  │
└──────┬────────────────┬──────────────────┬───────────────────┘
       │                │                  │
┌──────▼──────┐ ┌───────▼────────┐ ┌───────▼────────┐ ┌─────────────┐
│ Moteur      │ │ Moteur audio   │ │ Assistant LLM  │ │ FFmpeg      │
│ vidéo       │ │ TTS, musique,  │ │ Ollama         │ │ montage,    │
│ (adaptateur)│ │ bruitages      │ │ (prompts,      │ │ mixage,     │
│ LTX-2.5 ... │ │ (adaptateurs)  │ │ scénarios)     │ │ sous-titres │
└─────────────┘ └────────────────┘ └────────────────┘ └─────────────┘
```

## Principes

1. **Adaptateurs de modèles.** Chaque modèle (vidéo, voix, musique, image, LLM) est
   derrière une interface commune (`load`, `unload`, `generate`, `estimate_vram`,
   `is_installed`). Changer de modèle ne touche ni l'API ni l'interface.
2. **Un seul « propriétaire » du GPU.** Une file d'attente unique sérialise toutes
   les tâches GPU, y compris le LLM d'Ollama (déchargé avant une génération vidéo
   via `keep_alive: 0`). Les tâches CPU (FFmpeg, mixage) tournent en parallèle.
3. **Processus séparé pour l'inférence.** Le moteur vidéo tourne dans un processus
   « worker » distinct du serveur API : un crash CUDA ou un manque de VRAM ne fait
   pas tomber l'application, et la mémoire est réellement libérée à la fin.
4. **Rien de simulé.** Si un modèle est absent, le bouton correspondant est
   désactivé avec l'explication et la commande d'installation.
5. **Tout est fichier + base.** Chaque rendu est vérifié (ffprobe : durée, flux
   vidéo/audio présents, taille non nulle) avant d'être enregistré en base.

## Choix du moteur d'inférence vidéo

Deux options pour exécuter LTX-2.5 :

| Option | Avantages | Inconvénients |
|---|---|---|
| **A. ComfyUI en mode « headless »** piloté par notre backend via son API | Support dès la sortie des modèles, NVFP4/FP8, offload automatique, déjà éprouvé sous Windows | Dépendance à un logiciel tiers, workflows JSON à maintenir |
| **B. `ltx-pipelines` officiel / diffusers** appelé directement en Python | Contrôle total, pas d'intermédiaire | Support Windows moins testé, diffusers pas encore publié pour 2.5, plus de travail d'optimisation mémoire |

**Proposition :** commencer par **A** (plus fiable pour obtenir une première vidéo
réelle en Phase 2), derrière notre adaptateur. **B** sera testé en parallèle en
Phase 2 ; on garde la plus performante après mesure. ComfyUI reste invisible pour
l'utilisateur : toute l'interface est la nôtre, en français.

## Flux « prompt vers vidéo finale »

1. L'utilisateur saisit sa description.
2. L'assistant LLM découpe en scènes : plans, personnages, dialogues, ambiance.
3. Pour chaque plan : image de référence (optionnelle, personnages cohérents),
   puis génération vidéo (avec audio natif LTX si activé).
4. Dialogues : soit audio natif LTX, soit TTS français par personnage
   (voix fixe stockée dans la fiche personnage), puis synchronisation.
5. Musique + bruitages, mixage multipiste (volumes par piste).
6. Assemblage FFmpeg, transitions, sous-titres (SRT incrustés ou séparés).
7. Export MP4 (H.264 ou HEVC via NVENC), vérification, ajout à l'historique.

## Stockage

- `LocalAIStudio/data/` : projets, personnages, rendus.
- Modèles : dossier dédié configurable (ex. `D:\AI\models` ou `C:\AI\models`),
  **hors** de Documents (évite la synchro OneDrive et les chemins trop longs).
- Base : `data/studio.db` (SQLite, mode WAL).
