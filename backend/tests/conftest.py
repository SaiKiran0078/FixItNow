import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import Settings  # noqa: E402
from app.db import Database  # noqa: E402
from app.domain.clock import Now  # noqa: E402
from app.services.catalog import ensure_categories  # noqa: E402

TODAY = date(2026, 10, 14)  # a Wednesday
NOW = Now(TODAY, 10)  # 10:00 business time
SETTINGS = Settings(jwt_secret="test-secret-0123456789-abcdefghijklmnopqrstuvwxyz", token_ttl_hours=1)


@pytest.fixture()
def db():
    database = Database("sqlite:///:memory:")
    database.create_schema()
    with database.session() as conn:
        ensure_categories(conn)
    return database


@pytest.fixture()
def conn(db):
    with db.session() as c:
        yield c
