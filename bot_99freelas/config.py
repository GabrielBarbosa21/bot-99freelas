"""Configurações globais da aplicação com suporte a .env nativo."""

import os
import time
from pathlib import Path
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent.parent


def _configure_timezone() -> None:
    """Garante fuso horário de Brasília (America/Sao_Paulo) para logs, radar e cota diária em nuvem."""
    os.environ.setdefault("TZ", "America/Sao_Paulo")
    if hasattr(time, "tzset"):
        try:
            time.tzset()
        except Exception:
            pass


_configure_timezone()


def load_env_file(env_path: Path) -> None:
    """Carrega variáveis do arquivo .env sem exigir bibliotecas de terceiros."""
    if not env_path.exists():
        return
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key, val = key.strip(), val.strip()
            if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
                val = val[1:-1]
            if key not in os.environ:
                os.environ[key] = val


# Carrega variáveis locais
load_env_file(BASE_DIR / ".env")


class Settings(BaseModel):
    """Configurações do sistema."""
    GITHUB_TOKEN: str = Field(default_factory=lambda: os.getenv("GITHUB_TOKEN", ""))
    GITHUB_REPO: str = Field(default_factory=lambda: os.getenv("GITHUB_REPO", "GabrielBarbosa21/bot-99freelas"))

    FREELAS_EMAIL: str = Field(default_factory=lambda: os.getenv("FREELAS_EMAIL", ""))
    FREELAS_PASSWORD: str = Field(default_factory=lambda: os.getenv("FREELAS_PASSWORD", ""))

    MAX_CONNECTIONS_PER_DAY: int = Field(default_factory=lambda: int(os.getenv("MAX_CONNECTIONS_PER_DAY", "3")))
    MIN_BUDGET: float = Field(default_factory=lambda: float(os.getenv("MIN_BUDGET", "100.0")))
    MARKET_DISCOUNT_PERCENTAGE: float = Field(default_factory=lambda: float(os.getenv("MARKET_DISCOUNT_PERCENTAGE", "20.0")))

    # Parâmetros de Filtro e Busca Sniper (Card 6.3)
    MAX_PROPOSALS: int = Field(default_factory=lambda: int(os.getenv("MAX_PROPOSALS", "15")))
    TARGET_KEYWORDS: str = Field(
        default_factory=lambda: os.getenv(
            "TARGET_KEYWORDS",
            "python, automacao, scraping, bot, api, backend, ia, dados, script, playwright, selenium, fastapi",
        )
    )
    BLACKLIST_KEYWORDS: str = Field(
        default_factory=lambda: os.getenv(
            "BLACKLIST_KEYWORDS",
            "tcc, monografia, digitacao, trabalho academico, formatacao abnt, artigo cientifico",
        )
    )
    SEARCH_CATEGORIES: str = Field(
        default_factory=lambda: os.getenv("SEARCH_CATEGORIES", "web-mobile-e-software")
    )

    # Modo de Envio (Trava Human-in-the-Loop: falso por padrão para exigir aprovação)
    AUTO_SUBMIT_ENABLED: bool = Field(
        default_factory=lambda: os.getenv("AUTO_SUBMIT_ENABLED", "false").lower() in ("true", "1", "yes")
    )
    AUTO_SUBMIT_MIN_SCORE: float = Field(
        default_factory=lambda: float(os.getenv("AUTO_SUBMIT_MIN_SCORE", "90.0"))
    )
    PROPOSAL_DRY_RUN: bool = Field(
        default_factory=lambda: os.getenv("PROPOSAL_DRY_RUN", "true").lower() in ("true", "1", "yes")
    )

    # Persistência e Operação 24/7 (Fase 7)
    DATA_DIR: str = Field(default_factory=lambda: os.getenv("DATA_DIR", ""))
    MONITOR_CHECK_INTERVAL_SECONDS: int = Field(
        default_factory=lambda: int(os.getenv("MONITOR_CHECK_INTERVAL_SECONDS", "60"))
    )
    CHAT_POLL_INTERVAL_SECONDS: int = Field(
        default_factory=lambda: int(os.getenv("CHAT_POLL_INTERVAL_SECONDS", "25"))
    )
    SESSION_HEALTH_TTL_SECONDS: int = Field(
        default_factory=lambda: int(os.getenv("SESSION_HEALTH_TTL_SECONDS", "300"))
    )
    SESSION_LIVE_CHECK_ENABLED: bool = Field(
        default_factory=lambda: os.getenv("SESSION_LIVE_CHECK_ENABLED", "true").lower() in ("true", "1", "yes")
    )

    # Persistência em Nuvem Gratuita (Card 10.3 - GitHub Repo Privado ou Gist Privado)
    CLOUD_SYNC_ENABLED: bool = Field(
        default_factory=lambda: os.getenv("CLOUD_SYNC_ENABLED", "false").lower() in ("true", "1", "yes")
    )
    CLOUD_SYNC_REPO: str = Field(default_factory=lambda: os.getenv("CLOUD_SYNC_REPO", ""))
    CLOUD_SYNC_GIST_ID: str = Field(default_factory=lambda: os.getenv("CLOUD_SYNC_GIST_ID", ""))

    # Segurança e Autenticação do Painel Web (Card 6.1 & Card 7.1)
    AUTH_ENABLED: bool = Field(
        default_factory=lambda: os.getenv("AUTH_ENABLED", "true").lower() in ("true", "1", "yes")
    )
    ADMIN_USERNAME: str = Field(default_factory=lambda: os.getenv("ADMIN_USERNAME", "admin"))
    ADMIN_PASSWORD: str = Field(default_factory=lambda: os.getenv("ADMIN_PASSWORD", ""))
    SESSION_SECRET: str = Field(
        default_factory=lambda: os.getenv("SESSION_SECRET", "bot99freelas-secure-session-key-change-me")
    )

    # Notificações no Telegram (Opcional)
    TELEGRAM_ALERT_ENABLED: bool = Field(
        default_factory=lambda: os.getenv("TELEGRAM_ALERT_ENABLED", "false").lower() in ("true", "1", "yes")
    )
    TELEGRAM_BOT_TOKEN: str = Field(default_factory=lambda: os.getenv("TELEGRAM_BOT_TOKEN", ""))
    TELEGRAM_CHAT_ID: str = Field(default_factory=lambda: os.getenv("TELEGRAM_CHAT_ID", ""))
    TELEGRAM_WEBHOOK_SECRET: str = Field(default_factory=lambda: os.getenv("TELEGRAM_WEBHOOK_SECRET", ""))

    # WhatsApp Copilot (Card 6.4, 6.5, 6.6)
    WHATSAPP_ENABLED: bool = Field(
        default_factory=lambda: os.getenv("WHATSAPP_ENABLED", "false").lower() in ("true", "1", "yes")
    )
    WHATSAPP_API_URL: str = Field(
        default_factory=lambda: os.getenv("WHATSAPP_API_URL", "http://localhost:8080")
    )
    WHATSAPP_API_KEY: str = Field(default_factory=lambda: os.getenv("WHATSAPP_API_KEY", ""))
    WHATSAPP_INSTANCE: str = Field(
        default_factory=lambda: os.getenv("WHATSAPP_INSTANCE", "bot99freelas")
    )
    WHATSAPP_PHONE: str = Field(default_factory=lambda: os.getenv("WHATSAPP_PHONE", ""))
    WHATSAPP_WEBHOOK_SECRET: str = Field(
        default_factory=lambda: os.getenv("WHATSAPP_WEBHOOK_SECRET", "")
    )

    # Inteligência Artificial (Google Gemini)
    GEMINI_API_KEY: str = Field(default_factory=lambda: os.getenv("GEMINI_API_KEY", ""))
    GEMINI_MODEL: str = Field(
        default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
    )

    def get_data_dir(self) -> Path:
        """Retorna o diretório persistente de dados (prioriza DATA_DIR ou BASE_DIR/data)."""
        configured = self.DATA_DIR or os.getenv("DATA_DIR", "")
        if configured:
            return Path(configured)
        return BASE_DIR / "data"

    def get_security_warnings(self) -> list[str]:
        """Retorna avisos de segurança para configurações inseguras em produção."""
        warnings: list[str] = []
        if self.AUTH_ENABLED:
            if not self.ADMIN_PASSWORD or len(self.ADMIN_PASSWORD.strip()) < 8:
                warnings.append(
                    "ADMIN_PASSWORD não configurada ou muito curta (< 8 caracteres). "
                    "Defina ADMIN_PASSWORD no .env ou nas variáveis de ambiente da nuvem."
                )
            if self.SESSION_SECRET == "bot99freelas-secure-session-key-change-me":
                warnings.append(
                    "SESSION_SECRET está usando o valor padrão. Defina uma chave aleatória longa em produção."
                )
        return warnings


settings = Settings()
