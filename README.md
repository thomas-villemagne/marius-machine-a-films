# Marius · machine à films

**Transformer une interview brute en film de vie monté, chapitré et sous-titré, sans monteur.**

Chaîne vidéo IA de bout en bout, moteur de **Marius**, projet de films de vie familiaux.

> Statut : **version test**. La chaîne fonctionne en local (premier film produit le 3 décembre 2026, 15 tests automatisés). Aucun contenu publié, aucun test public. Code visible à titre de démonstration ; tous droits réservés.

## Le problème

Une interview de 30 minutes d'un grand-parent contient 5 à 8 minutes précieuses. Les retrouver, les monter proprement et sous-titrer demande des heures de montage. Un LLM peut repérer les bons passages, mais il ne doit jamais inventer une phrase ni couper quelqu'un au milieu d'un mot.

## Le principe : le LLM juge, le code assemble

**Le LLM ne renvoie jamais de texte ni de timecode, seulement des identifiants de phrases.** Python retrouve le texte et les temps dans la transcription et rejette tout identifiant inexistant. Le film ne peut ni inventer, ni tronquer.

```
vidéo ─► 01 transcription locale (faster-whisper, au mot) ─► 01b alertes (silences, hallucinations connues)
      ─► 02 récits (LLM : blocs du gabarit) ─► 03 notes (LLM : passages candidats, par identifiants)
      ─► 04 liste de montage (Python : durées, continuité, schéma strict) ─► 05 critique (LLM, une passe)
      ─► 06 rendu FFmpeg : film + chapitres + sous-titres
```

Chaque étape lit un fichier et en écrit un : une étape déjà faite n'est jamais refaite, une erreur se reprend au bon endroit. Détail : [docs/pipeline-film.md](docs/pipeline-film.md).

## Choix de conception

- **Coût maîtrisé en phase de test** : transcription en local, appels LLM via l'abonnement Claude (`claude -p`), aucune clé d'API. Le passage aux API se fait par configuration, sans changer le code.
- **Confidentialité** : la vidéo et l'audio restent sur la machine ; seul le texte de la transcription est envoyé au modèle.
- **Garde-fous** : alertes sur les phrases suspectes de la transcription, schéma JSON strict pour la liste de montage, critique automatique avant rendu.

## Essayer les tests

```bash
pip install -r requirements.txt
python -m pytest -q        # 15 tests : liste de montage, découpage en phrases, sous-titres
```

Faire un film demande en plus FFmpeg et la CLI `claude` connectée : `python film.py "<vidéo>"`.

## Mon rôle

Conception de l'expérience et de la chaîne, choix d'architecture (LLM juge / code assemble), pilotage de Claude qui a écrit le code, tests et premier film.

## Limites et suites

- Testée sur une vidéo de 2 minutes seulement : pas encore de test sur une vraie interview de 30 minutes.
- Suites : page d'interview guidée, IA en direct pendant l'interview, livraison du film.

Portfolio : [tom-multiservices.com/realisations](https://tom-multiservices.com/realisations/)
