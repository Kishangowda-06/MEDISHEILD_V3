"""MedShield configuration. Everything can be overridden with environment variables."""
import json
import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("MEDSHIELD_DATA_DIR", BASE_DIR / "data"))
VAULT_DIR = DATA_DIR / "vault"
DATA_DIR.mkdir(parents=True, exist_ok=True)
VAULT_DIR.mkdir(parents=True, exist_ok=True)

# PostgreSQL in production (see docker-compose.yml); SQLite file when nothing is configured
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(DATA_DIR / 'medshield.db').as_posix()}")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

ACCESS_TOKEN_MINUTES = int(os.getenv("MEDSHIELD_TOKEN_MINUTES", "60"))
MAX_UPLOAD_MB = int(os.getenv("MEDSHIELD_MAX_UPLOAD_MB", "10"))
MAX_FAILED_LOGINS = 5
LOCKOUT_MINUTES = 15
ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".txt"}
# Offset (minutes) from UTC used to decide what "off-hours" means for anomaly detection (default IST)
TZ_OFFSET_MIN = int(os.getenv("MEDSHIELD_TZ_OFFSET_MIN", "330"))
CORS_ORIGINS = [o for o in os.getenv("MEDSHIELD_CORS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o]

_KEYS_FILE = DATA_DIR / "keys.json"


def _load_keys() -> dict:
    keys = {}
    if _KEYS_FILE.exists():
        keys = json.loads(_KEYS_FILE.read_text())
    changed = False
    if "jwt_secret" not in keys:
        keys["jwt_secret"] = secrets.token_urlsafe(64)
        changed = True
    if "fernet_key" not in keys:
        from cryptography.fernet import Fernet
        keys["fernet_key"] = Fernet.generate_key().decode()
        changed = True
    if changed:
        _KEYS_FILE.write_text(json.dumps(keys))
        try:
            os.chmod(_KEYS_FILE, 0o600)
        except OSError:
            pass
    return keys


_keys = _load_keys()
JWT_SECRET = os.getenv("MEDSHIELD_JWT_SECRET", _keys["jwt_secret"])
FILE_KEY = os.getenv("MEDSHIELD_FILE_KEY", _keys["fernet_key"])
