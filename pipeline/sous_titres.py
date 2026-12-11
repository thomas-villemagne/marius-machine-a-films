"""Fichiers ASS : sous-titres calés au mot et textes des cartons."""
from pathlib import Path

from . import config

MOTS_MIN, MOTS_MAX = 3, 7
CARACTERES_MAX = 74
LIGNE_MAX = 40
PAUSE_COUPURE_S = 0.6


def unites(mots: list[dict]) -> list[dict]:
    """Recolle les fragments (« -vous », « ? ») au mot qui précède."""
    resultat: list[dict] = []
    for m in mots:
        texte = m["mot"]
        colle = not texte.startswith(" ") or not any(c.isalnum() for c in texte)
        if resultat and colle:
            resultat[-1] = {**resultat[-1], "mot": resultat[-1]["mot"] + texte, "fin": m["fin"]}
        else:
            resultat.append(dict(m))
    return resultat


def grouper(mots: list[dict]) -> list[list[dict]]:
    """Groupes de 3 à 7 mots (une phrase plus courte reste seule), pour une phrase."""
    groupes, courant = [], []
    liste = unites(mots)
    for n, mot in enumerate(liste):
        courant.append(mot)
        suivant = liste[n + 1] if n + 1 < len(liste) else None
        if suivant is None:
            break
        long = len(_texte(courant + [suivant])) > CARACTERES_MAX
        respiration = (mot["mot"].rstrip().endswith((",", ";", ":"))
                       or suivant["debut"] - mot["fin"] > PAUSE_COUPURE_S)
        if len(courant) >= MOTS_MAX or long or (len(courant) >= MOTS_MIN and respiration):
            groupes.append(courant)
            courant = []
    if courant:
        groupes.append(courant)
    # Un dernier groupe trop court emprunte des mots au précédent.
    if len(groupes) > 1 and len(groupes[-1]) < MOTS_MIN:
        ensemble = groupes[-2] + groupes[-1]
        if len(ensemble) <= MOTS_MAX and len(_texte(ensemble)) <= CARACTERES_MAX:
            groupes[-2:] = [ensemble]
        elif len(ensemble) >= 2 * MOTS_MIN:
            milieu = len(ensemble) // 2
            groupes[-2:] = [ensemble[:milieu], ensemble[milieu:]]
    return groupes


def _texte(mots: list[dict]) -> str:
    return "".join(m["mot"] for m in mots).strip()


def deux_lignes(texte: str) -> str:
    """Au plus 2 lignes, équilibrées."""
    if len(texte) <= LIGNE_MAX or " " not in texte:
        return texte
    espaces = [i for i, c in enumerate(texte) if c == " "]
    coupe = min(espaces, key=lambda i: abs(i - len(texte) / 2))
    return texte[:coupe] + "\n" + texte[coupe + 1:]


def evenements(phrases: list[dict], debut: float, fin: float) -> list[tuple[float, float, str]]:
    """Sous-titres d'un passage, en temps relatif au début du passage."""
    sortie = []
    for phrase in phrases:
        mots = [m for m in phrase["mots"] if m["fin"] > debut and m["debut"] < fin]
        for groupe in grouper(mots) if mots else []:
            sortie.append((max(groupe[0]["debut"] - debut, 0.0),
                           min(groupe[-1]["fin"] - debut + 0.25, fin - debut),
                           deux_lignes(_texte(groupe))))
    for n in range(len(sortie) - 1):  # jamais deux sous-titres à l'écran
        d, f, t = sortie[n]
        sortie[n] = (d, min(f, sortie[n + 1][0]), t)
    return sortie


def horodatage(secondes: float) -> str:
    centiemes = max(int(round(secondes * 100)), 0)
    h, reste = divmod(centiemes, 360000)
    m, reste = divmod(reste, 6000)
    s, c = divmod(reste, 100)
    return f"{h}:{m:02d}:{s:02d}.{c:02d}"


def echapper(texte: str) -> str:
    """Neutralise les caractères de commande ASS."""
    return texte.replace("\\", "/").replace("{", "(").replace("}", ")").replace("\n", "\\N")


def _entete() -> str:
    style = ("Style: {nom},{police},{taille},&H00FFFFFF,&H00FFFFFF,&H00101010,&H80000000,"
             "0,0,0,0,100,100,0,0,1,{contour},{ombre},{alignement},80,80,{marge},1")
    styles = "\n".join(style.format(police=config.POLICE, **s) for s in (
        dict(nom="SousTitre", taille=46, contour=2.5, ombre=1, alignement=2, marge=40),
        dict(nom="Titre", taille=68, contour=0, ombre=0, alignement=5, marge=0),
    ))
    return ("[Script Info]\nScriptType: v4.00+\n"
            f"PlayResX: {config.LARGEUR}\nPlayResY: {config.HAUTEUR}\nWrapStyle: 0\n\n"
            "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
            "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, "
            "Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, "
            f"MarginV, Encoding\n{styles}\n\n[Events]\n"
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")


def ecrire_sous_titres(chemin: Path, liste: list[tuple[float, float, str]]) -> None:
    lignes = [f"Dialogue: 0,{horodatage(d)},{horodatage(f)},SousTitre,,0,0,0,,{echapper(t)}"
              for d, f, t in liste]
    chemin.write_text(_entete() + "\n".join(lignes) + "\n", encoding="utf-8")


def ecrire_carton(chemin: Path, titre: str, sous_titre: str, duree: float) -> None:
    """Texte centré : une ligne principale, une ligne plus petite."""
    texte = echapper(titre)
    if sous_titre:
        texte += "\\N\\N{\\fs38\\c&HC8C8C8&}" + echapper(sous_titre)
    ligne = (f"Dialogue: 0,{horodatage(0)},{horodatage(duree)},Titre,,0,0,0,,"
             f"{{\\fad(500,400)}}{texte}")
    chemin.write_text(_entete() + ligne + "\n", encoding="utf-8")
