"""Étape 02 : découpage en blocs. L'IA désigne des identifiants, Python vérifie."""
import re
from typing import Literal

from . import config, ia
from .commun import Contexte, ErreurPipeline, ecrire_json, lire_json, normaliser

SORTIE = "02_recits.json"
RETRAIT = re.compile(r"\b(ne )?(gardez|garde|mettez|mets) pas (ca|cela)\b")
TypeBloc = Literal["presentation", "recit_1", "recit_2", "recit_3",
                   "vision", "quiz", "message_final"]


class BlocIA(ia.Strict):
    type: TypeBloc
    debut_id: str
    fin_id: str
    titre_id: str | None


class ReponseIA(ia.Strict):
    blocs: list[BlocIA]
    ids_questions: list[str]
    ids_exclus: list[str]


def executer(ctx: Contexte) -> None:
    phrases = lire_json(ctx.fichier("01_transcript.json"))["phrases"]
    lignes = "\n".join(f"{p['id']} | {p['texte']}" for p in phrases)
    reponse = ia.demander(ia.consigne("02_recits"), f"TRANSCRIPTION\n{lignes}\n", ReponseIA)
    resultat = construire(phrases, reponse)
    ecrire_json(ctx.fichier(SORTIE), resultat)
    for bloc in resultat["blocs"]:
        print(f"   {bloc['type']:14} {bloc['ids'][0]} → {bloc['ids'][-1]}")
    for avertissement in resultat["avertissements"]:
        print(f"   Attention : {avertissement}")


def construire(phrases: list[dict], reponse: ReponseIA) -> dict:
    """Vérifie la réponse et attribue chaque phrase à un seul bloc."""
    ids = [p["id"] for p in phrases]
    ordre = {i: n for n, i in enumerate(ids)}
    avertissements = []
    attribution: dict[str, str] = {}
    titres = {}
    for bloc in reponse.blocs:
        if bloc.debut_id not in ordre or bloc.fin_id not in ordre \
                or ordre[bloc.debut_id] > ordre[bloc.fin_id]:
            avertissements.append(f"bloc {bloc.type} rejeté : plage inexistante")
            continue
        for ident in ids[ordre[bloc.debut_id]:ordre[bloc.fin_id] + 1]:
            attribution.setdefault(ident, bloc.type)
        titres[bloc.type] = bloc.titre_id
    if not attribution:
        raise ErreurPipeline("Découpage inutilisable : aucun bloc valide.")

    questions = _connus(reponse.ids_questions, ordre, "question", avertissements)
    exclus = _connus(reponse.ids_exclus, ordre, "exclusion", avertissements)
    # Aucune phrase perdue : une phrase hors bloc rejoint le bloc précédent.
    courant = next(attribution[i] for i in ids if i in attribution)
    for ident in ids:
        if ident not in attribution:
            attribution[ident] = courant
            if ident not in questions:
                avertissements.append(f"{ident} hors bloc, rattaché à {courant}")
        courant = attribution[ident]
    exclus |= retraits_demandes(phrases, attribution, questions)

    blocs = []
    for nom in config.ORDRE_BLOCS:
        membres = [i for i in ids if attribution[i] == nom]
        if not membres:
            continue
        titre = titres.get(nom)
        if titre not in membres or titre in questions | exclus:
            titre = None
        blocs.append({"type": nom, "ids": membres, "titre_id": titre})
    return {"blocs": blocs, "ids_questions": sorted(questions),
            "ids_exclus": sorted(exclus), "avertissements": avertissements}


def _connus(ids: list[str], ordre: dict, role: str, avertissements: list) -> set[str]:
    """Garde les identifiants existants, signale les autres."""
    for ident in ids:
        if ident not in ordre:
            avertissements.append(f"{role} rejetée : {ident} n'existe pas")
    return {i for i in ids if i in ordre}


def retraits_demandes(phrases: list[dict], attribution: dict, questions: set) -> set[str]:
    """« Ne gardez pas ça » : retire la phrase et la réponse qui la précède."""
    retires = set()
    for rang, phrase in enumerate(phrases):
        if not RETRAIT.search(normaliser(phrase["texte"])):
            continue
        retires.add(phrase["id"])
        for avant in reversed(phrases[:rang]):
            if avant["id"] in questions or attribution[avant["id"]] != attribution[phrase["id"]]:
                break
            retires.add(avant["id"])
    return retires
