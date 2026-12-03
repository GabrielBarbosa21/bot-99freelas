"""Sincronização em nuvem gratuita para persistência do banco no Render Free (Card 10.3).

Suporta:
- Repositório privado no GitHub (Contents API, requer apenas escopo `repo` no GITHUB_TOKEN)
- GitHub Gist privado (Gists API, se `CLOUD_SYNC_GIST_ID` estiver configurado)
"""

import os
import json
import base64
import logging
import threading
import urllib.request
import urllib.error
from datetime import datetime
from typing import Optional, Dict, Any

from bot_99freelas.config import settings

logger = logging.getLogger("CloudSync")


class CloudStateSync:
    """Sincroniza `bot_data.json` (sem credenciais) com backup privado na nuvem."""

    STATE_FILENAME = "bot_data.json"

    def __init__(self, debounce_seconds: float = 15.0):
        self.debounce_seconds = debounce_seconds
        self._lock = threading.Lock()
        self._timer: Optional[threading.Timer] = None
        self._pending_payload: Optional[Dict[str, Any]] = None
        self._remote_sha: Optional[str] = None
        self.last_pull_at: Optional[str] = None
        self.last_push_at: Optional[str] = None
        self.last_error: str = ""

    def _get_token(self) -> str:
        return (os.getenv("GITHUB_TOKEN") or settings.GITHUB_TOKEN or "").strip()

    def _get_repo(self) -> str:
        return (os.getenv("CLOUD_SYNC_REPO") or settings.CLOUD_SYNC_REPO or "").strip()

    def _get_gist_id(self) -> str:
        return (os.getenv("CLOUD_SYNC_GIST_ID") or settings.CLOUD_SYNC_GIST_ID or "").strip()

    def is_enabled(self) -> bool:
        env_flag = os.getenv("CLOUD_SYNC_ENABLED")
        enabled = (
            env_flag.lower() in ("true", "1", "yes")
            if env_flag is not None
            else settings.CLOUD_SYNC_ENABLED
        )
        return bool(enabled and self._get_token() and (self._get_repo() or self._get_gist_id()))

    @property
    def backend_name(self) -> str:
        if self._get_gist_id():
            return f"github-gist:{self._get_gist_id()[:8]}"
        if self._get_repo():
            return f"github-repo:{self._get_repo()}"
        return "disabled"

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self._get_token()}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "Bot-99Freelas-CloudSync/1.0",
            "Content-Type": "application/json",
        }

    def pull(self) -> Optional[Dict[str, Any]]:
        """Restaura o estado salvo na nuvem (GitHub Repo privado ou Gist privado)."""
        if not self.is_enabled():
            return None
        try:
            if self._get_gist_id():
                data = self._pull_gist()
            else:
                data = self._pull_repo()
            if isinstance(data, dict):
                self.last_pull_at = datetime.now().isoformat()
                self.last_error = ""
                logger.info(f"☁️ Estado restaurado da nuvem ({self.backend_name}).")
                return data
        except Exception as e:
            self.last_error = str(e)
            logger.warning(f"⚠️ CloudSync pull falhou ({self.backend_name}): {e}")
        return None

    def push_now(self, payload: Dict[str, Any]) -> bool:
        """Envia o estado atual imediatamente para a nuvem."""
        if not self.is_enabled():
            return False
        with self._lock:
            try:
                if self._get_gist_id():
                    ok = self._push_gist(payload)
                else:
                    ok = self._push_repo(payload)
                if ok:
                    self.last_push_at = datetime.now().isoformat()
                    self.last_error = ""
                return ok
            except Exception as e:
                self.last_error = str(e)
                logger.warning(f"⚠️ CloudSync push falhou ({self.backend_name}): {e}")
                return False

    def schedule_push(self, payload: Dict[str, Any]) -> None:
        """Agenda sincronização em background com debounce para não travar requisições."""
        if not self.is_enabled():
            return
        with self._lock:
            self._pending_payload = json.loads(json.dumps(payload, ensure_ascii=False))
            if self._timer is not None:
                self._timer.cancel()
            self._timer = threading.Timer(self.debounce_seconds, self._flush_pending)
            self._timer.daemon = True
            self._timer.start()

    def _flush_pending(self) -> None:
        with self._lock:
            payload = self._pending_payload
            self._pending_payload = None
            self._timer = None
        if payload is not None:
            self.push_now(payload)

    def _pull_repo(self) -> Optional[Dict[str, Any]]:
        repo = self._get_repo()
        url = f"https://api.github.com/repos/{repo}/contents/{self.STATE_FILENAME}"
        req = urllib.request.Request(url, headers=self._headers(), method="GET")
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            self._remote_sha = body.get("sha")
            encoded = (body.get("content") or "").replace("\n", "")
            if not encoded:
                return None
            raw = base64.b64decode(encoded).decode("utf-8")
            return json.loads(raw)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise

    def _push_repo(self, payload: Dict[str, Any]) -> bool:
        repo = self._get_repo()
        url = f"https://api.github.com/repos/{repo}/contents/{self.STATE_FILENAME}"
        if not self._remote_sha:
            try:
                req_get = urllib.request.Request(url, headers=self._headers(), method="GET")
                with urllib.request.urlopen(req_get, timeout=10) as r:
                    self._remote_sha = json.loads(r.read().decode("utf-8")).get("sha")
            except urllib.error.HTTPError as e:
                if e.code != 404:
                    raise

        content_str = json.dumps(payload, indent=2, ensure_ascii=False)
        b64 = base64.b64encode(content_str.encode("utf-8")).decode("ascii")
        body: Dict[str, Any] = {
            "message": f"chore(state): sync bot_data.json ({datetime.now().strftime('%d/%m %H:%M')})",
            "content": b64,
        }
        if self._remote_sha:
            body["sha"] = self._remote_sha

        req_put = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers=self._headers(),
            method="PUT",
        )
        try:
            with urllib.request.urlopen(req_put, timeout=15) as resp:
                res = json.loads(resp.read().decode("utf-8"))
                self._remote_sha = (res.get("content") or {}).get("sha") or self._remote_sha
                return True
        except urllib.error.HTTPError as e:
            if e.code == 409:
                # Conflito de SHA: recarrega SHA atual e tenta 1 vez
                self._remote_sha = None
                req_get = urllib.request.Request(url, headers=self._headers(), method="GET")
                with urllib.request.urlopen(req_get, timeout=10) as r:
                    self._remote_sha = json.loads(r.read().decode("utf-8")).get("sha")
                if self._remote_sha:
                    body["sha"] = self._remote_sha
                req_retry = urllib.request.Request(
                    url,
                    data=json.dumps(body).encode("utf-8"),
                    headers=self._headers(),
                    method="PUT",
                )
                with urllib.request.urlopen(req_retry, timeout=15) as resp:
                    res = json.loads(resp.read().decode("utf-8"))
                    self._remote_sha = (res.get("content") or {}).get("sha")
                    return True
            raise

    def _pull_gist(self) -> Optional[Dict[str, Any]]:
        gist_id = self._get_gist_id()
        url = f"https://api.github.com/gists/{gist_id}"
        req = urllib.request.Request(url, headers=self._headers(), method="GET")
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        file_obj = (body.get("files") or {}).get(self.STATE_FILENAME)
        if not file_obj or not file_obj.get("content"):
            return None
        return json.loads(file_obj["content"])

    def _push_gist(self, payload: Dict[str, Any]) -> bool:
        gist_id = self._get_gist_id()
        url = f"https://api.github.com/gists/{gist_id}"
        body = {
            "files": {
                self.STATE_FILENAME: {
                    "content": json.dumps(payload, indent=2, ensure_ascii=False)
                }
            }
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers=self._headers(),
            method="PATCH",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status in (200, 201)

    def get_status(self) -> Dict[str, Any]:
        return {
            "enabled": self.is_enabled(),
            "backend": self.backend_name,
            "last_pull_at": self.last_pull_at,
            "last_push_at": self.last_push_at,
            "last_error": self.last_error,
        }


cloud_sync = CloudStateSync()
