"""Étape 04 : Python choisit les passages, puis valide la liste de montage à blanc."""
from pathlib import Path

from pydantic import Field

from . import config, ia
from .commun import (Contexte, ErreurPipeline, ecrire_json, lire_json, normaliser,
                     suites_contigues)
from .e03_notes import ids_ecartes

SORTIE = "04_edl.json"
HESITATIONS = {"euh", "heu", "euhh", "hum", "hmm", "mmh", "mh"}


class Passage(ia.Strict):
    pid: str
    bloc: str
    ids: list[str] = Field(min_length=1)
    debut: float = Field(ge=0)
    fin: float = Field(gt=0)
    note: int | None


class Edl(ia.Strict):
    mode: str
    source: str
    duree_source: float
    passages: list[Passage] = Field(min_length=1)
    duree_passages: float
    ecartes: list[str]


class Matiere:
    """Tout ce qu'il faut pour construire et vérifier une liste de montage."""

    def __init__(self, transcript: dict, recits: dict, ecartees: set[str]):
        self.liste = transcript["phrases"]
        self.phrases = {p["id"]: p for p in self.liste}
        self.ordre = {p["id"]: n for n, p in enumerate(self.liste)}
        self.duree = transcript["duree"]
        self.source = transcript["source"]
        self.ecartees = ecartees
        self.blocs = {b["type"]: [i for i in b["ids"] if i not in ecartees]
                      for b in recits["blocs"]}

    def bornes(self, ids: list[str]) -> tuple[float, float] | None:
        """Temps de coupe d'un passage, hésitations de début et de fin retirées."""
        mots = [m for i in ids for m in self.phrases[i]["mots"]]
        utiles = [n for n, m in enumerate(mots) if normaliser(m["mot"]) not in HESITATIONS]
        if not utiles:
            return None
        premier, dernier = utiles[0], utiles[-1]
        tous = [m for p in self.liste for m in p["mots"]]
        rang = sum(len(p["mots"]) for p in self.liste[:self.ordre[ids[0]]])
        i, j = rang + premier, rang + dernier
        # La marge ne mord jamais sur le mot voisin.
        plancher = tous[i - 1]["fin"] if i > 0 else 0.0
        plafond = tous[j + 1]["debut"] if j + 1 < len(tous) else self.duree
        debut = max(tous[i]["debut"] - config.MARGE_AVANT_S, min(plancher, tous[i]["debut"]), 0.0)
        fin = min(tous[j]["fin"] + config.MARGE_APRES_S, max(plafond, tous[j]["fin"]), self.duree)
        return round(debut, 3), round(fin, 3)

    def passage(self, bloc: str, ids: list[str], note: int | None) -> Passage | None:
        bornes = self.bornes(ids)
        if not bornes or bornes[1] <= bornes[0]:
            return None
        return Passage(pid="", bloc=bloc, ids=ids, debut=bornes[0], fin=bornes[1], note=note)

    def motif_rejet(self, bloc: str, ids: list[str]) -> str | None:
        """Pourquoi une proposition de l'IA est refusée (None si elle est valable)."""
        if any(i not in self.phrases for i in ids):
            return "identifiant inexistant"
        if any(i in self.ecartees for i in ids):
            return "question, retrait ou alerte"
        if any(i not in self.blocs.get(bloc, []) for i in ids):
            return "hors du bloc"
        rangs = [self.ordre[i] for i in ids]
        if rangs != list(range(rangs[0], rangs[0] + len(rangs))):
            return "phrases non consécutives"
        return None


def duree_de(p: Passage) -> float:
    return p.fin - p.debut


def limites(bloc: str) -> tuple[float, float]:
    """Durée admise d'un passage selon son bloc."""
    mini = config.COURT_MIN_S if bloc in ("quiz", "message_final") else config.PASSAGE_MIN_S
    return mini, config.PASSAGE_MAX_S


def candidats(matiere: Matiere, notes: dict) -> tuple[list[Passage], list[str]]:
    """Propositions valables de l'étape 03, et liste des rejets."""
    retenus, rejets = [], []
    for bloc in notes["blocs"]:
        for prop in bloc["propositions"]:
            nom, ids = bloc["type"], prop["ids"]
            motif = matiere.motif_rejet(nom, ids)
            p = None if motif else matiere.passage(nom, ids, prop["note"])
            if not motif and p is None:
                motif = "passage vide"
            if p:
                mini, maxi = limites(nom)
                if not mini <= duree_de(p) <= maxi:
                    motif = f"durée {duree_de(p):.0f} s hors de {mini:.0f}-{maxi:.0f} s"
            if motif:
                rejets.append(f"{nom} {ids[0]}-{ids[-1]} : {motif}")
            else:
                retenus.append(p)
    return retenus, rejets


def est_integral(matiere: Matiere) -> bool:
    """Matière trop courte pour un film de 5 min : on garde toutes les réponses."""
    return sum(duree_de(p) for p in tout_garder(matiere)) < config.FILM_MIN_S


def tout_garder(matiere: Matiere) -> list[Passage]:
    """Toutes les réponses, dans l'ordre du gabarit."""
    passages = []
    for nom in config.ORDRE_BLOCS:
        for suite in suites_contigues(matiere.blocs.get(nom, []), matiere.ordre):
            p = matiere.passage(nom, suite, None)
            if p:
                passages.append(p)
    return passages


def chevauche(p: Passage, choisis: list[Passage]) -> bool:
    return any(set(p.ids) & set(c.ids) for c in choisis)


def choisir(matiere: Matiere, possibles: list[Passage]) -> list[Passage]:
    """Mode gabarit : le meilleur passage de chaque bloc, puis des compléments."""
    tries = sorted(possibles, key=lambda p: (-(p.note or 0), matiere.ordre[p.ids[0]]))
    quotas = {"presentation": 1, "recit_1": 2, "recit_2": 2, "recit_3": 2,
              "vision": 2, "quiz": config.QUIZ_MAX, "message_final": 1}
    choisis: list[Passage] = []

    def total() -> float:
        return sum(duree_de(p) for p in choisis)

    def principaux() -> int:
        """Le quiz compte pour une seule séquence."""
        return sum(p.bloc != "quiz" for p in choisis) + any(p.bloc == "quiz" for p in choisis)

    def ajouter(p: Passage) -> None:
        deja = sum(c.bloc == p.bloc for c in choisis)
        nouveau = p.bloc != "quiz" or deja == 0
        if (deja < quotas[p.bloc] and not chevauche(p, choisis)
                and total() + duree_de(p) <= config.FILM_MAX_S
                and principaux() + nouveau <= config.PASSAGES_MAX):
            choisis.append(p)

    for nom in config.ORDRE_BLOCS:  # un passage par bloc
        meilleur = next((p for p in tries if p.bloc == nom), None)
        if meilleur:
            ajouter(meilleur)
    for p in tries:  # quiz au rythme rapide
        if p.bloc == "quiz":
            ajouter(p)
    for p in tries:  # compléments
        if total() >= config.FILM_MIN_S and principaux() >= config.PASSAGES_MIN:
            break
        ajouter(p)
    return ranger(matiere, choisis)


def ranger(matiere: Matiere, passages: list[Passage]) -> list[Passage]:
    """Ordre du gabarit, puis ordre de la parole ; numérotation p01, p02…"""
    ordonnes = sorted(passages, key=lambda p: (config.ORDRE_BLOCS.index(p.bloc),
                                               matiere.ordre[p.ids[0]]))
    return [p.model_copy(update={"pid": f"p{n:02d}"}) for n, p in enumerate(ordonnes, 1)]


def valider(matiere: Matiere, edl: Edl) -> list[str]:
    """Validation à blanc : fichiers, temps, continuité, doublons, règles du mode."""
    erreurs, vus = [], set()
    if not Path(edl.source).exists():
        erreurs.append(f"vidéo source introuvable : {edl.source}")
    rangs = [config.ORDRE_BLOCS.index(p.bloc) for p in edl.passages]
    if rangs != sorted(rangs):
        erreurs.append("ordre du gabarit non respecté")
    for p in edl.passages:
        motif = matiere.motif_rejet(p.bloc, p.ids)
        if motif:
            erreurs.append(f"{p.pid} : {motif}")
        if not 0 <= p.debut < p.fin <= matiere.duree + 0.05:
            erreurs.append(f"{p.pid} : temps hors de la vidéo")
        if vus & set(p.ids):
            erreurs.append(f"{p.pid} : phrase en double")
        vus |= set(p.ids)
    if edl.mode == "gabarit":
        erreurs += regles_gabarit(edl.passages)
    return erreurs


def regles_gabarit(passages: list[Passage]) -> list[str]:
    """Nombre de passages, durées et quiz."""
    erreurs = []
    quiz = sum(p.bloc == "quiz" for p in passages)
    nombre = len(passages) - quiz + bool(quiz)
    total = sum(duree_de(p) for p in passages)
    if not config.PASSAGES_MIN <= nombre <= config.PASSAGES_MAX:
        erreurs.append(f"{nombre} passages (attendu {config.PASSAGES_MIN} à {config.PASSAGES_MAX})")
    if not config.FILM_MIN_S <= total <= config.FILM_MAX_S:
        erreurs.append(f"durée {total:.0f} s (attendu {config.FILM_MIN_S:.0f} à "
                       f"{config.FILM_MAX_S:.0f} s)")
    if quiz and not config.QUIZ_MIN <= quiz <= config.QUIZ_MAX:
        erreurs.append(f"quiz : {quiz} réponses (attendu {config.QUIZ_MIN} à {config.QUIZ_MAX})")
    for p in passages:
        mini, maxi = limites(p.bloc)
        if not mini <= duree_de(p) <= maxi:
            erreurs.append(f"{p.pid} : durée {duree_de(p):.0f} s")
    return erreurs


def assembler(matiere: Matiere, mode: str, passages: list[Passage], ecartes: list[str]) -> Edl:
    return Edl(mode=mode, source=matiere.source, duree_source=matiere.duree, passages=passages,
               duree_passages=round(sum(duree_de(p) for p in passages), 2), ecartes=ecartes)


def charger(ctx: Contexte) -> Matiere:
    recits = lire_json(ctx.fichier("02_recits.json"))
    return Matiere(lire_json(ctx.fichier("01_transcript.json")), recits, ids_ecartes(ctx, recits))


def executer(ctx: Contexte) -> None:
    matiere = charger(ctx)
    possibles, rejets = candidats(matiere, lire_json(ctx.fichier("03_notes.json")))
    if est_integral(matiere):
        mode, passages = "integral", ranger(matiere, tout_garder(matiere))
    else:
        mode, passages = "gabarit", choisir(matiere, possibles)
    if not passages:
        raise ErreurPipeline("Aucun passage utilisable.\n" + "\n".join(rejets))
    edl = assembler(matiere, mode, passages, rejets)
    erreurs = valider(matiere, edl)
    if erreurs:
        raise ErreurPipeline("Liste de montage refusée :\n- " + "\n- ".join(erreurs + rejets))
    ecrire_json(ctx.fichier(SORTIE), edl.model_dump())
    print(f"   mode {mode} : {len(passages)} passage(s), {edl.duree_passages:.0f} s")
