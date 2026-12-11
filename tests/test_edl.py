from conftest import fabriquer_phrases

from pipeline import e04_edl, e05_critique


def matiere(blocs: dict[str, int], duree_phrase: float, ecartees=()):
    """`blocs` : nombre de phrases par bloc, dans l'ordre."""
    total = sum(blocs.values())
    phrases = fabriquer_phrases(["Une phrase assez longue pour le test."] * total, duree_phrase)
    recits, rang = {"blocs": []}, 0
    for nom, nombre in blocs.items():
        recits["blocs"].append({"type": nom, "ids": [p["id"] for p in phrases[rang:rang + nombre]]})
        rang += nombre
    transcript = {"phrases": phrases, "duree": phrases[-1]["fin"] + 2, "source": __file__}
    return e04_edl.Matiere(transcript, recits, set(ecartees))


def notes(m, taille: int = 1):
    """Une proposition par tranche de `taille` phrases."""
    return {"blocs": [{"type": nom, "propositions": [
        {"ids": ids[n:n + taille], "note": 5, "raison": ""} for n in range(0, len(ids), taille)]}
        for nom, ids in m.blocs.items()]}


def test_integral_garde_tout_sauf_les_ecartees():
    m = matiere({"presentation": 3, "recit_1": 4}, 5, ecartees=["s0005"])
    assert e04_edl.est_integral(m)
    passages = e04_edl.ranger(m, e04_edl.tout_garder(m))
    assert [i for p in passages for i in p.ids] == [
        "s0001", "s0002", "s0003", "s0004", "s0006", "s0007"]
    assert e04_edl.valider(m, e04_edl.assembler(m, "integral", passages, [])) == []


def test_propositions_invalides_rejetees():
    m = matiere({"presentation": 3, "recit_1": 3}, 25, ecartees=["s0002"])
    mauvaises = {"blocs": [{"type": "presentation", "propositions": [
        {"ids": ids, "note": 9, "raison": ""}
        for ids in (["s9999"], ["s0002"], ["s0004"], ["s0001", "s0003"])]}]}
    retenus, rejets = e04_edl.candidats(m, mauvaises)
    assert retenus == [] and len(rejets) == 4


def test_gabarit_respecte_les_regles():
    blocs = {"presentation": 3, "recit_1": 4, "recit_2": 4, "recit_3": 4,
             "vision": 4, "message_final": 1}
    m = matiere(blocs, 35)
    assert not e04_edl.est_integral(m)
    possibles, _ = e04_edl.candidats(m, notes(m))
    edl = e04_edl.assembler(m, "gabarit", e04_edl.choisir(m, possibles), [])
    assert e04_edl.valider(m, edl) == []
    assert edl.passages[0].bloc == "presentation"
    assert edl.passages[-1].bloc == "message_final"


def test_hesitations_retirees_aux_extremites():
    m = matiere({"recit_1": 1}, 5)
    mots = m.phrases["s0001"]["mots"]
    mots[0]["mot"] = " Euh,"
    debut, _ = m.bornes(["s0001"])
    assert debut >= mots[0]["fin"]


def test_correction_invalide_refusee():
    m = matiere({"presentation": 3, "recit_1": 4, "recit_2": 4, "recit_3": 4,
                 "vision": 4, "message_final": 1}, 35)
    possibles, _ = e04_edl.candidats(m, notes(m))
    edl = e04_edl.assembler(m, "gabarit", e04_edl.choisir(m, possibles), [])
    demande = e05_critique.ReponseIA(problemes=[], ajouter=[],
                                     retirer=[p.pid for p in edl.passages[:6]])
    final, bilan = e05_critique.corriger(m, edl, {}, demande)
    assert final == edl and bilan.startswith("correction refusée")
