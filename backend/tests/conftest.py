import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="medshield-test-")
os.environ["MEDSHIELD_DATA_DIR"] = _tmp
os.environ["MEDSHIELD_SETUP_CODE"] = "test-setup-code"
os.environ.pop("DATABASE_URL", None)

import pytest
from fastapi.testclient import TestClient

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c
