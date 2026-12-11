"""Seul module qui parle à une IA. Même consigne, même sortie JSON, deux moteurs."""
import json
import os
import shutil
import subprocess
import tempfile

from pydantic import BaseModel, ConfigDict, ValidationError

from . import config
from .commun import ErreurPipeline


class Strict(BaseModel):
    """Base des réponses attendues : aucun champ en plus."""
    model_config = ConfigDict(extra="forbid")


def consigne(nom: str) -> str:
    """Lit une consigne du dossier consignes/."""
    return (config.RACINE / "consignes" / f"{nom}.md").read_text(encoding="utf-8")


def demander(texte_consigne: str, contenu: str, modele: type[BaseModel]) -> BaseModel:
    """Interroge le moteur choisi ; un seul nouvel essai si la réponse est invalide."""
    moteur = config.reglage("MOTEUR_IA", "claude-code")
    if moteur == "api":
        raise ErreurPipeline("MOTEUR_IA=api n'est pas branché à l'étape 1. "
                             "Utiliser MOTEUR_IA=claude-code.")
    if moteur != "claude-code":
        raise ErreurPipeline(f"MOTEUR_IA inconnu : {moteur}")
    schema = modele.model_json_schema()
    derniere = None
    for _ in range(2):
        try:
            return modele.model_validate(_claude_code(texte_consigne, contenu, schema))
        except (ValidationError, json.JSONDecodeError) as erreur:
            derniere = erreur
    raise ErreurPipeline(f"Réponse de l'IA invalide après deux essais :\n{derniere}")


def _claude_code(texte_consigne: str, contenu: str, schema: dict):
    """Appelle `claude -p` sur l'abonnement, sans outil ni réglage du poste."""
    executable = shutil.which("claude")
    if not executable:
        raise ErreurPipeline("La commande `claude` est introuvable.")
    commande = [
        executable, "-p",
        "--output-format", "json",
        "--json-schema", json.dumps(schema),
        "--system-prompt", texte_consigne,
        "--model", config.reglage("MODELE_IA", "sonnet"),
        "--tools", "",
        "--setting-sources", "",
        "--strict-mcp-config",
        "--disable-slash-commands",
        "--no-session-persistence",
    ]
    # Sans clé dans l'environnement, claude utilise forcément l'abonnement.
    env = {k: v for k, v in os.environ.items()
           if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
    with tempfile.TemporaryDirectory() as vide:  # aucun CLAUDE.md chargé
        resultat = subprocess.run(commande, input=contenu, cwd=vide, env=env,
                                  capture_output=True, encoding="utf-8",
                                  errors="replace", timeout=900)
    if resultat.returncode != 0:
        detail = (resultat.stderr or resultat.stdout)[-1500:]
        raise ErreurPipeline(f"`claude -p` a échoué :\n{detail}")
    reponse = json.loads(resultat.stdout)
    if reponse.get("is_error"):
        raise ErreurPipeline(f"`claude -p` : {reponse.get('result')}")
    if reponse.get("structured_output") is not None:
        return reponse["structured_output"]
    brut = reponse.get("result", "")
    return json.loads(brut[brut.find("{"):brut.rfind("}") + 1])
