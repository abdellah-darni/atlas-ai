import hashlib
import hmac
import re
import secrets
from dataclasses import dataclass

from atlas import db

# 16 digits or more, each one possibly preceded by a space or a dash: a card, a RIB or an IBAN.
# There is no upper limit, so that two numbers in a row are hidden together.
LONG_NUMBER = re.compile(r"(?<!\d)\d(?:[ -]?\d){15,}")


@dataclass(frozen=True)
class User:
    username: str
    role: str
    client_id: int | None


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=salt.encode(), n=2**14, r=8, p=1)
    return f"{salt}${digest.hex()}"


def login(username, password):
    rows = db.execute("SELECT * FROM users WHERE username = ?", username)
    if not rows:
        return None
    row = rows[0]
    salt = row["password_hash"].split("$")[0]
    # compare_digest takes the same time wherever the first difference is.
    if not hmac.compare_digest(hash_password(password, salt), row["password_hash"]):
        return None
    return User(row["username"], row["role"], row["client_id"])


def mask(text):
    return LONG_NUMBER.sub(lambda match: "**** " + re.sub(r"\D", "", match.group())[-4:], text)


def audit(user, tool, args, status):
    db.execute(
        "INSERT INTO audit_log (username, role, client_id, tool, args, status) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        user.username,
        user.role,
        user.client_id,
        tool,
        mask(args),
        status,
    )
