"""Outils partagés : identifiant de run, fichiers JSON, texte."""
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path


class ErreurPipeline(Exception):
    """Erreur expliquée à l'utilisateur, sans trace technique."""


@dataclass
class Contexte:
    """Chemins d'une exécution."""
    source: Path
    dossier: Path
    moteur_transcription: str = "whisper-turbo"

    @property
    def travail(self) -> Path:
        chemin = self.dossier / "travail"
        chemin.mkdir(parents=True, exist_ok=True)
        return chemin

    def fichier(self, nom: str) -> Path:
        return self.dossier / nom


def sans_accents(texte: str) -> str:
    """Retire les accents."""
    decompose = unicodedata.normalize("NFKD", texte)
    return "".join(c for c in decompose if not unicodedata.combining(c))


def normaliser(texte: str) -> str:
    """Minuscules, sans accents ni ponctuation : pour comparer des phrases."""
    texte = sans_accents(texte.lower())
    return " ".join(re.sub(r"[^a-z0-9]+", " ", texte).split())


def id_run(video: Path) -> str:
    """Identifiant sans espaces ni accents, tiré du nom de la vidéo."""
    return normaliser(video.stem).replace(" ", "-") or "video"


def lire_json(chemin: Path):
    """Lit un fichier JSON (accepte le BOM du Bloc-notes)."""
    return json.loads(chemin.read_text(encoding="utf-8-sig"))


def ecrire_json(chemin: Path, donnees) -> None:
    """Écrit d'abord à côté puis renomme : un fichier présent est complet."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    provisoire = chemin.with_name(chemin.name + ".tmp")
    provisoire.write_text(json.dumps(donnees, ensure_ascii=False, indent=2), encoding="utf-8")
    provisoire.replace(chemin)


def lire_fiche(video: Path) -> dict:
    """Fiche facultative posée à côté de la vidéo (même nom, en .json)."""
    chemin = video.with_suffix(".json")
    return lire_json(chemin) if chemin.exists() else {}


def suites_contigues(ids: list[str], ordre: dict[str, int]) -> list[list[str]]:
    """Découpe une liste d'identifiants en suites qui se suivent dans la transcription."""
    suites: list[list[str]] = []
    for ident in sorted(ids, key=ordre.__getitem__):
        if suites and ordre[ident] == ordre[suites[-1][-1]] + 1:
            suites[-1].append(ident)
        else:
            suites.append([ident])
    return suites
