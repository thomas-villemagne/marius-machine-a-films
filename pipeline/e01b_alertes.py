"""Étape 01b : garde-fou contre les phrases inventées par la transcription."""
from . import ffmpeg
from .commun import Contexte, ecrire_json, lire_json, normaliser

SORTIE = "01_alertes.json"
LISTE_NOIRE = [
    "merci d avoir regarde", "sous titres realises par", "sous titrage",
    "abonnez vous", "amara org", "n oubliez pas de vous abonner",
    "merci a tous d avoir suivi cette video",
]
PART_SILENCE_MAX = 0.6


def executer(ctx: Contexte) -> None:
    phrases = lire_json(ctx.fichier("01_transcript.json"))["phrases"]
    # Seuil relatif au volume du fichier : une vidéo faible n'est pas « muette ».
    seuil = ffmpeg.volume_moyen(ctx.source) - 15
    alertes = verifier(phrases, ffmpeg.silences(ctx.source, seuil))
    ecrire_json(ctx.fichier(SORTIE), {"seuil_silence_db": round(seuil, 1), "alertes": alertes})
    for a in alertes:
        print(f"   À VÉRIFIER {a['id']} ({a['type']}) : {a['texte']}")


def verifier(phrases: list[dict], silences: list[tuple[float, float]]) -> list[dict]:
    """Phrases de la liste noire ou posées sur un silence."""
    alertes = []
    for phrase in phrases:
        texte = normaliser(phrase["texte"])
        longueur = max(phrase["fin"] - phrase["debut"], 0.01)
        couvert = sum(max(0.0, min(phrase["fin"], f) - max(phrase["debut"], d))
                      for d, f in silences)
        motif = None
        if any(interdit in texte for interdit in LISTE_NOIRE):
            motif = "liste_noire"
        elif couvert / longueur > PART_SILENCE_MAX:
            motif = "silence"
        if motif:
            alertes.append({"id": phrase["id"], "type": motif, "texte": phrase["texte"]})
    return alertes
