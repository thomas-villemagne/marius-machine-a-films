from conftest import fabriquer_mots

from pipeline import sous_titres


def test_groupes_de_3_a_7_mots():
    for nombre in range(3, 40):
        mots = fabriquer_mots(" ".join(["mot"] * nombre), 0, nombre * 0.4)
        groupes = sous_titres.grouper(mots)
        assert sum(map(len, groupes)) == nombre
        assert all(3 <= len(g) <= 7 for g in groupes), (nombre, list(map(len, groupes)))


def test_fragments_recolles():
    mots = [{"mot": " Voulez", "debut": 0, "fin": 1}, {"mot": "-vous", "debut": 1, "fin": 2},
            {"mot": " ?", "debut": 2, "fin": 2.1}]
    assert [u["mot"] for u in sous_titres.unites(mots)] == [" Voulez-vous ?"]


def test_deux_lignes_au_plus():
    texte = "une phrase suffisamment longue pour devoir passer sur deux lignes"
    assert sous_titres.deux_lignes(texte).count("\n") == 1


def test_horodatage():
    assert sous_titres.horodatage(3661.239) == "1:01:01.24"
