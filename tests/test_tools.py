import pytest

from atlas import config, db, rag, tools
from atlas.security import User

SALMA = User("salma", "client", 1)
YOUSSEF = User("youssef", "conformite", None)

LOAN = '{"amount": 200000, "annual_rate": 4.5, "months": 240}'


def test_a_forbidden_call_is_refused_and_logged():
    status, content = tools.run(YOUSSEF, "simulate_credit", LOAN)
    assert status == "refused"
    assert "1265.30" not in content

    [row] = db.execute("SELECT username, role, tool, args, status FROM audit_log")
    assert row == {
        "username": "youssef",
        "role": "conformite",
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
