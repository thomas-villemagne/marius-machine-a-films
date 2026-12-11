"""Machine à films : python film.py "inbox/ma vidéo.mp4" """
import argparse
import sys
import time
from pathlib import Path

from pipeline import (config, e01_transcription, e01b_alertes, e02_recits, e03_notes,
                      e04_edl, e05_critique, e06_rendu)
from pipeline.commun import Contexte, ErreurPipeline, ecrire_json, id_run, lire_json

ETAPES = [
    ("01  Transcription", e01_transcription),
    ("01b Alertes", e01b_alertes),
    ("02  Blocs", e02_recits),
    ("03  Notes", e03_notes),
    ("04  Montage", e04_edl),
    ("05  Critique", e05_critique),
    ("06  Rendu", e06_rendu),
]


def preparer(video: Path, runs: Path, moteur: str) -> Contexte:
    """Crée le dossier du run et vérifie qu'il correspond bien à cette vidéo."""
    if not video.is_file():
        raise ErreurPipeline(f"Vidéo introuvable : {video}")
    ctx = Contexte(source=video.resolve(), dossier=(runs / id_run(video)).resolve(),
                   moteur_transcription=moteur)
    fiche = ctx.fichier("source.json")
    identite = {"video": str(ctx.source), "octets": ctx.source.stat().st_size}
    if fiche.exists() and lire_json(fiche) != identite:
        raise ErreurPipeline(f"{ctx.dossier} appartient à une autre vidéo. "
                             "Renommer la vidéo ou supprimer ce dossier.")
    ecrire_json(fiche, identite)
    return ctx


def executer(ctx: Contexte) -> None:
    """Enchaîne les étapes ; celle dont le fichier existe est sautée."""
    for titre, module in ETAPES:
        if ctx.fichier(module.SORTIE).exists():
            print(f"{titre} : déjà fait ({module.SORTIE})")
            continue
        print(f"{titre}…", flush=True)
        depart = time.monotonic()
        module.executer(ctx)
        print(f"   fait en {time.monotonic() - depart:.0f} s")
    print(f"\nFilm : {ctx.fichier(e06_rendu.SORTIE)}")


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        flux.reconfigure(encoding="utf-8", errors="replace")
    config.charger_env()
    analyse = argparse.ArgumentParser(description="De l'interview au film.")
    analyse.add_argument("video", type=Path)
    analyse.add_argument("--moteur", default="whisper-turbo",
                         choices=["whisper-turbo", "whisperx", "assemblyai"])
    analyse.add_argument("--runs", type=Path, default=config.RACINE / "runs")
    args = analyse.parse_args()
    try:
        executer(preparer(args.video, args.runs, args.moteur))
    except ErreurPipeline as erreur:
        print(f"\nARRÊT : {erreur}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
