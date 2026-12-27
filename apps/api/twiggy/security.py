import hashlib
import hmac
import secrets
import time

from . import config
from .db import AuthToken, User, session_scope


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$")
    actual = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
    return hmac.compare_digest(actual.hex(), digest)


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_token(user_id: str) -> str:
    """Opaque bearer token. Only its hash is stored."""
    token = "tg_" + secrets.token_urlsafe(32)
    with session_scope() as s:
        s.add(AuthToken(token_hash=_digest(token), user_id=user_id, expires_at=time.time() + config.TOKEN_TTL))
    return token


def user_id_for_token(token: str) -> str | None:
    with session_scope() as s:
        row = s.get(AuthToken, _digest(token))
        if not row or row.expires_at < time.time() or not s.get(User, row.user_id):
            return None
        return row.user_id


def revoke_token(token: str) -> None:
    with session_scope() as s:
        row = s.get(AuthToken, _digest(token))
        if row:
            s.delete(row)
