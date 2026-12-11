"""Teacher credential and signed-session helpers."""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import os
import secrets
import time
from pathlib import Path

TEACHERS_FILE = Path(__file__).with_name("teachers.json")
SESSION_COOKIE_NAME = "teacher_session"
SESSION_MAX_AGE = 8 * 60 * 60
PASSWORD_HASH_ITERATIONS = 310_000

_configured_secret = os.environ.get("SESSION_SECRET")
if _configured_secret and len(_configured_secret.encode("utf-8")) < 32:
    raise RuntimeError("SESSION_SECRET must contain at least 32 bytes")
SESSION_SECRET = (
    _configured_secret.encode("utf-8")
    if _configured_secret
    else secrets.token_bytes(32)
)
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "").lower() in {"1", "true", "yes"}


def _encode_bytes(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _decode_bytes(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def make_password_record(password: str) -> dict[str, str]:
    salt = secrets.token_bytes(16)
    password_hash = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_HASH_ITERATIONS
    )
    return {
        "salt": _encode_bytes(salt),
        "password_hash": _encode_bytes(password_hash),
    }


def load_teacher_accounts() -> dict[str, dict[str, str]]:
    data = json.loads(TEACHERS_FILE.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("teachers"), list):
        raise ValueError("Teacher file must contain a teachers list")

    accounts: dict[str, dict[str, str]] = {}
    for account in data["teachers"]:
        if not isinstance(account, dict):
            raise ValueError("Each teacher entry must be an object")
        username = account.get("username")
        salt = account.get("salt")
        password_hash = account.get("password_hash")
        if not all(
            isinstance(value, str) and value
            for value in (username, salt, password_hash)
        ):
            raise ValueError("Teacher entries require username, salt, and password_hash")
        if username in accounts:
            raise ValueError("Teacher usernames must be unique")
        try:
            decoded_salt = _decode_bytes(salt)
            decoded_hash = _decode_bytes(password_hash)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("Teacher credentials contain invalid base64 data") from exc
        if len(decoded_salt) != 16 or len(decoded_hash) != 32:
            raise ValueError("Teacher credentials have invalid lengths")
        accounts[username] = {"salt": salt, "password_hash": password_hash}
    return accounts


def verify_teacher_password(username: str, password: str) -> bool:
    account = load_teacher_accounts().get(username)
    salt = _decode_bytes(account["salt"]) if account else b"teacher-auth-dummy"
    expected_hash = _decode_bytes(account["password_hash"]) if account else bytes(32)
    provided_hash = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_HASH_ITERATIONS
    )
    return account is not None and hmac.compare_digest(provided_hash, expected_hash)


def create_session_token(username: str) -> str:
    payload = json.dumps(
        {"username": username, "expires": int(time.time()) + SESSION_MAX_AGE},
        separators=(",", ":"),
    ).encode("utf-8")
    signature = hmac.new(SESSION_SECRET, payload, hashlib.sha256).digest()
    return f"{_encode_bytes(payload)}.{_encode_bytes(signature)}"


def read_session_username(token: str | None) -> str | None:
    if not token:
        return None
    try:
        encoded_payload, encoded_signature = token.split(".", 1)
        payload = _decode_bytes(encoded_payload)
        signature = _decode_bytes(encoded_signature)
        expected_signature = hmac.new(
            SESSION_SECRET, payload, hashlib.sha256
        ).digest()
        if not hmac.compare_digest(signature, expected_signature):
            return None
        session = json.loads(payload)
    except (binascii.Error, UnicodeDecodeError, ValueError, TypeError):
        return None

    if (
        not isinstance(session, dict)
        or not isinstance(session.get("username"), str)
        or not isinstance(session.get("expires"), int)
        or session["expires"] <= time.time()
    ):
        return None
    return session["username"]
