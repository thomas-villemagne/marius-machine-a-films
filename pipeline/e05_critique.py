"""Étape 05 : un second appel IA critique le montage ; une seule correction."""
from typing import Literal

from . import e04_edl, ia
from .commun import Contexte, ecrire_json, lire_json
from .e04_edl import Edl, Matiere, Passage

SORTIE = "05_critique.json"


class Probleme(ia.Strict):
    type: Literal["trou", "repetition", "fin_faible", "duree"]
    passages: list[str]


class ReponseIA(ia.Strict):
    problemes: list[Probleme]
    retirer: list[str]
    ajouter: list[str]


def executer(ctx: Contexte) -> None:
    matiere = e04_edl.charger(ctx)
    edl = Edl.model_validate(lire_json(ctx.fichier("04_edl.json")))
    possibles, _ = e04_edl.candidats(matiere, lire_json(ctx.fichier("03_notes.json")))
    reserve = {f"c{n:02d}": p for n, p in enumerate(
        (p for p in possibles if not e04_edl.chevauche(p, edl.passages)), 1)}
    reponse = ia.demander(ia.consigne("05_critique"), presenter(matiere, edl, reserve), ReponseIA)
    final, bilan = corriger(matiere, edl, reserve, reponse)
    ecrire_json(ctx.fichier(SORTIE), {"critique": reponse.model_dump(), "correction": bilan,
                                      "edl_final": final.model_dump()})
    for p in reponse.problemes:
        print(f"   problème : {p.type} {' '.join(p.passages)}")
    print(f"   {bilan}")


def presenter(matiere: Matiere, edl: Edl, reserve: dict[str, Passage]) -> str:
    """Montage actuel et passages en réserve, avec leur texte."""
    def ligne(ident: str, p: Passage) -> str:
        texte = " ".join(matiere.phrases[i]["texte"] for i in p.ids)
        return f"{ident} | {p.bloc} | {p.fin - p.debut:.0f} s | {texte}"

    montage = "\n".join(ligne(p.pid, p) for p in edl.passages)
    autres = "\n".join(ligne(i, p) for i, p in reserve.items()) or "(aucun)"
    return (f"MODE : {edl.mode}\nDURÉE : {edl.duree_passages:.0f} s\n\n"
            f"MONTAGE\n{montage}\n\nRÉSERVE\n{autres}\n")


def corriger(matiere: Matiere, edl: Edl, reserve: dict, reponse: ReponseIA) -> tuple[Edl, str]:
    """Applique la correction si elle respecte les règles de l'étape 04."""
    if edl.mode == "integral":
        return edl, "mode intégral : critique consignée, aucune réponse retirée"
    connus = {p.pid for p in edl.passages}
    retirer = set(reponse.retirer) & connus
    ajouter = [reserve[i] for i in dict.fromkeys(reponse.ajouter) if i in reserve]
    if not retirer and not ajouter:
        return edl, "aucune correction demandée"
    gardes = [p for p in edl.passages if p.pid not in retirer]
    for p in ajouter:
        if not e04_edl.chevauche(p, gardes):
            gardes.append(p)
    if not gardes:
        return edl, "correction refusée : montage vide"
    nouveau = e04_edl.assembler(matiere, edl.mode, e04_edl.ranger(matiere, gardes), edl.ecartes)
    erreurs = e04_edl.valider(matiere, nouveau)
    if erreurs:
        return edl, "correction refusée : " + " ; ".join(erreurs)
    return nouveau, "correction appliquée"
