# Phase 3 : backend FastAPI (19/12/2026)

## Tests automatiques
27 tests (moteur simulé FFmpeg) : préréglages, graphe des workflows, validation des entrées,
génération de bout en bout, mode deux passes, dialogue + SRT, file séquentielle, annulation
(en attente et en cours), échec puis relance, reprise des tâches interrompues, WebSocket, erreurs 404/422.
Résultat : 27/27 sous Linux (environnement de développement) et sous Windows.

## Test réel par l'API (Windows, RTX 5090 Laptop)
Scène : chat chef et souris, 2 répliques, mode standard 1280x704, audio « dialogue ».

| Étape | Temps |
|---|---|
| TTS (chargement + 2 répliques, à froid) | ~26 s |
| Démarrage de ComfyUI | ~12 s |
| Génération vidéo (deux passes, 217 images) | ~155 s |
| Total tâche | 195,7 s |

| Mesure | Valeur |
|---|---|
| Estimation affichée avant lancement | 178 s (écart -9 %) ; marge TTS corrigée à +30 s |
| VRAM max / moyenne | 23 977 Mio / 17 194 Mio |
| Température max | 76 °C |
| Puissance max | 191 W |
| Sortie vérifiée (ffprobe) | H.264 1280x704 24 i/s, 9,04 s, AAC 24 kHz mono |
| Sous-titres | SRT conforme (2 blocs, minutage TTS) |

Observations visuelles : décor détaillé (cuivres, vapeur), chat qui ouvre la bouche sur sa
réplique, souris qui répond ensuite, cohérence des personnages sur tout le plan.

**Phase 3 validée.**
