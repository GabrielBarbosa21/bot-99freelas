"""Fixtures globais do pytest para isolar banco, credenciais .env, Telegram/Gemini e logs durante os testes."""

import os
import logging
import tempfile
from logging.handlers import RotatingFileHandler
from pathlib import Path
import pytest

from bot_99freelas.storage.db import db
from bot_99freelas.config import settings
from bot_99freelas.intelligence.gemini import gemini_service
from bot_99freelas.notifier.telegram import telegram_notifier
from bot_99freelas.notifier.whatsapp import whatsapp_service


@pytest.fixture(scope="session", autouse=True)
def isolate_test_environment():
    """Isola banco, serviços externos (Gemini/Telegram/WhatsApp/CloudSync) e arquivos de log durante pytest."""
    orig_path = db.file_path
    orig_data = dict(db._data)
    orig_cloud = db._enable_cloud_sync
    orig_dry_run = settings.PROPOSAL_DRY_RUN
    orig_live_check = settings.SESSION_LIVE_CHECK_ENABLED
    orig_gemini_key = gemini_service._api_key
    orig_gemini_model = gemini_service.model
    orig_tg_path = telegram_notifier._config_path

    env_keys = (
        "GEMINI_API_KEY",
        "TELEGRAM_ALERT_ENABLED",
        "TELEGRAM_BOT_TOKEN",
        "TELEGRAM_CHAT_ID",
        "TELEGRAM_WEBHOOK_SECRET",
        "WHATSAPP_ENABLED",
        "WHATSAPP_WEBHOOK_SECRET",
        "WHATSAPP_PHONE",
        "CLOUD_SYNC_ENABLED",
    )
    orig_env = {k: os.environ.get(k) for k in env_keys}
    orig_settings = {
        "GEMINI_API_KEY": settings.GEMINI_API_KEY,
        "TELEGRAM_ALERT_ENABLED": settings.TELEGRAM_ALERT_ENABLED,
        "TELEGRAM_BOT_TOKEN": settings.TELEGRAM_BOT_TOKEN,
        "TELEGRAM_CHAT_ID": settings.TELEGRAM_CHAT_ID,
        "TELEGRAM_WEBHOOK_SECRET": settings.TELEGRAM_WEBHOOK_SECRET,
        "WHATSAPP_ENABLED": settings.WHATSAPP_ENABLED,
        "WHATSAPP_WEBHOOK_SECRET": settings.WHATSAPP_WEBHOOK_SECRET,
        "WHATSAPP_PHONE": settings.WHATSAPP_PHONE,
        "CLOUD_SYNC_ENABLED": settings.CLOUD_SYNC_ENABLED,
    }

    # Evita que testes poluam logs/bot_99freelas.log e logs/supervisor.log
    detached_handlers = []
    for logger_name in ("FreelasMonitor", "BotSupervisor"):
        lg = logging.getLogger(logger_name)
        for h in list(lg.handlers):
            if isinstance(h, RotatingFileHandler):
                lg.removeHandler(h)
                detached_handlers.append((lg, h))

    with tempfile.TemporaryDirectory(prefix="bot99_tests_") as tmpdir:
        tmp = Path(tmpdir)
        db.file_path = tmp / "test_bot_data.json"
        db._enable_cloud_sync = False
        settings.PROPOSAL_DRY_RUN = True
        settings.SESSION_LIVE_CHECK_ENABLED = False

        for k in env_keys:
            os.environ.pop(k, None)

        settings.GEMINI_API_KEY = ""
        settings.TELEGRAM_ALERT_ENABLED = False
        settings.TELEGRAM_BOT_TOKEN = ""
        settings.TELEGRAM_CHAT_ID = ""
        settings.TELEGRAM_WEBHOOK_SECRET = ""
        settings.WHATSAPP_ENABLED = False
        settings.WHATSAPP_WEBHOOK_SECRET = ""
        settings.WHATSAPP_PHONE = ""
        settings.CLOUD_SYNC_ENABLED = False

        gemini_service._api_key = ""
        telegram_notifier._config_path = tmp / "test_telegram_config.json"
        whatsapp_service._load_config()

        yield

        db.file_path = orig_path
        db._data = orig_data
        db._enable_cloud_sync = orig_cloud
        settings.PROPOSAL_DRY_RUN = orig_dry_run
        settings.SESSION_LIVE_CHECK_ENABLED = orig_live_check
        gemini_service._api_key = orig_gemini_key
        gemini_service.model = orig_gemini_model
        telegram_notifier._config_path = orig_tg_path

        for k, v in orig_settings.items():
            setattr(settings, k, v)
        for k, v in orig_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

        for lg, h in detached_handlers:
            lg.addHandler(h)
