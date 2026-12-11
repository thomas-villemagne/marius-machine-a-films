"""Appels à FFmpeg et ffprobe (toujours une liste d'arguments, jamais de shell)."""
import json
import re
import subprocess
from pathlib import Path

from . import config
from .commun import ErreurPipeline


def lancer(args: list, dossier: Path | None = None, outil: str = "ffmpeg") -> str:
    """Lance FFmpeg et renvoie sa sortie d'erreur (là où il écrit ses mesures)."""
    commande = [outil] + (["-hide_banner", "-nostdin", "-y"] if outil == "ffmpeg" else [])
    commande += [str(a) for a in args]
    resultat = subprocess.run(commande, cwd=dossier, capture_output=True,
                              encoding="utf-8", errors="replace")
    if resultat.returncode != 0:
        raise ErreurPipeline(f"{outil} a échoué :\n{resultat.stderr[-2000:]}")
    return resultat.stdout if outil == "ffprobe" else resultat.stderr


def duree(chemin: Path) -> float:
    """Durée d'un média en secondes."""
    sortie = lancer(["-v", "error", "-show_entries", "format=duration", "-of", "json", chemin],
                    outil="ffprobe")
    return float(json.loads(sortie)["format"]["duration"])


def volume_moyen(chemin: Path) -> float:
    """Volume moyen en dB."""
    sortie = lancer(["-nostats", "-i", chemin, "-vn", "-af", "volumedetect", "-f", "null", "-"])
    trouve = re.search(r"mean_volume:\s*(-?[\d.]+) dB", sortie)
    if not trouve:
        raise ErreurPipeline(f"Pas de piste audio exploitable dans {chemin.name}")
    return float(trouve.group(1))


def silences(chemin: Path, seuil_db: float, duree_min: float = 0.5) -> list[tuple[float, float]]:
    """Intervalles de silence (début, fin)."""
    sortie = lancer(["-nostats", "-i", chemin, "-vn", "-af",
                     f"silencedetect=noise={seuil_db:.1f}dB:d={duree_min}", "-f", "null", "-"])
    debuts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", sortie)]
    fins = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", sortie)]
    if len(fins) < len(debuts):  # silence jusqu'à la fin du fichier
        fins.append(duree(chemin))
    return list(zip(debuts, fins))


def _mesurer_loudnorm(entrees: list, graphe: str, cible: str, dossier: Path | None) -> dict:
    """Première passe de loudnorm : mesure."""
    filtre = f"{graphe}loudnorm={cible}:print_format=json[mesure]"
    sortie = lancer(["-nostats", *entrees, "-filter_complex", filtre,
                     "-map", "[mesure]", "-f", "null", "-"], dossier)
    return json.loads(sortie[sortie.rindex("{"):sortie.rindex("}") + 1])


def filtre_loudnorm(entrees: list, graphe: str, dossier: Path | None = None) -> str:
    """Construit le graphe audio normalisé en 2 passes (EBU R128).

    `graphe` se termine par l'étiquette à normaliser, ex. « [0:a] ».
    """
    cible = f"I={config.lufs()}:TP=-1.5:LRA=11"
    m = _mesurer_loudnorm(entrees, graphe, cible, dossier)
    if "inf" in str(m["input_i"]):  # piste muette : rien à normaliser
        return f"{graphe}aresample=48000[son]"
    return (f"{graphe}loudnorm={cible}:linear=true"
            f":measured_I={m['input_i']}:measured_TP={m['input_tp']}"
            f":measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}"
            f":offset={m['target_offset']},aresample=48000[son]")


def normaliser_voix(video: Path, sortie: Path) -> None:
    """Extrait la voix de la vidéo et la normalise (même échelle de temps)."""
    entrees = ["-i", video]
    graphe = filtre_loudnorm(entrees, "[0:a:0]")
    provisoire = sortie.with_name("tmp_" + sortie.name)
    lancer([*entrees, "-filter_complex", graphe, "-map", "[son]", "-vn",
            "-c:a", "pcm_s16le", "-ac", "2", provisoire])
    provisoire.replace(sortie)
