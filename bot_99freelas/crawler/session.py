"""Gerenciamento de sessão autenticada, cookies persistentes e verificação real no 99Freelas (Card 2.1 & Card 7.3)."""

import os
import json
import time
import urllib.request
import urllib.error
from pathlib import Path
from typing import Optional, Dict, Any
from bot_99freelas.config import BASE_DIR, settings

LEGACY_COOKIES_FILE = BASE_DIR / "session_cookies.json"
COOKIES_FILE = settings.get_data_dir() / "session_cookies.json"


class FreelasSession:
    """Gerencia a persistência atômica de cookies e validação de sessão no 99Freelas."""

    DEFAULT_HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
    }

    LIVE_CHECK_URL = "https://www.99freelas.com.br/dashboard"

    def __init__(self, cookies_path: Optional[Path] = None):
        self._is_default_path = cookies_path is None
        self.cookies_path = Path(cookies_path) if cookies_path is not None else COOKIES_FILE
        self._live_cache: Optional[Dict[str, Any]] = None
        self._live_cache_ts: float = 0.0

    def _invalidate_cache(self) -> None:
        self._live_cache = None
        self._live_cache_ts = 0.0

    def save_cookies(self, cookies: Dict[str, str]) -> None:
        """Salva cookies de sessão em disco de forma atômica (.tmp + os.replace)."""
        self.cookies_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.cookies_path.with_suffix(self.cookies_path.suffix + ".tmp")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(cookies, f, indent=2)
            f.flush()
            try:
                os.fsync(f.fileno())
            except Exception:
                pass
        os.replace(tmp_path, self.cookies_path)
        self._invalidate_cache()

    def _read_cookie_file(self, path: Path) -> Dict[str, str]:
        if not path.exists():
            return {}
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def load_cookies(self) -> Dict[str, str]:
        """Carrega cookies priorizando arquivo atualizado via painel/login, com fallback para legado e env.

        Ordem de precedência (Card 7.3):
        1. Arquivo persistente configurado (ex: data/session_cookies.json) — permite renovar cookies pelo Painel Web
           mesmo quando SESSION_COOKIES_JSON antiga ainda estiver definida no ambiente da nuvem.
        2. Arquivo legado na raiz (session_cookies.json), se usando caminho padrão.
        3. Variável de ambiente SESSION_COOKIES_JSON (bootstrap inicial em Docker/Render/Railway).
        """
        file_cookies = self._read_cookie_file(self.cookies_path)
        if file_cookies:
            return file_cookies

        if self._is_default_path and LEGACY_COOKIES_FILE.resolve() != self.cookies_path.resolve():
            legacy_cookies = self._read_cookie_file(LEGACY_COOKIES_FILE)
            if legacy_cookies:
                return legacy_cookies

        env_cookies = os.getenv("SESSION_COOKIES_JSON")
        if env_cookies:
            try:
                data = json.loads(env_cookies)
                if isinstance(data, dict) and data:
                    return data
            except Exception:
                pass

        return {}

    def get_cookie_header(self) -> Optional[str]:
        """Gera string do header Cookie a partir dos cookies salvos."""
        cookies = self.load_cookies()
        if not cookies:
            return None
        return "; ".join([f"{k}={v}" for k, v in cookies.items()])

    def is_authenticated(self) -> bool:
        """Verifica se existem cookies de sessão gravados."""
        cookies = self.load_cookies()
        return bool(cookies)

    def _check_live_session(self, cookie_header: str) -> Dict[str, Any]:
        """Consulta o 99Freelas para validar se a sessão não foi expirada no servidor."""
        req = urllib.request.Request(
            self.LIVE_CHECK_URL,
            headers={
                **self.DEFAULT_HEADERS,
                "Cookie": cookie_header,
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                final_url = (resp.geturl() or "").lower()
                html = resp.read().decode("utf-8", errors="ignore").lower()
                if "/login" in final_url or "entrar na minha conta" in html or 'action="/login"' in html:
                    return {
                        "reachable": True,
                        "authenticated": False,
                        "message": "Sessão expirada no 99Freelas (redirecionado para login). Renove os cookies no Painel.",
                    }
                return {
                    "reachable": True,
                    "authenticated": True,
                    "message": "Sessão verificada online e ativa no 99Freelas.",
                }
        except urllib.error.HTTPError as e:
            if e.code == 401:
                return {
                    "reachable": True,
                    "authenticated": False,
                    "waf_blocked": False,
                    "message": f"Sessão recusada pelo 99Freelas (HTTP {e.code}). Renove os cookies.",
                }
            if e.code == 403:
                hdrs = e.headers or {}
                server_hdr = str(hdrs.get("Server", "")).lower()
                cf_mitigated = str(hdrs.get("cf-mitigated", "")).lower()
                cf_ray = str(hdrs.get("CF-Ray", ""))
                err_body = ""
                try:
                    err_body = e.read().decode("utf-8", errors="ignore").lower()
                except Exception:
                    pass
                is_waf = (
                    "cloudflare" in server_hdr
                    or bool(cf_mitigated)
                    or bool(cf_ray)
                    or any(
                        tok in err_body
                        for tok in ("cloudflare", "just a moment", "attention required", "cf-browser-verification")
                    )
                )
                if is_waf:
                    return {
                        "reachable": False,
                        "authenticated": None,
                        "waf_blocked": True,
                        "message": "Bloqueio temporário do Cloudflare/WAF (HTTP 403) no IP do servidor; seus cookies seguem salvos.",
                    }
                return {
                    "reachable": True,
                    "authenticated": False,
                    "waf_blocked": False,
                    "message": f"Sessão recusada pelo 99Freelas (HTTP {e.code}). Renove os cookies.",
                }
            return {
                "reachable": False,
                "authenticated": None,
                "waf_blocked": False,
                "message": f"Não foi possível confirmar sessão online (HTTP {e.code}); mantendo validação local.",
            }
        except Exception as e:
            return {
                "reachable": False,
                "authenticated": None,
                "waf_blocked": False,
                "message": f"Falha temporária de rede ao validar sessão online ({e}); mantendo validação local.",
            }

    def verify_session_health(self, live_check: bool = False, force: bool = False) -> Dict[str, Any]:
        """Verifica a integridade local e (opcionalmente) online com cache TTL da sessão salva."""
        cookies = self.load_cookies()
        if not cookies:
            return {
                "valid": False,
                "has_cookies": False,
                "cookie_count": 0,
                "live_verified": False,
                "message": "Nenhum cookie de sessão encontrado. Faça login ou cole os cookies no Painel Web.",
            }

        # Checa presença de cookies de autenticação do 99Freelas
        has_jsession = "JSESSIONID" in cookies or any("session" in k.lower() for k in cookies)
        has_auth_hash = any(k in cookies for k in ["kmlicn", "kmlicin", "sgcn"])
        locally_valid = has_jsession or has_auth_hash

        if not locally_valid:
            return {
                "valid": False,
                "has_cookies": True,
                "cookie_count": len(cookies),
                "live_verified": False,
                "message": "Cookies presentes, mas faltam tokens de autenticação (JSESSIONID/kmlicn).",
            }

        if not live_check:
            return {
                "valid": True,
                "has_cookies": True,
                "cookie_count": len(cookies),
                "live_verified": False,
                "message": "Sessão válida e ativa no 99Freelas.",
            }

        now = time.time()
        ttl = max(30, settings.SESSION_HEALTH_TTL_SECONDS)
        if not force and self._live_cache is not None and (now - self._live_cache_ts) < ttl:
            return dict(self._live_cache)

        cookie_header = "; ".join([f"{k}={v}" for k, v in cookies.items()])
        live_res = self._check_live_session(cookie_header)

        if live_res["authenticated"] is False:
            result = {
                "valid": False,
                "has_cookies": True,
                "cookie_count": len(cookies),
                "live_verified": True,
                "message": live_res["message"],
            }
        elif live_res["authenticated"] is True:
            result = {
                "valid": True,
                "has_cookies": True,
                "cookie_count": len(cookies),
                "live_verified": True,
                "message": live_res["message"],
            }
        else:
            # Erro temporário de rede ou WAF Cloudflare não invalida cookies válidos localmente
            result = {
                "valid": True,
                "has_cookies": True,
                "cookie_count": len(cookies),
                "live_verified": False,
                "waf_blocked": bool(live_res.get("waf_blocked", False)),
                "message": live_res["message"],
            }

        self._live_cache = dict(result)
        self._live_cache_ts = now
        return result


session_manager = FreelasSession()
