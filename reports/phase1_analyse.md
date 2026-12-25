# Phase 1 : analyse du diagnostic du 17/12/2026

## Ce qui est bon
| Élément | Valeur | Verdict |
|---|---|---|
| GPU | RTX 5090 Laptop, 24 463 Mio, compute capability 12.0 (Blackwell) | OK |
| Pilote NVIDIA | 616.56, CUDA UMD 13.4 | OK, largement suffisant pour PyTorch cu128 |
| Limite de puissance max | 175 W | OK (portable haut de gamme) |
| RAM | 63,4 Go | OK pour décharger l'encodeur texte en RAM |
| Disque D: | 932,9 Go libres | **Emplacement retenu pour les modèles : `D:\AI`** |
| Disque C: | 501 Go libres | OK |
| Secteur | Branché | OK |
| uv | 0.10.8 | OK, servira à installer Python 3.12 isolé |
| Node / npm | 24.15 / 11.12 | OK pour le frontend |
| CUDA Toolkit (nvcc) | absent | Non bloquant : les roues PyTorch embarquent CUDA |

## À corriger (dans cet ordre, une étape à la fois)
1. **Git** absent : requis pour récupérer ComfyUI et LTX-2.
2. **FFmpeg** absent : requis pour l'assemblage, le mixage et l'export MP4.
3. **Chemins longs Windows** désactivés (`LongPathsEnabled = 0`) : source fréquente d'échecs pip/Hugging Face. Activation en administrateur.
4. **Python 3.11.0 seul** : `ltx-pipelines` exige Python ≥ 3.12. Installation d'un Python 3.12 isolé via uv (ne touche pas au 3.11 existant).
5. **PyTorch** absent : installation dans l'environnement isolé, build CUDA 12.8 (support sm_120).

## Plus tard (non bloquant pour la Phase 1)
- Visual Studio Build Tools : seulement si une extension CUDA doit être compilée (Phase 2, à décider).
- Ollama : Phase 5/6.
- Plan d'alimentation « Équilibré » : passer en mode Performance dans le logiciel du fabricant avant les benchmarks.
- Documents Windows redirigé vers OneDrive : le projet est dans `Documents` (hors OneDrive), aucun modèle ne sera stocké dans OneDrive.

## Résultat final de la Phase 1 (17/12/2026, 18:41)

| Critère | Résultat |
|---|---|
| Git | 2.56.1 |
| FFmpeg / ffprobe | 9.1 full build, encodeurs NVENC H.264, HEVC, AV1 |
| Chemins longs | Activés |
| Environnement Python | `.venv`, Python 3.12.13 (uv), Python 3.11 système intact |
| PyTorch | 2.11.0+cu128, cuDNN 9.19 |
| Support Blackwell | sm_120 présent dans les noyaux compilés |
| VRAM vue par PyTorch | 23,86 Go (22,61 Go libres) |
| Test matmul 8192x8192 | FP16 : 92,1 TFLOPS, BF16 : 106,2 TFLOPS, résultat valide |

**Phase 1 validée.**

Point d'attention pour la Phase 2 : `ltx-pipelines` recommande PyTorch ~2.7 alors que
l'environnement est en 2.11. Si nécessaire, le moteur vidéo aura son propre environnement.
