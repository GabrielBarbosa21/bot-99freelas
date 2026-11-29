"""Supervisor 24/7 com auto-restart, lockfile anti-duplicidade e healthcheck ativo (Card 7.5)."""

import os
import sys
import time
import json
import signal
import logging
import subprocess
import urllib.request
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional

from bot_99freelas.config import BASE_DIR, settings

LOGS_DIR = BASE_DIR / "logs"
LOGS_DIR.mkdir(parents=True, exist_ok=True)
SUPERVISOR_LOG_FILE = LOGS_DIR / "supervisor.log"
LOCK_FILE = settings.get_data_dir() / "supervisor.lock"


def _build_logger() -> logging.Logger:
    log = logging.getLogger("BotSupervisor")
    log.setLevel(logging.INFO)
    if not log.handlers:
        try:
            fh = RotatingFileHandler(
                SUPERVISOR_LOG_FILE,
                maxBytes=5 * 1024 * 1024,
                backupCount=3,
                encoding="utf-8",
            )
            fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
            log.addHandler(fh)
        except Exception:
            pass
        ch = logging.StreamHandler()
        ch.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        log.addHandler(ch)
    return log


logger = _build_logger()


def is_pid_running(pid: int) -> bool:
    """Verifica se um processo com o PID informado ainda está ativo no sistema operacional."""
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            STILL_ACTIVE = 259
            handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            if not handle:
                return False
            try:
                exit_code = ctypes.c_ulong()
                if ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                    return exit_code.value == STILL_ACTIVE
                return True
            finally:
                ctypes.windll.kernel32.CloseHandle(handle)
        except Exception:
            return False
    else:
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False


class BotSupervisor:
    """Mantém o Painel Web + Monitor 24h sempre vivos com reinício automático e healthcheck."""

    def __init__(
        self,
        port: Optional[int] = None,
        no_browser: bool = True,
        health_interval: int = 30,
        max_health_failures: int = 3,
        lock_path: Optional[Path] = None,
    ):
        self.port = port or int(os.getenv("PORT", "5000"))
        self.no_browser = no_browser
        self.health_interval = health_interval
        self.max_health_failures = max_health_failures
        self.lock_path = lock_path or LOCK_FILE
        self.stop_requested = False
        self._child: Optional[subprocess.Popen] = None

    def acquire_lock(self) -> bool:
        """Garante instância única via lockfile com limpeza automática de PID órfão."""
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        if self.lock_path.exists():
            try:
                data = json.loads(self.lock_path.read_text(encoding="utf-8"))
                existing_pid = int(data.get("pid", 0))
                if existing_pid and existing_pid != os.getpid() and is_pid_running(existing_pid):
                    logger.warning(
                        f"Supervisor já está em execução (PID {existing_pid}). Evitando instância duplicada."
                    )
                    return False
            except Exception:
                pass

        payload = {
            "pid": os.getpid(),
            "port": self.port,
            "started_at": time.time(),
        }
        tmp = self.lock_path.with_suffix(".lock.tmp")
        tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        os.replace(tmp, self.lock_path)
        return True

    def release_lock(self) -> None:
        """Remove o lockfile ao encerrar o supervisor."""
        try:
            if self.lock_path.exists():
                data = json.loads(self.lock_path.read_text(encoding="utf-8"))
                if int(data.get("pid", 0)) == os.getpid():
                    self.lock_path.unlink(missing_ok=True)
        except Exception:
            pass

    def check_health(self) -> bool:
        """Consulta /health local para confirmar que o processo filho está respondendo e saudável."""
        url = f"http://127.0.0.1:{self.port}/health"
        try:
            with urllib.request.urlopen(url, timeout=8) as resp:
                return resp.status == 200
        except Exception:
            return False

    def stop(self) -> None:
        """Encerra o supervisor e o processo filho de forma limpa."""
        self.stop_requested = True
        if self._child and self._child.poll() is None:
            logger.info(f"Encerrando processo filho (PID {self._child.pid})...")
            try:
                self._child.terminate()
                self._child.wait(timeout=10)
            except Exception:
                try:
                    self._child.kill()
                except Exception:
                    pass

    def _spawn_child(self) -> subprocess.Popen:
        env = os.environ.copy()
        env["PORT"] = str(self.port)
        env["PYTHONUNBUFFERED"] = "1"
        if self.no_browser:
            env["BOT_NO_BROWSER"] = "1"

        cmd = [sys.executable, "-m", "bot_99freelas", "dashboard"]
        logger.info(f"Iniciando processo filho: {' '.join(cmd)} (porta {self.port})")

        log_fp = open(SUPERVISOR_LOG_FILE, "a", encoding="utf-8")
        creation_flags = 0
        if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW"):
            creation_flags = subprocess.CREATE_NO_WINDOW if self.no_browser else 0

        proc = subprocess.Popen(
            cmd,
            cwd=str(BASE_DIR),
            env=env,
            stdout=log_fp,
            stderr=subprocess.STDOUT,
            creationflags=creation_flags,
        )
        proc._log_fp = log_fp  # type: ignore[attr-defined]
        return proc

    def run_forever(self) -> int:
        """Executa o loop de supervisão contínua 24/7 com auto-restart e healthcheck."""
        if not self.acquire_lock():
            return 0

        def _handle_sig(signum, _frame):
            logger.info(f"Sinal {signum} recebido pelo supervisor. Encerrando...")
            self.stop()

        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                signal.signal(sig, _handle_sig)
            except Exception:
                pass

        backoff = 5
        restarts = 0
        logger.info("=" * 60)
        logger.info(f"🛡️ SUPERVISOR 24/7 DO BOT 99FREELAS INICIADO (PID {os.getpid()})")
        logger.info(f"📡 Porta monitorada: {self.port} | Healthcheck a cada {self.health_interval}s")
        logger.info("=" * 60)

        try:
            while not self.stop_requested:
                started_at = time.time()
                self._child = self._spawn_child()
                consecutive_failures = 0
                last_health_ts = started_at

                # Aguarda processo morrer ou falhar repetidamente no healthcheck
                while not self.stop_requested:
                    rc = self._child.poll()
                    if rc is not None:
                        uptime = int(time.time() - started_at)
                        logger.warning(f"Processo filho encerrou com código {rc} após {uptime}s.")
                        if uptime >= 60:
                            backoff = 5
                        break

                    now = time.time()
                    # Dá 15s de aquecimento inicial antes do primeiro healthcheck
                    if now - started_at >= 15 and (now - last_health_ts) >= self.health_interval:
                        last_health_ts = now
                        if self.check_health():
                            consecutive_failures = 0
                        else:
                            consecutive_failures += 1
                            logger.warning(
                                f"Healthcheck falhou ({consecutive_failures}/{self.max_health_failures}) na porta {self.port}."
                            )
                            if consecutive_failures >= self.max_health_failures:
                                logger.error("Processo filho sem resposta no /health. Forçando reinício...")
                                try:
                                    self._child.terminate()
                                    self._child.wait(timeout=8)
                                except Exception:
                                    try:
                                        self._child.kill()
                                    except Exception:
                                        pass
                                break

                    time.sleep(1)

                # Fecha descritor de log do filho
                try:
                    log_fp = getattr(self._child, "_log_fp", None)
                    if log_fp:
                        log_fp.close()
                except Exception:
                    pass

                if self.stop_requested:
                    break

                restarts += 1
                logger.info(f"🔄 Reiniciando Bot 99Freelas em {backoff}s (reinício #{restarts})...")
                for _ in range(backoff):
                    if self.stop_requested:
                        break
                    time.sleep(1)
                backoff = min(backoff * 2, 60)
        finally:
            self.stop()
            self.release_lock()
            logger.info("🛑 Supervisor 24/7 encerrado com segurança.")
        return 0


def run_supervisor(port: Optional[int] = None, no_browser: bool = True) -> int:
    """Ponto de entrada CLI para o supervisor 24/7."""
    sup = BotSupervisor(port=port, no_browser=no_browser)
    return sup.run_forever()
