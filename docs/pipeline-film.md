# Pipeline de la machine à films (étape 1)


Règle d'or : **le LLM ne renvoie jamais de texte ni de timecode, seulement des identifiants de phrases.** Python retrouve le texte et les temps, et rejette tout ce qui n'existe pas dans la transcription. Le film ne peut donc ni inventer une phrase, ni en couper une au milieu.

Phase de test sans frais : transcription par faster-whisper en local, étapes 03 et 05 par `claude -p` (abonnement Pro). En production : réglages `.env` vers les API, sans changer le code.

Chaque étape lit un fichier et écrit un fichier dans `runs/<id>/`. Une étape déjà faite n'est jamais refaite.

| # | Fichier | Ce qui se passe | Source |
| --- | --- | --- | --- |
| 01 | `01_transcript.json` | Transcription au mot, avec locuteurs. Moteur au choix : `whisper-turbo`, `whisperx` ou `assemblyai` (paramètre). Ponctuation forcée par le prompt initial. Découpage en phrases numérotées `s0001`, `s0002`… | P-002 |
| 01b | `01_alertes.json` | Garde-fou : phrases posées sur un silence, ou figurant dans une liste noire (« merci d'avoir regardé », « sous-titres réalisés par »…) → alerte « à vérifier » | P-002 |
| 02 | `02_recits.json` | Découpage en blocs : présentation, récit 1, 2, 3, vision, quiz, message final. Chaque bloc = plage d'identifiants + titre + photo | P-003 |
| 03 | `03_notes.json` | Le LLM lit un bloc entier à la fois (consigne placée AVANT le transcript) et propose des passages complets : `{ids: [s0103…s0110], note, raison}` | P-007 |
| 04 | `04_edl.json` | Python choisit : identifiants existants, phrases complètes, 20 à 60 s par passage, 6 à 10 passages, 5 à 8 min au total, pas de doublon, ordre du gabarit. Schéma JSON strict + validation à blanc (fichiers, durées, continuité) | P-007, P-008 |
| 05 | `05_critique.json` | Second appel LLM « critique » : trous, répétitions, fin faible, durée. Une seule passe de correction | P-008 |
| 06 | `06_film.mp4` + `chapitres/recit_N.mp4` | Rendu : film selon docs/gabarit-film.md + chaque récit complet en chapitre bonus | P-003, P-008 |

Rendu : script FFmpeg maison ou bibliothèque `videopython` (schéma JSON, Ken Burns, sous-titres mot à mot) : à départager par l'expérimentation E6.

## Expérimentations liées
- **E1** (P-002) : transcrire le rush de test avec 2 moteurs. Réussite : 0 phrase inventée, moins de 5 erreurs par minute relue.
- **E4** (P-007) : choisir à la main les meilleurs passages de 2 rushs, comparer à la sélection automatique. Réussite : au moins 4 passages sur 6 en commun.
- **E6** (P-008) : même film rendu avec videopython et avec FFmpeg maison. On garde le meilleur film pour le moins de code.
