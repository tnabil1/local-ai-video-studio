# Phase 5 : audio (19/12/2026)

## 5A Musique : ACE-Step 1.5 turbo (tout-en-un, 10,0 Go, licence MIT / Apache 2.0)
- 30 s de musique instrumentale générée en 8,0 s (chargement compris), FLAC 48 kHz stéréo, -14,3 LUFS.
- Mixage voix + musique (FFmpeg) : musique à 0,35, atténuation automatique sous la voix (sidechain),
  normalisation -16 LUFS, AAC 48 kHz stéréo. Mesures : musique seule -28,6 dB, répliques ~-19 dB
  (voix ~10 dB au-dessus). Intégré : -15,7 LUFS.
- À régler : la musique ne remonte pas dans la pause de 0,5 s entre deux répliques (release 500 ms).

**Validé.**

## 5B Bruitages : LTX-2.5 en « vidéo vers audio » (sans téléchargement)
- Technique : vidéo encodée et figée (LTXVImgToVideoInplace, force 1.0), audio généré seul. 65 s pour 9 s.
- Résultat : **non utilisable**. Le spectrogramme montre des harmoniques de voix de 0,6 à 3,5 s
  et de 4,2 à 7,8 s, exactement aux moments où les personnages parlent : le modèle voit les bouches
  bouger et produit un faux langage malgré la consigne « no speech ». Le modèle distillé ignore le
  prompt négatif (CFG 1).
- Décision : abandon de cette piste pour les scènes avec personnages qui parlent.

## Alternative proposée
Stable Audio 3 Small SFX (Stability AI, mai 2026), modèle dédié aux bruitages, sans voix par conception.
Fichiers : stable_audio_3_small_sfx (2,27 Go) + encodeur t5gemma (1,11 Go) = 3,4 Go.
Licence : Stability AI Community License, gratuite sous 1 M$ de CA annuel ; au-delà, licence Enterprise.
Limite : non synchronisé à l'image (ambiances et effets placés au mixage).

## 5C Bruitages : Stable Audio 3 Small SFX (2,27 Go + encodeur 1,11 Go)
| Son | Durée | Calcul | VRAM max |
|---|---|---|---|
| Ambiance cuisine (soupe, vapeur, vaisselle) | 10,0 s | 8,0 s (chargement compris) | 3,2 Go |
| Cuillère contre le cuivre | 2,0 s | 2,0 s | 3,2 Go |
Spectrogramme : bruit large bande et transitoires, aucune harmonique de voix. **Validé.**

Mixage complet (voix 1,0 / ambiance 0,5 / cuillère 0,8 à 1 s / musique 0,3 atténuée, release 250 ms) :
-15,8 LUFS intégrés ; répliques ~-18,7 dB ; pause entre répliques -34,3 dB (contre -41,1 dB avant :
l'ambiance et la musique remontent) ; début seul -30,2 dB.

## 5D Wan 2.2 14B texte vers vidéo (FP8 + LoRA lightx2v 4 étapes, Apache 2.0, ~38 Go)
| Mesure | Valeur |
|---|---|
| Sortie | 1280x720, 81 images à 16 i/s (5,06 s), H.264 |
| Temps total (premier lancement, chargement compris) | 446,6 s |
| Détail | expert « bruit fort » : 109 s d'initialisation + 63 s ; expert « bruit faible » : 108 s + 100 s |
| VRAM max / moyenne | 20 825 / 16 571 Mio |
| Température / puissance max | 70 °C / 131 W |
Qualité : très nette, personnage cohérent sur tout le plan, action du prompt respectée (le hérisson
s'arrête et renifle le champignon), lucioles, lumière dorée. Plus lent que LTX (x4 environ) et sans son.
**Validé** comme second moteur vidéo, profil « qualité ».
