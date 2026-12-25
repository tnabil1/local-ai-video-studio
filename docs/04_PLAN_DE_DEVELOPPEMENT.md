# 04. Plan de développement

Chaque phase se termine par un test réel. On ne passe pas à la suivante sans
validation.

| Phase | Livrables | Critère de validation |
|---|---|---|
| **1. Environnement** | Rapport matériel/logiciel, liste des correctifs, environnement Python prêt | `torch.cuda` voit la RTX 5090 avec sm_120, test matmul GPU réussi, FFmpeg et Git présents |
| **2. Modèle vidéo** | Installation LTX-2.5 (après accord sur la taille), première vidéo réelle, benchmark | MP4 lisible + rapport : durée de rendu, VRAM max, température, par résolution |
| **3. Backend** | FastAPI, worker GPU, file d'attente, SQLite, WebSocket, détection des modèles | Génération lancée par l'API, progression reçue, fichier vérifié, tests pytest |
| **4. Interface** | React/TS/Tailwind, thème sombre, tableau de bord, Text/Image-to-Video, historique | Génération complète depuis l'interface |
| **5. Audio** | TTS français multi-voix, musique, bruitages, mixage | Scène avec 2 voix distinctes + musique + bruitages |
| **6. Personnages et séries** | Character Studio, Series Studio, assistant LLM | 2 épisodes avec personnages reconnaissables |
| **7. Éditeur** | Timeline, découpe, transitions, sous-titres, export MP4 | Export d'un montage multi-plans sous-titré |
| **8. Stabilisation** | Tests complets, reprise après crash, optimisation, documentation | Batterie de tests verte, guide d'installation |

## Exigences ajoutées par l'utilisateur (19/12/2026)

### Réglages choisis à chaque prompt
Chaque génération propose, dans l'interface et dans l'API :
- **Résolution** : préréglages selon le format (16:9 ou 9:16), arrondis aux multiples de 32.
- **Qualité** :
  - *Rapide* : passe unique, modèle distillé (aperçu, ~1 min pour 5 s en 960x544).
  - *Standard* : deux passes (demi-résolution puis upscaler latent x2 et affinage).
  - *Maximale* : modèle *dev*, plus d'étapes (téléchargement séparé, à valider).
- **Durée** : en secondes, convertie automatiquement en nombre d'images valide
  (`frames % 8 == 1`), avec estimation du temps de rendu et de la VRAM avant lancement.

### Dialogues : problème constaté en Phase 2
Bonnes voix, mais paroles incompréhensibles en fin de clip : l'audio natif LTX remplit la
durée restante avec un « faux langage » une fois les répliques prononcées.
Pistes, par ordre de fiabilité :
1. **TTS français d'abord, puis vidéo pilotée par l'audio** (LTX-2.5 accepte l'audio en entrée) :
   texte exact garanti et synchronisation des lèvres. Cible pour la Phase 5.
2. Ajuster la durée du plan à la longueur des répliques.
3. Décrire explicitement la fin du plan dans le prompt (« puis silence, seulement l'ambiance »).
