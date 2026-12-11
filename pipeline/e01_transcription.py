"""Étape 01 : transcription au mot et découpage en phrases numérotées."""
from . import config, ffmpeg
from .commun import Contexte, ErreurPipeline, ecrire_json, lire_fiche

SORTIE = "01_transcript.json"
AMORCE = "Bonjour. Voici une interview en français, bien ponctuée. Euh, oui, alors…"
FINS = (".", "?", "!", "…")


def executer(ctx: Contexte) -> None:
    if ctx.moteur_transcription != "whisper-turbo":
        raise ErreurPipeline(f"Moteur « {ctx.moteur_transcription} » non disponible : "
                             "seul whisper-turbo est codé à l'étape 1.")
    voix = preparer_voix(ctx)
    mots = transcrire(voix, lire_fiche(ctx.source))
    if not mots:
        raise ErreurPipeline("Aucune parole détectée dans la vidéo.")
    ecrire_json(ctx.fichier(SORTIE), {
        "source": str(ctx.source),
        "duree": ffmpeg.duree(ctx.source),
        "moteur": ctx.moteur_transcription,
        "modele": config.MODELE_WHISPER,
        "phrases": decouper_phrases(mots),
    })


def preparer_voix(ctx: Contexte):
    """Voix normalisée, réutilisée à la transcription et au rendu."""
    voix = ctx.travail / "voix.wav"
    if not voix.exists():
        ffmpeg.normaliser_voix(ctx.source, voix)
    return voix


def transcrire(voix, fiche: dict) -> list[dict]:
    """faster-whisper en local ; renvoie la liste des mots avec leurs temps."""
    try:
        from faster_whisper import WhisperModel
    except ImportError as erreur:
        raise ErreurPipeline("faster-whisper n'est pas installé : "
                             "pip install -r requirements.txt (voir README.md).") from erreur
    modele = WhisperModel(config.MODELE_WHISPER, device="cpu", compute_type="int8")
    noms = [fiche.get("prenom"), fiche.get("nom"), *fiche.get("prenoms_cites", [])]
    amorce = " ".join([AMORCE, *(n + "." for n in noms if n)])
    segments, _ = modele.transcribe(str(voix), language="fr", word_timestamps=True,
                                    initial_prompt=amorce, vad_filter=True)
    mots = []
    for segment in segments:
        print(f"   {segment.start:7.1f} s  {segment.text.strip()}")
        mots += [{"mot": m.word, "debut": round(m.start, 3), "fin": round(m.end, 3),
                  "proba": round(m.probability, 3)} for m in segment.words or []]
    return mots


def decouper_phrases(mots: list[dict]) -> list[dict]:
    """Coupe sur la ponctuation forte, puis les phrases trop longues sur une pause."""
    groupes, courant = [], []
    for mot in mots:
        courant.append(mot)
        if mot["mot"].rstrip(' "»').endswith(FINS):
            groupes.append(courant)
            courant = []
    if courant:
        groupes.append(courant)
    morceaux = [m for g in groupes for m in couper_longue(g)]
    return [{
        "id": f"s{n:04d}",
        "debut": g[0]["debut"],
        "fin": g[-1]["fin"],
        "texte": "".join(m["mot"] for m in g).strip(),
        "mots": g,
    } for n, g in enumerate(morceaux, 1)]


def couper_longue(mots: list[dict]) -> list[list[dict]]:
    """Au-delà de la durée maximale, coupe à la plus longue pause."""
    if len(mots) < 2 or mots[-1]["fin"] - mots[0]["debut"] <= config.PHRASE_MAX_S:
        return [mots]
    coupe = max(range(1, len(mots)), key=lambda i: mots[i]["debut"] - mots[i - 1]["fin"])
    return couper_longue(mots[:coupe]) + couper_longue(mots[coupe:])
