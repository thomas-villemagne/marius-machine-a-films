from conftest import fabriquer_mots, fabriquer_phrases

from pipeline import e01_transcription, e01b_alertes, e02_recits
from pipeline.commun import id_run
from pathlib import Path


def test_id_run_sans_espaces_ni_accents():
    assert id_run(Path("Interview - Mémé Zoé.mp4")) == "interview-meme-zoe"


def test_decoupage_sur_la_ponctuation():
    mots = fabriquer_mots("Je suis née ici. Et vous ? Bien", 0, 8)
    phrases = e01_transcription.decouper_phrases(mots)
    assert [p["texte"] for p in phrases] == ["Je suis née ici.", "Et vous ?", "Bien"]
    assert [p["id"] for p in phrases] == ["s0001", "s0002", "s0003"]


def test_phrase_trop_longue_coupee_a_la_pause():
    mots = fabriquer_mots("un deux trois", 0, 3) + fabriquer_mots("quatre cinq.", 40, 2)
    textes = [p["texte"] for p in e01_transcription.decouper_phrases(mots)]
    assert textes == ["un deux trois", "quatre cinq."]


def test_alertes_silence_et_liste_noire():
    phrases = fabriquer_phrases(["Bonjour à tous.", "Merci d'avoir regardé.", "Voilà."], 4)
    alertes = e01b_alertes.verifier(phrases, [(11.0, 16.0)])
    assert [(a["id"], a["type"]) for a in alertes] == [("s0002", "liste_noire"),
                                                       ("s0003", "silence")]


def reponse(blocs, questions=(), exclus=()):
    return e02_recits.ReponseIA(
        blocs=[e02_recits.BlocIA(type=t, debut_id=d, fin_id=f, titre_id=None) for t, d, f in blocs],
        ids_questions=list(questions), ids_exclus=list(exclus))


def test_blocs_identifiants_inventes_rejetes():
    phrases = fabriquer_phrases(["Votre nom ?", "Je suis Zoé.", "J'aimais la mer."], 3)
    resultat = e02_recits.construire(phrases, reponse(
        [("presentation", "s0001", "s0002"), ("recit_1", "s0009", "s0010")],
        questions=["s0001", "s0077"]))
    assert [b["type"] for b in resultat["blocs"]] == ["presentation"]
    assert resultat["blocs"][0]["ids"] == ["s0001", "s0002", "s0003"]
    assert resultat["ids_questions"] == ["s0001"]


def test_ne_gardez_pas_ca():
    phrases = fabriquer_phrases(["Et alors ?", "Il y a eu une dispute.", "Ne gardez pas ça.",
                                 "La mer était belle."], 3)
    resultat = e02_recits.construire(phrases, reponse(
        [("recit_1", "s0001", "s0003"), ("recit_2", "s0004", "s0004")], questions=["s0001"]))
    assert resultat["ids_exclus"] == ["s0002", "s0003"]
