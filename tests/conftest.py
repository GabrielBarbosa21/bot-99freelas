"""Fixtures globais do pytest para isolar o banco de dados real durante os testes."""

import tempfile
from pathlib import Path
import pytest

from bot_99freelas.storage.db import db
from bot_99freelas.config import settings


@pytest.fixture(scope="session", autouse=True)
def isolate_test_database():
    """Redireciona db.file_path para um arquivo temporário para nunca sobrescrever bot_data.json real."""
    orig_path = db.file_path
    orig_data = dict(db._data)
    orig_dry_run = settings.PROPOSAL_DRY_RUN
    orig_live_check = settings.SESSION_LIVE_CHECK_ENABLED

    with tempfile.TemporaryDirectory(prefix="bot99_tests_") as tmpdir:
        db.file_path = Path(tmpdir) / "test_bot_data.json"
        settings.PROPOSAL_DRY_RUN = True
        settings.SESSION_LIVE_CHECK_ENABLED = False
        yield
        db.file_path = orig_path
        db._data = orig_data
        settings.PROPOSAL_DRY_RUN = orig_dry_run
        settings.SESSION_LIVE_CHECK_ENABLED = orig_live_check
