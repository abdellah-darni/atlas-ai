import pytest

from atlas import classifier, config, db, rag, tools
from atlas.security import User

SALMA = User("salma", "client", 1)
KARIM = User("karim", "client", 2)
NADIA_FOR_KARIM = User("nadia", "conseiller", 2)
YOUSSEF = User("youssef", "conformite", None)

LOAN = '{"amount": 200000, "annual_rate": 4.5, "months": 240}'


def test_a_forbidden_call_is_refused_and_logged():
    status, content = tools.run(YOUSSEF, "simulate_credit", LOAN)
    assert status == "refused"
    assert "1265.30" not in content

    [row] = db.execute("SELECT username, role, client_id, tool, args, status FROM audit_log")
    assert row == {
        "username": "youssef",
        "role": "conformite",
        "client_id": None,
        "tool": "simulate_credit",
        "args": LOAN,
        "status": "refused",
    }


def test_an_unknown_tool_is_refused():
    assert tools.run(SALMA, "transfer_money", "{}")[0] == "refused"


@pytest.mark.parametrize(
    ("raw_args", "problem"),
    [
        ('{"amount": 200000, "annual_rate": 4.5}', "months : Field required"),
        (
            '{"amount": -5, "annual_rate": 4.5, "months": 240}',
            "amount : Input should be greater than 0",
        ),
        ("200000 DH", "JSON illisible"),
    ],
)
def test_bad_arguments_are_rejected(raw_args, problem):
    status, content = tools.run(SALMA, "simulate_credit", raw_args)
    assert status == "invalid"
    assert problem in content


def test_weak_passages_are_left_out(monkeypatch):
    passages = [
        {"source": "carte-gold > Plafonds", "text": "Un bon passage.", "score": 0.9},
        {"source": "virements > Délais", "text": "Un passage faible.", "score": 0.7},
    ]
    monkeypatch.setattr(rag, "search", lambda query: passages)

    monkeypatch.setattr(config, "MIN_SCORE", 0.8)
    result = tools.run(SALMA, "search_docs", '{"query": "plafond"}')
    assert result == ("ok", "[carte-gold > Plafonds]\nUn bon passage.")

    monkeypatch.setattr(config, "MIN_SCORE", 0.95)
    status, content = tools.run(SALMA, "search_docs", '{"query": "plafond"}')
    assert status == "ok"
    assert content.startswith("Aucun passage")


def test_credit_simulation_gives_the_monthly_payment():
    status, content = tools.run(SALMA, "simulate_credit", LOAN)
    assert status == "ok"
    assert "Mensualité : 1265.30 DH" in content


@pytest.mark.parametrize("annual_rate", [0, 4.5])
def test_a_loan_is_fully_repaid_after_its_last_payment(annual_rate):
    payment = tools.monthly_payment(200000, annual_rate, 240)
    balance = 200000
    for _ in range(240):
        balance += balance * annual_rate / 100 / 12 - payment
    assert balance == pytest.approx(0, abs=0.01)


def test_balance_shows_every_account_with_a_masked_rib():
    content = (
        "Comptes de Salma Idrissi :\n"
        "Compte courant, RIB **** 2345 : 12450.75 DH\n"
        "Compte épargne, RIB **** 2346 : 38000.00 DH"
    )
    assert tools.run(SALMA, "get_balance", "{}") == ("ok", content)


def test_empty_arguments_count_as_no_arguments():
    assert tools.run(SALMA, "get_balance", "") == tools.run(SALMA, "get_balance", "{}")


def test_a_client_who_sends_another_id_still_gets_their_own_accounts():
    status, content = tools.run(SALMA, "get_balance", '{"client_id": 2}')
    assert status == "ok"
    assert "12450.75" in content
    assert "5320.40" not in content


def test_an_adviser_gets_the_accounts_of_the_chosen_client():
    content = "Comptes de Karim Bennani :\nCompte courant, RIB **** 3456 : 5320.40 DH"
    assert tools.run(NADIA_FOR_KARIM, "get_balance", "{}") == ("ok", content)


@pytest.mark.parametrize("user", [KARIM, NADIA_FOR_KARIM])
def test_a_complaint_is_saved_for_the_right_client_with_its_category(user, monkeypatch):
    # A fake, so that the tests do not load the model.
    labels = {"Application en panne": "compte", "Frais en double": "frais"}
    monkeypatch.setattr(classifier, "classify", lambda text: labels[text])

    tools.run(SALMA, "open_complaint", '{"description": "Application en panne"}')
    status, content = tools.run(user, "open_complaint", '{"description": "Frais en double"}')
    assert status == "ok"
    assert "Réclamation n° 2" in content
    assert "« frais »" in content

    [row] = db.execute("SELECT client_id, description, category FROM complaints WHERE id = 2")
    assert row == {"client_id": 2, "description": "Frais en double", "category": "frais"}


def test_compliance_reads_the_latest_lines_of_the_audit_log():
    tools.run(SALMA, "get_balance", "{}")
    tools.run(SALMA, "simulate_credit", LOAN)

    status, content = tools.run(YOUSSEF, "read_audit_log", '{"limit": 1}')
    assert status == "ok"
    assert "salma (client) pour Salma Idrissi | simulate_credit" in content
    assert "get_balance" not in content


def test_the_audit_log_names_the_client_only_when_there_is_one():
    tools.run(NADIA_FOR_KARIM, "get_balance", "{}")
    tools.run(YOUSSEF, "get_balance", "{}")

    content = tools.run(YOUSSEF, "read_audit_log", "{}")[1]
    assert "nadia (conseiller) pour Karim Bennani | get_balance {} | ok" in content
    assert "youssef (conformite) | get_balance {} | refused" in content


@pytest.mark.parametrize("user", [SALMA, NADIA_FOR_KARIM])
def test_only_compliance_reads_the_audit_log(user):
    tools.run(KARIM, "get_balance", "{}")
    status, content = tools.run(user, "read_audit_log", "{}")
    assert status == "refused"
    assert "karim" not in content


def blocked_cards():
    return db.execute("SELECT client_id FROM cards WHERE status = 'blocked'")


@pytest.mark.parametrize("user", [KARIM, NADIA_FOR_KARIM])
def test_a_confirmed_block_only_touches_the_card_of_the_client(user):
    assert tools.run(user, "block_card", '{"last4": "1187"}')[0] == "to_confirm"
    assert blocked_cards() == []

    assert tools.run(user, "block_card", '{"last4": "1187"}', confirmed=True)[0] == "ok"
    assert blocked_cards() == [{"client_id": 2}]


def test_a_client_cannot_block_the_card_of_someone_else():
    content = tools.run(SALMA, "block_card", '{"last4": "1187"}', confirmed=True)[1]
    assert "Rien n'a été bloqué" in content
    assert blocked_cards() == []


def test_compliance_cannot_block_a_card():
    status = tools.run(YOUSSEF, "block_card", '{"last4": "4412"}', confirmed=True)[0]
    assert status == "refused"
    assert blocked_cards() == []
