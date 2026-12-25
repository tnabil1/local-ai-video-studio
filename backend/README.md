# Backend LOCAL AI VIDEO STUDIO (Phase 3)

API FastAPI locale : file d'attente GPU unique, suivi temps réel, base SQLite, détection des modèles.

## Lancer
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\lancer_backend.ps1
```
Documentation interactive : http://127.0.0.1:8000/docs

## Points d'entrée
| Méthode | Chemin | Rôle |
|---|---|---|
| GET | `/api/health` | État de l'API et du moteur |
| GET | `/api/system` | GPU (VRAM, température, puissance), disques, file d'attente |
| GET | `/api/models` | Modèles installés, licences, options réellement disponibles |
| GET | `/api/presets` | Modes, formats, résolutions, durées |
| POST | `/api/estimate` | Estimation du temps de rendu avant lancement |
| POST | `/api/generations` | Crée une génération (mis en file d'attente) |
| GET | `/api/generations` | Historique |
| GET | `/api/generations/{id}` | Détail d'une génération |
| POST | `/api/generations/{id}/cancel` | Annule (en attente ou en cours) |
| POST | `/api/generations/{id}/retry` | Relance une génération échouée, interrompue ou annulée |
| GET | `/api/generations/{id}/video` | Télécharge le MP4 |
| GET | `/api/generations/{id}/subtitles` | Sous-titres SRT (mode dialogue) |
| WS | `/ws` | Événements : `job`, `progress`, `gpu` |

## Paramètres d'une génération
`prompt`, `mode` (`rapide` ou `standard`), `aspect` (`16:9` ou `9:16`), `resolution` (ex. `1280x704`),
`duration_s` (1 à 20 s), `seed`, `audio_mode` (`natif` ou `dialogue`), `voices`, `dialogue`, `end_silence`.
En mode `dialogue`, la durée est calculée d'après les répliques générées.

## Architecture
- `app/worker.py` : une seule tâche GPU à la fois ; tâches interrompues détectées au redémarrage.
- `app/engines/comfyui.py` : ComfyUI en processus séparé (HTTP + WebSocket) ; TTS en processus séparé.
- `app/engines/ltx_workflow.py` : workflows LTX-2.5 validés en Phase 2.
- `app/media.py` : vérification ffprobe de chaque MP4, génération des SRT.
- `app/db.py` : SQLite (WAL) via SQLAlchemy, migrable vers PostgreSQL.

## Tests
```powershell
cd backend; ..\.venv\Scripts\python.exe -m pytest -q
```
Les tests utilisent un moteur simulé (FFmpeg) : ils vérifient la file d'attente, l'annulation, la reprise,
la validation et les fichiers produits, sans GPU. Le moteur simulé n'est jamais utilisé en dehors des tests.
