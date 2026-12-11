"""Étape 06 : rendu du film et des chapitres avec FFmpeg."""
from datetime import date
from pathlib import Path

from . import config, e04_edl, ffmpeg, sous_titres
from .commun import Contexte, lire_fiche, lire_json, suites_contigues
from .e01_transcription import preparer_voix
from .e04_edl import Edl, Matiere, Passage

SORTIE = "06_film.mp4"
NOMS_RECITS = {"recit_1": "Premier récit", "recit_2": "Deuxième récit",
               "recit_3": "Troisième récit"}
TITRE_MOTS_MAX = 10
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]


def executer(ctx: Contexte) -> None:
    matiere = e04_edl.charger(ctx)
    edl = Edl.model_validate(lire_json(ctx.fichier("05_critique.json"))["edl_final"])
    recits = {b["type"]: b for b in lire_json(ctx.fichier("02_recits.json"))["blocs"]}
    atelier = Atelier(ctx, matiere, recits, lire_fiche(ctx.source))
    atelier.chapitres()
    atelier.film(edl)


class Atelier:
    """Fabrique les séquences, puis les assemble."""

    def __init__(self, ctx: Contexte, matiere: Matiere, recits: dict, fiche: dict):
        self.ctx, self.matiere, self.recits, self.fiche = ctx, matiere, recits, fiche
        self.voix = preparer_voix(ctx)
        self.dossier = ctx.travail
        self.compteur = 0

    def film(self, edl: Edl) -> None:
        sequences = [self.carton(*titre_ouverture(self.fiche), config.DUREE_TITRE_S)]
        ouverts = set()
        for p in edl.passages:
            if p.bloc in config.BLOCS_RECITS and p.bloc not in ouverts:
                ouverts.add(p.bloc)
                sequences += self.ouverture_recit(p.bloc, p.debut)
            sequences.append(self.extrait(p))
        sequences.append(self.carton(*generique(self.fiche, date.today()),
                                     config.DUREE_GENERIQUE_S))
        self.assembler(sequences, self.ctx.fichier(SORTIE), musique())

    def chapitres(self) -> None:
        """Chaque récit complet, sans montage créatif ni musique."""
        for nom in config.BLOCS_RECITS:
            suites = suites_contigues(self.matiere.blocs.get(nom, []), self.matiere.ordre)
            passages = [p for s in suites if (p := self.matiere.passage(nom, s, None))]
            if not passages:
                continue
            sequences = self.ouverture_recit(nom, passages[0].debut)
            sequences += [self.extrait(p) for p in passages]
            self.assembler(sequences, self.ctx.dossier / "chapitres" / f"{nom}.mp4", None)

    def ouverture_recit(self, nom: str, instant: float) -> list[str]:
        """Carton de chapitre puis photo du récit en fondu."""
        titre, sous_titre = titre_chapitre(nom, self.recits.get(nom, {}), self.matiere.phrases)
        photo = photo_du_recit(self.ctx.source, nom) or self.image_de_la_video(instant)
        return [self.carton(titre, sous_titre, config.DUREE_CARTON_S), self.photo(photo)]

    def nouveau(self) -> str:
        self.compteur += 1
        return f"seq_{self.compteur:03d}"

    def carton(self, titre: str, sous_titre: str, duree: float) -> str:
        nom = self.nouveau()
        sous_titres.ecrire_carton(self.dossier / f"{nom}.ass", titre, sous_titre, duree)
        fond = f"color=c={config.FOND}:s={config.LARGEUR}x{config.HAUTEUR}:r={config.IPS}"
        return self.encoder(nom, ["-f", "lavfi", "-i", fond, *silence()],
                            f"ass={nom}.ass", "anull", duree)

    def photo(self, image: Path) -> str:
        """Photo avec zoom lent (Ken Burns) et fondus."""
        nom, duree = self.nouveau(), config.DUREE_PHOTO_S
        images = round(duree * config.IPS)
        l, h = config.LARGEUR, config.HAUTEUR
        video = (f"scale={l * 4}:{h * 4}:force_original_aspect_ratio=decrease,"
                 f"pad={l * 4}:{h * 4}:(ow-iw)/2:(oh-ih)/2:color={config.FOND},"
                 f"zoompan=z='1+0.08*on/{images}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                 f":d={images}:s={l}x{h}:fps={config.IPS},"
                 f"fade=t=in:d=0.8,fade=t=out:st={duree - 0.6}:d=0.6")
        return self.encoder(nom, ["-i", image, *silence()], video, "anull", duree)

    def image_de_la_video(self, instant: float) -> Path:
        """Sans photo fournie : une image fixe tirée de la vidéo."""
        image = self.dossier / f"image_{int(instant * 1000):08d}.png"
        ffmpeg.lancer(["-ss", f"{instant + 0.5:.3f}", "-i", self.ctx.source,
                       "-frames:v", "1", image])
        return image

    def extrait(self, p: Passage) -> str:
        """Un passage filmé, avec la voix normalisée et ses sous-titres."""
        nom = self.nouveau()
        duree = p.fin - p.debut
        phrases = [self.matiere.phrases[i] for i in p.ids]
        sous_titres.ecrire_sous_titres(self.dossier / f"{nom}.ass",
                                       sous_titres.evenements(phrases, p.debut, p.fin))
        coupe = ["-ss", f"{p.debut:.3f}", "-t", f"{duree:.3f}"]
        video = (f"scale={config.LARGEUR}:{config.HAUTEUR}:force_original_aspect_ratio=decrease,"
                 f"pad={config.LARGEUR}:{config.HAUTEUR}:(ow-iw)/2:(oh-ih)/2:color={config.FOND},"
                 f"setsar=1,fps={config.IPS},tpad=stop_mode=clone:stop_duration=1,"
                 f"ass={nom}.ass")
        son = f"afade=t=in:d=0.08,afade=t=out:st={max(duree - 0.15, 0):.3f}:d=0.15"
        return self.encoder(nom, [*coupe, "-i", self.ctx.source, *coupe, "-i", self.voix],
                            video, son, duree)

    def encoder(self, nom: str, entrees: list, video: str, son: str, duree: float) -> str:
        """Toutes les séquences au même format ; son non compressé avant le mixage."""
        duree = round(duree * config.IPS) / config.IPS  # nombre entier d'images
        ffmpeg.lancer([*entrees, "-filter_complex",
                       f"[0:v:0]{video},format=yuv420p[v];[1:a:0]{son},apad[a]",
                       "-map", "[v]", "-map", "[a]", "-t", f"{duree:.4f}",
                       "-r", config.IPS, "-c:v", "libx264", "-preset", "medium", "-crf", "19",
                       "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", f"{nom}.mkv"],
                      self.dossier)
        return f"{nom}.mkv"

    def assembler(self, sequences: list[str], sortie: Path, fond_sonore: Path | None) -> None:
        """Colle les séquences, ajoute la musique, normalise le volume final."""
        sortie.parent.mkdir(parents=True, exist_ok=True)
        liste = self.dossier / f"liste_{sortie.stem}.txt"
        liste.write_text("".join(f"file '{s}'\n" for s in sequences), encoding="utf-8")
        entrees = ["-f", "concat", "-safe", "0", "-i", liste.name]
        graphe = "[0:a]"
        if fond_sonore:
            entrees += ["-stream_loop", "-1", "-i", fond_sonore]
            # La musique s'efface automatiquement sous la voix.
            graphe = ("[0:a]asplit=2[voix][cle];"
                      f"[1:a]aresample=48000,volume={config.VOLUME_MUSIQUE}[fond];"
                      "[fond][cle]sidechaincompress=threshold=0.02:ratio=8"
                      ":attack=20:release=600[discret];"
                      "[voix][discret]amix=inputs=2:duration=first:normalize=0[mix];[mix]")
        total = ffmpeg_duree_liste(self.dossier, sequences)
        final = ffmpeg.filtre_loudnorm([*entrees, "-t", f"{total:.3f}"], graphe, self.dossier)
        provisoire = sortie.with_name("tmp_" + sortie.name)
        ffmpeg.lancer([*entrees, "-filter_complex", final, "-map", "0:v", "-map", "[son]",
                       "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.3f}",
                       "-movflags", "+faststart", provisoire], self.dossier)
        provisoire.replace(sortie)
        print(f"   {sortie.name} : {total:.0f} s")


def ffmpeg_duree_liste(dossier: Path, sequences: list[str]) -> float:
    return sum(ffmpeg.duree(dossier / s) for s in sequences)


def silence() -> list[str]:
    return ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]


def titre_ouverture(fiche: dict) -> tuple[str, str]:
    """Uniquement les données de la fiche : rien n'est inventé."""
    nom = " ".join(x for x in (fiche.get("prenom"), fiche.get("nom")) if x)
    annee = fiche.get("annee_naissance")
    naissance = f"{fiche.get('accord', 'né(e)')} en {annee}" if annee else ""
    return (nom or "Un récit de vie"), naissance


def generique(fiche: dict, jour: date) -> tuple[str, str]:
    prenom, pour = fiche.get("prenom"), fiche.get("destinataires")
    titre = f"Raconté par {prenom}" if prenom else "Fin"
    if prenom and pour:
        titre += f",\npour {pour}"
    return titre, f"{jour.day} {MOIS[jour.month - 1]} {jour.year}"


def titre_chapitre(nom: str, bloc: dict, phrases: dict) -> tuple[str, str]:
    """Mots exacts de la personne s'ils sont assez courts, sinon numéro du récit."""
    ident = bloc.get("titre_id")
    if ident in phrases:
        texte = phrases[ident]["texte"].strip().rstrip(".,;:…")
        if len(texte.split()) <= TITRE_MOTS_MAX:
            return f"« {texte} »", NOMS_RECITS[nom]
    return NOMS_RECITS[nom], ""


def photo_du_recit(video: Path, nom: str) -> Path | None:
    """inbox/<nom de la vidéo>/photos/recit_1.jpg"""
    dossier = video.parent / video.stem / "photos"
    for extension in (".jpg", ".jpeg", ".png"):
        if (chemin := dossier / (nom + extension)).exists():
            return chemin
    return None


def musique() -> Path | None:
    """Premier morceau posé dans assets/musique/, s'il y en a un."""
    dossier = config.RACINE / "assets" / "musique"
    morceaux = sorted(p for p in dossier.glob("*")
                      if p.suffix.lower() in (".mp3", ".wav", ".m4a", ".flac", ".ogg"))
    return morceaux[0] if morceaux else None
