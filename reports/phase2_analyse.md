# Phase 2 : première génération réelle LTX-2.5 (19/12/2026)

## Configuration
- Moteur : ComfyUI 0.49.0 (headless), PyTorch 2.11.0+cu128, Python 3.12.13
- Modèle : LTX-2.5 22B distillé NVFP4, encodeur Gemma 4 12B int8, VAE vidéo conv, VAE audio
- Passe unique, 8 étapes, euler_ancestral, CFG vidéo/audio 1.0, seed 42
- 960x544, 121 images, 24 i/s (5,04 s), audio natif

## Mesures
| Mesure | Valeur |
|---|---|
| Temps total (chargement des modèles inclus) | 90,2 s |
| VRAM max / moyenne | 23 603 Mio / 20 476 Mio (limite : 24 463 Mio) |
| Température max / moyenne | 64 °C / 55,7 °C |
| Puissance max / moyenne | 121 W / 90 W |
| Fréquence GPU max / moyenne | 2 085 MHz / 1 715 MHz |
| Fichier | MP4 H.264 960x544 24 i/s + AAC 48 kHz stéréo, 1,8 Mo |
| Audio | volume moyen -20,7 dB, crête -2,6 dB (piste non vide) |

## Observations qualité (images extraites à 0,3 / 1,5 / 2,7 / 3,9 s)
- Bon : décor, lumière, paillettes dorées, style 3D, expressions exagérées, colère de la gomme, bras croisés.
- Défauts : le crayon ressemble à un bloc jaune sans pointe ; déformations des visages pendant
  les mouvements rapides (visage de la gomme flouté à 1,5 s, crayon déformé à 0,3 s et 2,7 s).
- Cause probable : passe unique en basse résolution. Le pipeline officiel en deux passes
  (demi-résolution puis upscaler latent x2 et affinage en 3 étapes) devrait réduire ces défauts.
- Dialogues français : à vérifier à l'écoute.

## Conclusion
La chaîne complète fonctionne en local de bout en bout. VRAM proche de la limite : la gestion
dynamique de ComfyUI fait le travail, mais toute génération plus lourde devra passer par
l'upscaler latent plutôt que par une résolution native plus élevée.

## Test 2 : mode « standard » en deux passes (19/12/2026, 12:06)
Paramètres : 1280x704 (passe 1 en 640x352, upscaler latent x2, passe 2 en 3 étapes), 121 images,
consigne de fin de plan silencieuse ajoutée au prompt.

| Mesure | Rapide 960x544 | Standard 1280x704 |
|---|---|---|
| Temps total | 90,2 s | 102,3 s |
| VRAM max | 23 603 Mio | 23 752 Mio |
| Température max | 64 °C | 67 °C |
| Puissance max | 121 W | 162 W |
| Pixels par image | 522 240 | 901 120 (x1,73) |

Qualité visuelle : nette amélioration. Visages stables et détaillés (dents, sourcils, plis de
colère), bras croisés de la gomme propres, crayon mieux formé (corps à facettes, embout),
mais toujours sans pointe taillée. Flou de mouvement résiduel sur le crayon à 0,3 s et sur les
bras de la gomme à 2,7 s.

Audio (niveau RMS mesuré) : parole jusqu'à ~3,0 s, puis silence total (-77 dB) jusqu'à la fin.
Le faux langage de fin a disparu, mais l'ambiance aussi. À ajuster : soit durée adaptée au
dialogue, soit ambiance ajoutée au mixage (Phase 5).

**Mode « standard » retenu comme réglage par défaut** : +13 % de temps pour +73 % de pixels
et une qualité nettement supérieure.

## Test 3 : dialogue TTS puis vidéo pilotée par l'audio (19/12/2026, 12:33)
Nouvelle scène : robot et hibou dans une bibliothèque. Voix : Qwen3-TTS 1.7B VoiceDesign
(Apache 2.0), voix décrites en texte. Audio encodé puis masqué (non régénéré) dans LTX-2.5.

| Mesure | Valeur |
|---|---|
| TTS : chargement / génération des 2 répliques | 3,7 s / 6,6 s |
| TTS : VRAM max | 4,1 Go |
| Répliques | robot 0,40 à 3,92 s ; hibou 4,42 à 7,94 s |
| Vidéo : durée calculée | 8,54 s demandés, 209 images (8,71 s) |
| Vidéo : temps total | 147,8 s (mode standard 1280x704) |
| VRAM max | 23 595 Mio |
| Température max / puissance max | 76 °C / 192 W |
| Sortie | H.264 1280x704 24 i/s, audio AAC 24 kHz mono (piste TTS d'origine) |

Observations :
- Tour de parole respecté : le robot gesticule et ouvre la bouche pendant sa réplique,
  le hibou bouge le bec et l'aile pendant la sienne, le robot l'écoute en souriant.
- Bec du hibou qui s'ouvre et se ferme pendant 5,0 à 6,0 s (planche image par image).
- Défauts : lunettes du hibou mal posées, plumage parfois flou.
- À améliorer : sortie audio en 48 kHz stéréo pour le mixage (Phase 5).

**Conclusion : méthode « TTS puis vidéo pilotée par l'audio » validée techniquement.**
Elle devient la méthode par défaut pour les dialogues.

## Bilan Phase 2
- Génération vidéo + audio locale fonctionnelle, mesurée, vérifiée par ffprobe.
- Modes : rapide (960x544, ~90 s / 5 s), standard (1280x704, ~102 s / 5 s).
- Dialogues : TTS français + LTX piloté par l'audio.
- VRAM toujours entre 23,5 et 23,8 Go : marge faible, une seule tâche GPU à la fois obligatoire.
