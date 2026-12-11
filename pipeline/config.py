"""Réglages (.env facultatif) et constantes du gabarit."""
import os
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


def charger_env(chemin: Path = RACINE / ".env") -> None:
    """Charge le fichier .env s'il existe, sans écraser l'environnement."""
    if not chemin.exists():
        return
    for ligne in chemin.read_text(encoding="utf-8-sig").splitlines():
        ligne = ligne.strip()
        if ligne and not ligne.startswith("#") and "=" in ligne:
            cle, valeur = ligne.split("=", 1)
            os.environ.setdefault(cle.strip(), valeur.strip())


def reglage(nom: str, defaut: str) -> str:
    """Lit un réglage, avec une valeur par défaut."""
    return os.environ.get(nom) or defaut


# Transcription
MODELE_WHISPER = "large-v3-turbo"
PHRASE_MAX_S = 30.0

# Blocs du gabarit, dans l'ordre du film
ORDRE_BLOCS = ["presentation", "recit_1", "recit_2", "recit_3", "vision", "quiz", "message_final"]
BLOCS_RECITS = ["recit_1", "recit_2", "recit_3"]

# Règles du mode « gabarit »
FILM_MIN_S = 300.0
FILM_MAX_S = 480.0
PASSAGES_MIN = 6
PASSAGES_MAX = 10
PASSAGE_MIN_S = 20.0
PASSAGE_MAX_S = 60.0
QUIZ_MIN = 3
QUIZ_MAX = 5
COURT_MIN_S = 1.0  # quiz et message final : réponses courtes admises

# Coupe des passages
MARGE_AVANT_S = 0.15
MARGE_APRES_S = 0.35

# Rendu
LARGEUR, HAUTEUR, IPS = 1280, 720, 24
POLICE = "Segoe UI"
FOND = "0x141414"
DUREE_TITRE_S = 4.0
DUREE_CARTON_S = 3.0
DUREE_PHOTO_S = 4.0
DUREE_GENERIQUE_S = 5.0
VOLUME_MUSIQUE = 0.18


def lufs() -> float:
    """Niveau sonore visé (mesure EBU R128)."""
    return float(reglage("VOLUME_LUFS", "-16"))
