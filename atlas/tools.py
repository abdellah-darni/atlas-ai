from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel, Field, ValidationError

from atlas import config, rag, security

# The LLM reads the docstrings and the field descriptions below, so they are in French.


class SearchDocs(BaseModel):
    """Cherche dans les documents de la banque : produits, tarifs, services et procédures."""

    query: str = Field(description="La question du client, en français")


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
        args = tool.args.model_validate_json(raw_args)
    except ValidationError as error:
        # The location is empty when the text is not JSON at all.
        problems = [f"{e['loc'][0]} : {e['msg']}" for e in error.errors() if e["loc"]]
        return "invalid", f"Arguments invalides. {' ; '.join(problems) or 'JSON illisible'}."

    if tool.irreversible and not confirmed:
        return "to_confirm", "Cette action est irréversible. Le client doit d'abord la confirmer."

    return "ok", tool.function(user, args)
