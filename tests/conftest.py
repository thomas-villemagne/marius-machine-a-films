"""Données fictives partagées par les tests."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def fabriquer_mots(texte: str, debut: float, duree: float) -> list[dict]:
    """Mots répartis régulièrement sur la durée."""
    liste = texte.split()
    pas = duree / len(liste)
    return [{"mot": " " + m, "debut": round(debut + n * pas, 3),
             "fin": round(debut + (n + 1) * pas - 0.05, 3)} for n, m in enumerate(liste)]


def fabriquer_phrases(textes: list[str], duree: float) -> list[dict]:
    """Une phrase de `duree` secondes par texte, séparées d'une seconde."""
    phrases = []
    for n, texte in enumerate(textes):
        mots = fabriquer_mots(texte, 1 + n * (duree + 1), duree)
        phrases.append({"id": f"s{n + 1:04d}", "debut": mots[0]["debut"],
                        "fin": mots[-1]["fin"], "texte": texte, "mots": mots})
    return phrases
