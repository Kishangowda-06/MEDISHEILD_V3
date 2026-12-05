import hashlib
import hmac
import os
import re
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from cryptography.fernet import Fernet, InvalidToken

from .config import ACCESS_TOKEN_MINUTES, FILE_KEY, JWT_SECRET, VAULT_DIR

_fernet = Fernet(FILE_KEY.encode() if isinstance(FILE_KEY, str) else FILE_KEY)
_ID_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def new_public_id(role: str) -> str:
    prefix = {"patient": "MS-P", "doctor": "MS-D", "staff": "MS-S", "admin": "MS-A"}[role]
    return f"{prefix}-" + "".join(secrets.choice(_ID_ALPHABET) for _ in range(8))


# ---------- passwords (scrypt, per-user salt) ----------
def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt_hex, digest_hex = stored.split("$")
        digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex), n=2**14, r=8, p=1, dklen=32)
        return hmac.compare_digest(digest.hex(), digest_hex)
    except Exception:
        return False


def password_problem(password: str) -> str | None:
    if len(password) < 10:
        return "Password must be at least 10 characters."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "Password must contain both letters and digits."
    return None


# ---------- tokens ----------
def create_token(user) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "role": user.role,
        "tv": user.token_version,
        "iat": now,
        "exp": now + timedelta(minutes=ACCESS_TOKEN_MINUTES),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


# ---------- document protection ----------
def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def store_encrypted(plaintext: bytes) -> str:
    name = secrets.token_hex(24) + ".bin"
    (VAULT_DIR / name).write_bytes(_fernet.encrypt(plaintext))
    return name


class VaultError(Exception):
    pass


def load_decrypted(stored_name: str) -> bytes:
    path = VAULT_DIR / stored_name
    if not path.exists():
        raise VaultError("Encrypted file is missing from storage.")
    try:
        return _fernet.decrypt(path.read_bytes())
    except InvalidToken:
        # Fernet authenticates the ciphertext, so tampering with the stored blob is detected here too
        raise VaultError("Stored file failed authentication (it was modified).")


def delete_blob(stored_name: str):
    try:
        (VAULT_DIR / stored_name).unlink()
    except FileNotFoundError:
        pass
