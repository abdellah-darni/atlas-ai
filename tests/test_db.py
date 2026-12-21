from atlas import db


def test_execute_returns_rows_or_the_number_changed():
    rows = db.execute("SELECT name FROM clients WHERE adviser = ? ORDER BY id", "nadia")
    assert rows == [{"name": "Salma Idrissi"}, {"name": "Karim Bennani"}]

    assert db.execute("UPDATE cards SET status = ? WHERE client_id = ?", "blocked", 1) == 1
    assert db.execute("SELECT status FROM cards WHERE client_id = ?", 1) == [{"status": "blocked"}]
