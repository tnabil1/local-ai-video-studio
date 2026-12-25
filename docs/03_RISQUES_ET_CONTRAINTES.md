# 03. Contraintes et risques

| # | Risque | Impact | Parade |
|---|---|---|---|
| 1 | **GPU Blackwell (sm_120)** : exige PyTorch ≥ 2.7 compilé avec CUDA ≥ 12.8. Les anciens environnements Python échouent | Bloquant | Environnement dédié, versions figées, test de chaque noyau en Phase 1/2 |
| 2 | **GPU portable** : limite de puissance plus basse que la 5090 de bureau, risque de throttling thermique | Lenteur | Mesures réelles, profils « rapide / qualité », surveillance température |
| 3 | **24 Go de VRAM** : LTX-2.5 (22B) + encodeur 12B ne tiennent pas ensemble en BF16 | Bloquant sans optimisation | NVFP4/FP8, encodeur texte en RAM, décodage VAE par tuiles, offload séquentiel |
| 4 | Batterie / mode économie d'énergie | GPU bridé | Diagnostic de l'alimentation, alerte dans l'interface |
| 5 | Windows : chemins longs, antivirus, OneDrive | Erreurs d'installation | Modèles hors Documents, activation des chemins longs, exclusions Defender suggérées |
| 6 | Dialogues français par l'audio natif LTX non garantis | Qualité audio | TTS français dédié + synchronisation |
| 7 | Cohérence des personnages entre plans | Qualité | Images de référence + Image-to-Video + fiches personnages |
| 8 | Écosystème jeune (LTX-2.5 tout récent, diffusers pas encore publié) | Instabilité | Adaptateur interchangeable, Wan 2.2 en secours |
| 9 | Licences (seuil 10 M$ pour LTX, non commercial pour certains TTS) | Juridique | Licence affichée par modèle dans l'interface et dans ce dossier |
| 10 | Téléchargements volumineux | Disque / temps | Confirmation préalable avec taille, reprise des téléchargements |
