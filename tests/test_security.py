import pytest

from atlas import db, security
from atlas.security import User

SALMA = User("salma", "client", 1)


def test_login_gives_the_role_and_client_of_the_database():
    assert security.login("salma", "atlas2026") == SALMA
    assert security.login("nadia", "atlas2026") == User("nadia", "conseiller", None)
    assert security.login("youssef", "atlas2026") == User("youssef", "conformite", None)


def test_login_refuses_a_wrong_password_or_an_unknown_user():
    assert security.login("salma", "atlas2025") is None
    assert security.login("inconnu", "atlas2026") is None


@pytest.mark.parametrize(
    ("number", "masked"),
    [
        ("4000123412344412", "**** 4412"),
        ("4000 1234 1234 4412", "**** 4412"),
        ("4000-1234-1234-4412", "**** 4412"),
        ("230780000123456789012345", "**** 2345"),
        ("230 780 0001234567890123 45", "**** 2345"),
        ("MA64 2307 8000 0123 4567 8901 2345", "MA**** 2345"),
    ],
)
def test_mask_hides_cards_and_ribs(number, masked):
    assert security.mask(f"Bloque {number}, merci.") == f"Bloque {masked}, merci."


def test_mask_hides_two_cards_in_a_row():
    assert security.mask("4000 1234 1234 4412 4000 5678 5678 1187") == "**** 1187"


@pytest.mark.parametrize(
    "text",
    ["06 12 34 56 78", "+212 6 12 34 56 78", "21/12/2026", "2026-12-21", "200 000 DH", "1265.30"],
)
def test_mask_keeps_phone_numbers_dates_and_amounts(text):
    assert security.mask(text) == text


def test_audit_log_never_contains_a_full_number():
    security.audit(SALMA, "open_complaint", '{"description": "Carte 4000 1234 1234 4412"}', "ok")

    [row] = db.execute("SELECT username, role, client_id, tool, args, status FROM audit_log")
    assert row == {
        "username": "salma",
        "role": "client",
        "client_id": 1,
        "tool": "open_complaint",
        "args": '{"description": "Carte **** 4412"}',
        "status": "ok",
    }
