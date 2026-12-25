# 02. Modèles retenus, compatibilité et licences

Vérifié le 17/12/2026. Les licences seront relues sur la fiche officielle de chaque
modèle **avant** tout téléchargement. Rien n'est téléchargé sans votre accord.

## Vidéo

| Modèle | Audio natif | Licence | Compatibilité RTX 5090 Laptop (24 Go) | Rôle |
|---|---|---|---|---|
| **LTX-2.5** (Lightricks, 22B) | Oui, audio + vidéo synchronisés en une passe | LTX-2.x Community License : usage commercial gratuit sous 10 M$ de CA annuel | Oui avec quantification **NVFP4** (native sur Blackwell) ou FP8, et encodeur texte déchargé en RAM | **Modèle principal** |
| Wan 2.2 (Alibaba, 5B / 14B) | Non | Apache 2.0 (la plus permissive) | Oui (14B en FP8/GGUF) | Secours / comparaison qualité, clips silencieux |
| HunyuanVideo 1.5 (Tencent) | Non | Licence avec exclusions territoriales (UE, R-U, Corée du Sud) | Oui | Optionnel, à évaluer |
| MiniMax H3 | Non | Licence la plus restrictive (exclut notamment US, UE, R-U, Corée du Sud) | Lourd (offload important) | Non retenu au départ |

Points clés LTX-2.5 :
- Encodeur texte requis : **Gemma 4 12B** (version spécifique LTX, la version Google
  standard est refusée au chargement).
- Variantes : *distilled* (8 étapes, rapide) et *dev* (qualité max, plus lent).
- Contraintes : largeur et hauteur multiples de 32, nombre d'images tel que
  `frames % 8 == 1` (ex. 121 images = ~5 s à 24 i/s).
- Prérequis `ltx-pipelines` : Python ≥ 3.12, CUDA ≥ 12.7, PyTorch ~2.7.
- Langues parlées de l'audio natif : non documentées. Le français devra être
  **testé** en Phase 2 ; à défaut, les dialogues passeront par le TTS ci-dessous.

Attentes réalistes : 24 Go suffisent pour du 720p (voire 1080p avec upscaler
latent) sur des plans de 5 à 10 s. La 4K annoncée vise des cartes plus grosses.
La qualité Sora n'est pas garantie, surtout pour des scènes longues et des
dialogues multi-personnages ; le système compense par un découpage en plans
courts et un montage automatique.

## Voix (TTS français)

| Modèle | Français | Clonage de voix | Licence | Remarque |
|---|---|---|---|---|
| **Chatterbox Multilingual** | Oui | Oui (≈10 s d'échantillon) | MIT | Non maintenu depuis août 2026, mais utilisable |
| **Qwen3-TTS** | À vérifier | Oui | Apache 2.0 | Candidat principal à tester |
| Kokoro-82M | Oui (peu de voix) | Non | Apache 2.0 | Très léger, tourne sur CPU : solution de secours |
| XTTS v2 | Oui | Oui | CPML, **non commercial** | Exclu si usage commercial envisagé |
| F5-TTS | Oui | Oui | Poids CC BY-NC, **non commercial** | Idem |

Choix final en Phase 5 après écoute comparative de vraies voix françaises.

## Musique et bruitages

Candidats à évaluer en Phase 5 (licences à confirmer) : audio natif LTX-2.5 pour
les ambiances synchronisées, ACE-Step (musique), Stable Audio Open (bruitages),
MMAudio (bruitages synchronisés à la vidéo). Les modèles à licence non commerciale
seront signalés comme tels dans l'interface.

## Images et personnages cohérents

Candidats à évaluer en Phase 6 : FLUX.2, Qwen-Image, Z-Image, plus édition
d'image de référence. Critères : cohérence d'un même personnage, licence,
VRAM. Les images de référence alimentent l'Image-to-Video de LTX-2.5.

## Assistant (LLM local)

Ollama (gratuit, open source, Windows natif) avec un modèle 8 à 14B quantifié
(ex. famille Qwen3 ou Gemma) pour : amélioration des prompts, découpage en
scènes, scénarios et dialogues en français. Le modèle est déchargé de la VRAM
avant chaque génération vidéo.

## Stockage et volumes estimés

Estimation à confirmer avant téléchargement (vous serez prévenu avec la taille
exacte) :
- LTX-2.5 (transformer quantifié + Gemma 4 12B + VAE + upscalers) : ~40 à 60 Go
- TTS : 1 à 5 Go
- LLM Ollama : 5 à 10 Go
- Image : 10 à 25 Go
- Total prévisible : **~70 à 110 Go** sur 1,86 To.
