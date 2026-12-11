"""Étape 03 : l'IA lit un bloc entier à la fois et note des passages complets."""
from pydantic import Field

from . import ia
from .commun import Contexte, ecrire_json, lire_json

SORTIE = "03_notes.json"


class Proposition(ia.Strict):
    ids: list[str] = Field(min_length=1)
    note: int = Field(ge=0, le=10)
    raison: str  # usage interne : n'apparaît jamais dans le film


class ReponseIA(ia.Strict):
    propositions: list[Proposition]


def executer(ctx: Contexte) -> None:
    phrases = {p["id"]: p for p in lire_json(ctx.fichier("01_transcript.json"))["phrases"]}
    recits = lire_json(ctx.fichier("02_recits.json"))
    ecartees = ids_ecartes(ctx, recits)
    blocs = []
    for bloc in recits["blocs"]:
        utiles = [i for i in bloc["ids"] if i not in ecartees]
        if not utiles:
            continue
        reponse = ia.demander(ia.consigne("03_notes"),
                              presenter(bloc["type"], utiles, phrases), ReponseIA)
        print(f"   {bloc['type']} : {len(reponse.propositions)} passage(s) proposé(s)")
        blocs.append({"type": bloc["type"],
                      "propositions": [p.model_dump() for p in reponse.propositions]})
    ecrire_json(ctx.fichier(SORTIE), {"blocs": blocs})


def ids_ecartes(ctx: Contexte, recits: dict) -> set[str]:
    """Questions, retraits et phrases en alerte : jamais dans le film."""
    alertes = lire_json(ctx.fichier("01_alertes.json"))["alertes"]
    return set(recits["ids_questions"]) | set(recits["ids_exclus"]) | {a["id"] for a in alertes}


def presenter(type_bloc: str, ids: list[str], phrases: dict) -> str:
    """Texte du bloc : identifiant, durée et phrase."""
    lignes = "\n".join(
        f"{i} | {phrases[i]['fin'] - phrases[i]['debut']:.1f} s | {phrases[i]['texte']}"
        for i in ids)
    return f"BLOC : {type_bloc}\n{lignes}\n"
