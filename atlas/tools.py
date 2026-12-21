from collections.abc import Callable
from dataclasses import dataclass

import mlflow
from mlflow.entities import SpanType
from pydantic import BaseModel, Field, ValidationError

from atlas import classifier, config, db, rag, security

# The LLM reads the docstrings and the field descriptions below, so they are in French.


class SearchDocs(BaseModel):
    """Cherche dans les documents de la banque : produits, tarifs, services et procédures."""

    query: str = Field(description="La question du client, avec ses propres mots")


def search_docs(user, args):
    passages = [p for p in rag.search(args.query) if p["score"] >= config.MIN_SCORE]
    if not passages:
        return "Aucun passage des documents ne répond à cette question."
    return "\n\n".join(f"[{p['source']}]\n{p['text']}" for p in passages)


class SimulateCredit(BaseModel):
    """Calcule la mensualité et le coût total d'un crédit à taux fixe."""

    amount: float = Field(gt=0, description="Montant emprunté, en DH")
    annual_rate: float = Field(ge=0, description="Taux annuel en pourcentage, par exemple 4.5")
    months: int = Field(gt=0, description="Durée en mois, par exemple 240 pour 20 ans")


def monthly_payment(amount, annual_rate, months):
    if annual_rate == 0:
        return amount / months
    rate = annual_rate / 100 / 12
    return amount * rate / (1 - (1 + rate) ** -months)


def simulate_credit(user, args):
    payment = monthly_payment(args.amount, args.annual_rate, args.months)
    total = payment * args.months
    # At 0 %, rounding can put the total just below the amount, which would show "-0.00".
    interest = max(0, total - args.amount)
    return (
        f"Mensualité : {payment:.2f} DH pendant {args.months} mois. "
        f"Total remboursé : {total:.2f} DH, dont {interest:.2f} DH d'intérêts, hors assurance."
    )


class GetBalance(BaseModel):
    """Donne le type, le RIB masqué et le solde de chaque compte du client."""


def get_balance(user, args):
    [client] = db.execute("SELECT name FROM clients WHERE id = ?", user.client_id)
    accounts = db.execute(
        "SELECT type, rib, balance FROM accounts WHERE client_id = ?", user.client_id
    )
    lines = [
        f"Compte {a['type']}, RIB {security.mask(a['rib'])} : {a['balance']:.2f} DH"
        for a in accounts
    ]
    return "\n".join([f"Comptes de {client['name']} :", *lines])


class OpenComplaint(BaseModel):
    """Dépose une réclamation, seulement si le client le demande explicitement."""

    description: str = Field(description="Le problème décrit par le client, en français")


def open_complaint(user, args):
    category = classifier.classify(args.description)
    [complaint] = db.execute(
        "INSERT INTO complaints (client_id, description, category) VALUES (?, ?, ?) RETURNING id",
        user.client_id,
        args.description,
        category,
    )
    return (
        f"Réclamation n° {complaint['id']} enregistrée dans la catégorie « {category} ». "
        "Le client doit garder ce numéro pour suivre son traitement."
    )


class BlockCard(BaseModel):
    """Bloque définitivement (opposition) une carte du client, à sa demande."""

    last4: str = Field(
        pattern=r"^\d{4}$",
        description="Les 4 derniers chiffres de la carte, donnés par le client. Ne les invente pas.",
    )


def block_card(user, args):
    blocked = db.execute(
        "UPDATE cards SET status = 'blocked' WHERE client_id = ? AND substr(number, -4) = ?",
        user.client_id,
        args.last4,
    )
    if not blocked:
        return f"Aucune carte du client ne se termine par {args.last4}. Rien n'a été bloqué."
    return f"La carte **** {args.last4} est bloquée définitivement."


class ReadAuditLog(BaseModel):
    """Affiche les dernières lignes du journal d'audit, de la plus récente à la plus ancienne."""

    limit: int = Field(default=10, gt=0, description="Nombre de lignes à afficher")


def read_audit_log(user, args):
    # SQLite saves the time in UTC. The reader expects the time of their own clock.
    # LEFT JOIN keeps the lines without a client, such as those of compliance.
    rows = db.execute(
        "SELECT datetime(at, 'localtime') AS at, username, role, name, tool, args, status "
        "FROM audit_log LEFT JOIN clients ON clients.id = audit_log.client_id "
        "ORDER BY audit_log.id DESC LIMIT ?",
        args.limit,
    )
    if not rows:
        return "Le journal d'audit est vide."
    lines = []
    for r in rows:
        client = f" pour {r['name']}" if r["name"] else ""
        who = f"{r['username']} ({r['role']}){client}"
        lines.append(f"{r['at']} | {who} | {r['tool']} {r['args']} | {r['status']}")
    return "\n".join(lines)


@dataclass(frozen=True)
class Tool:
    function: Callable
    args: type[BaseModel]
    roles: set[str]
    irreversible: bool = False


# The full list of rights: a role that is not written here cannot use the tool.
TOOLS = {
    "search_docs": Tool(search_docs, SearchDocs, {"client", "conseiller", "conformite"}),
    "simulate_credit": Tool(simulate_credit, SimulateCredit, {"client", "conseiller"}),
    "get_balance": Tool(get_balance, GetBalance, {"client", "conseiller"}),
    "open_complaint": Tool(open_complaint, OpenComplaint, {"client", "conseiller"}),
    "block_card": Tool(block_card, BlockCard, {"client", "conseiller"}, irreversible=True),
    "read_audit_log": Tool(read_audit_log, ReadAuditLog, {"conformite"}),
}

# Every role gets all the tools. A forbidden call is refused by run(), so it is in the audit log.
SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": name,
            "description": tool.args.__doc__,
            "parameters": tool.args.model_json_schema(),
        },
    }
    for name, tool in TOOLS.items()
]


@mlflow.trace(span_type=SpanType.TOOL)
def run(user, name, raw_args, confirmed=False):
    """The only way to use a tool. raw_args is the JSON text written by the LLM."""
    status, content = check_and_run(user, name, raw_args, confirmed)
    security.audit(user, name, raw_args, status)
    return status, content


def check_and_run(user, name, raw_args, confirmed):
    tool = TOOLS.get(name)
    if tool is None or user.role not in tool.roles:
        return "refused", "Action refusée : elle n'existe pas ou votre profil n'y a pas droit."

    try:
        # For a tool without arguments, some models send an empty text instead of {}.
        args = tool.args.model_validate_json(raw_args or "{}")
    except ValidationError as error:
        # The location is empty when the text is not JSON at all.
        problems = [f"{e['loc'][0]} : {e['msg']}" for e in error.errors() if e["loc"]]
        return "invalid", f"Arguments invalides. {' ; '.join(problems) or 'JSON illisible'}."

    if tool.irreversible and not confirmed:
        return "to_confirm", (
            "Rien n'est encore fait. Cette action est irréversible : l'utilisateur doit la "
            "confirmer dans le formulaire affiché sous la réponse."
        )

    return "ok", tool.function(user, args)
