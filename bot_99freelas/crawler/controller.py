"""Controlador do Monitor em segundo plano com Watchdog e Auto-Restart 24/7 (Card 5.1 & Card 7.2)."""

import asyncio
import shutil
import time
import threading
from collections import deque
from datetime import datetime
from typing import List, Dict, Any, Optional

from bot_99freelas.crawler.monitor import FreelasMonitor
from bot_99freelas.crawler.session import session_manager
from bot_99freelas.storage.db import db
from bot_99freelas.config import settings


class MonitorController:
    """Gerenciador resiliente de ciclo de vida do monitor 24h integrado ao servidor web."""

    def __init__(self, max_log_history: int = 150, initial_backoff_seconds: int = 5, max_backoff_seconds: int = 60):
        self.max_log_history = max_log_history
        self.initial_backoff_seconds = initial_backoff_seconds
        self.max_backoff_seconds = max_backoff_seconds
        self._logs: deque = deque(maxlen=max_log_history)
        self._lock = threading.RLock()
        self._monitor: Optional[FreelasMonitor] = None
        self._thread: Optional[threading.Thread] = None
        self._is_running = False
        self._stop_requested = False
        self._expected_running = False
        self._started_at: Optional[float] = None
        self._last_scan_time: Optional[str] = None
        self._last_scan_ts: Optional[float] = None
        self._next_scan_ts: Optional[float] = None
        self._last_chat_sync_time: Optional[str] = None
        self._last_chat_sync_ts: Optional[float] = None
        self._last_scan_summary: Dict[str, Any] = {}
        self._scan_in_progress = False
        self._scan_lock = threading.Lock()
        self._manual_scan_lock = self._scan_lock
        self._cycles_count = 0
        self._restart_count = 0
        self._last_error: Optional[str] = None
        self._interval_seconds = settings.MONITOR_CHECK_INTERVAL_SECONDS
        self._current_backoff = initial_backoff_seconds

    def add_log(self, message: str) -> None:
        """Registra um evento de log no buffer circular em memória."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        entry = f"[{timestamp}] {message}"
        with self._lock:
            self._logs.append(entry)

    def get_logs(self, limit: int = 100) -> List[str]:
        """Retorna as mensagens de log mais recentes."""
        with self._lock:
            return list(self._logs)[-limit:]

    def clear_logs(self) -> None:
        """Limpa o histórico de logs."""
        with self._lock:
            self._logs.clear()

    @property
    def is_running(self) -> bool:
        """Informa se o monitor está ativo em execução."""
        return self._is_running and self._thread is not None and self._thread.is_alive()

    @property
    def uptime_seconds(self) -> int:
        """Retorna tempo ativo do monitor em segundos."""
        if not self._started_at or not self.is_running:
            return 0
        return max(0, int(time.time() - self._started_at))

    def _create_monitor(self, interval_seconds: int) -> FreelasMonitor:
        """Factory para criar instância do monitor (facilita testes e reinícios)."""
        return FreelasMonitor(
            check_interval_seconds=interval_seconds,
            log_callback=self.add_log,
        )

    def start(self, interval_seconds: Optional[int] = None) -> Dict[str, Any]:
        """Inicia o monitor contínuo em background thread com Watchdog de auto-recuperação."""
        with self._lock:
            if self.is_running:
                return {"success": False, "message": "O monitor já está em execução."}

            self._interval_seconds = interval_seconds or settings.MONITOR_CHECK_INTERVAL_SECONDS
            self._stop_requested = False
            self._expected_running = True
            self._is_running = True
            self._started_at = time.time()
            self._last_error = None
            self._current_backoff = self.initial_backoff_seconds

            def _thread_target():
                self.add_log("🚀 Monitor unificado 24h iniciado com Watchdog de auto-recuperação.")
                try:
                    while not self._stop_requested:
                        try:
                            monitor_instance = self._create_monitor(self._interval_seconds)
                            with self._lock:
                                self._monitor = monitor_instance
                            asyncio.run(monitor_instance.run_loop())

                            if self._stop_requested:
                                break

                            # Loop retornou inesperadamente sem pedido de parada
                            self._restart_count += 1
                            self._last_error = "Ciclo do monitor encerrou inesperadamente."
                            wait_sec = self._current_backoff
                            self.add_log(
                                f"⚠️ Watchdog: monitor encerrou inesperadamente. "
                                f"Auto-restart #{self._restart_count} em {wait_sec}s..."
                            )
                        except Exception as e:
                            if self._stop_requested:
                                break
                            self._restart_count += 1
                            self._last_error = str(e)
                            wait_sec = self._current_backoff
                            self.add_log(
                                f"❌ Watchdog: erro fatal no monitor ({e}). "
                                f"Auto-restart #{self._restart_count} em {wait_sec}s..."
                            )

                        # Backoff exponencial fracionado para responder rápido a stop()
                        for _ in range(max(1, int(wait_sec * 10))):
                            if self._stop_requested:
                                break
                            time.sleep(0.1)
                        self._current_backoff = min(self._current_backoff * 2, self.max_backoff_seconds)
                finally:
                    with self._lock:
                        self._is_running = False
                        self._monitor = None
                    self.add_log("🛑 Monitor 24h pausado.")

            self._thread = threading.Thread(target=_thread_target, daemon=True, name="FreelasMonitorWatchdog")
            self._thread.start()
            return {"success": True, "message": "Monitor ativado com sucesso."}

    def stop(self) -> Dict[str, Any]:
        """Solicita a interrupção suave do monitor contínuo (desativa o Watchdog)."""
        with self._lock:
            self._stop_requested = True
            self._expected_running = False
            if not self.is_running and not self._monitor:
                return {"success": False, "message": "O monitor já se encontra pausado."}

            if self._monitor:
                self._monitor.stop()
            self._is_running = False
            self.add_log("⏳ Solicitando parada suave do monitor...")
            return {"success": True, "message": "Solicitação de parada enviada."}

    def record_scan_event(self, summary: Optional[Dict[str, Any]] = None, from_loop: bool = True) -> None:
        """Registra a conclusão de um ciclo de varredura bem-sucedido."""
        now = time.time()
        self._last_scan_time = datetime.now().strftime("%d/%m %H:%M:%S")
        self._last_scan_ts = now
        if from_loop or self._next_scan_ts is None:
            self._next_scan_ts = now + self._interval_seconds
        self._cycles_count += 1
        if summary:
            self._last_scan_summary = dict(summary)
        # Varredura bem-sucedida reseta o backoff do Watchdog
        self._current_backoff = self.initial_backoff_seconds

    def record_chat_sync_event(self) -> None:
        """Registra a última checagem do Chat ao Vivo (Card 14.4)."""
        self._last_chat_sync_ts = time.time()
        self._last_chat_sync_time = datetime.now().strftime("%H:%M:%S")

    @staticmethod
    def get_system_resources() -> Dict[str, Any]:
        """Coleta métricas leves de RAM, disco e tamanho do banco na VPS sem dependências externas (Card 14.4)."""
        res: Dict[str, Any] = {
            "ram_used_mb": None,
            "ram_total_mb": None,
            "ram_percent": None,
            "disk_used_gb": None,
            "disk_total_gb": None,
            "disk_percent": None,
            "db_size_kb": 0.0,
        }
        try:
            data_dir = settings.get_data_dir()
            target = data_dir if data_dir.exists() else data_dir.parent
            du = shutil.disk_usage(str(target))
            if du.total > 0:
                res["disk_used_gb"] = round(du.used / (1024 ** 3), 1)
                res["disk_total_gb"] = round(du.total / (1024 ** 3), 1)
                res["disk_percent"] = round((du.used / du.total) * 100.0, 1)
        except Exception:
            pass

        try:
            if db.file_path.exists():
                res["db_size_kb"] = round(db.file_path.stat().st_size / 1024.0, 1)
        except Exception:
            pass

        try:
            # Linux /proc/meminfo (VPS / Docker)
            mem_info: Dict[str, int] = {}
            with open("/proc/meminfo", "r", encoding="utf-8") as f:
                for line in f:
                    parts = line.split()
                    if len(parts) >= 2 and parts[0].endswith(":"):
                        mem_info[parts[0][:-1]] = int(parts[1])
            total_kb = mem_info.get("MemTotal", 0)
            avail_kb = mem_info.get("MemAvailable", mem_info.get("MemFree", 0))
            if total_kb > 0:
                used_kb = max(0, total_kb - avail_kb)
                res["ram_total_mb"] = int(round(total_kb / 1024.0))
                res["ram_used_mb"] = int(round(used_kb / 1024.0))
                res["ram_percent"] = round((used_kb / total_kb) * 100.0, 1)
        except Exception:
            pass

        return res

    def trigger_scan_now(self) -> Dict[str, Any]:
        """Executa uma varredura imediata sob demanda no 99Freelas sem colidir com o loop automático (Card 8.1 & 16.5)."""
        if not self._scan_lock.acquire(blocking=False):
            return {"success": False, "message": "Já existe uma varredura em andamento."}
        self._scan_in_progress = True
        try:
            self.add_log("⚡ Varredura imediata solicitada pelo Painel Web...")
            monitor_instance = self._create_monitor(self._interval_seconds)
            summary = asyncio.run(monitor_instance.run_single_scan(cycle_label="Busca Manual", from_loop=False))
            return {
                "success": True,
                "message": (
                    f"Varredura concluída: {summary.get('total_found', 0)} projetos lidos, "
                    f"{summary.get('new_found', 0)} novos ({summary.get('approved_count', 0)} aprovados)."
                ),
                "summary": summary,
            }
        except Exception as e:
            self._last_error = str(e)
            self.add_log(f"❌ Erro na varredura manual: {e}")
            return {"success": False, "message": f"Erro ao varrer 99Freelas: {e}"}
        finally:
            self._scan_in_progress = False
            self._scan_lock.release()

    def trigger_quick_search(self, query: str, max_pages: int = 1) -> Dict[str, Any]:
        """Dispara uma busca sob demanda no 99Freelas por termo (Card 11.2)."""
        clean_q = (query or "").strip()
        if not clean_q:
            return {"success": False, "message": "Informe um termo para pesquisar no 99Freelas.", "projects": []}
        try:
            monitor_instance = self._create_monitor(self._interval_seconds)
            return asyncio.run(monitor_instance.quick_search(clean_q, max_pages=max_pages))
        except Exception as e:
            self._last_error = str(e)
            self.add_log(f"❌ Erro na busca rápida '{clean_q}': {e}")
            return {"success": False, "message": f"Erro ao buscar '{clean_q}' no 99Freelas: {e}", "projects": []}

    def get_health(self) -> Dict[str, Any]:
        """Retorna resumo de saúde para /health (Docker, Render, UptimeRobot e Supervisor)."""
        running = self.is_running
        session_health = session_manager.verify_session_health(live_check=False)
        degraded = self._expected_running and not running
        return {
            "status": "degraded" if degraded else "healthy",
            "service": "bot-99freelas",
            "monitor_running": running,
            "monitor_expected": self._expected_running,
            "uptime_seconds": self.uptime_seconds,
            "cycles_completed": self._cycles_count,
            "restart_count": self._restart_count,
            "last_scan": self._last_scan_time or "Nenhuma varredura ainda",
            "last_error": self._last_error,
            "session_valid": session_health["valid"],
            "mode": "DRY-RUN" if settings.PROPOSAL_DRY_RUN else "LIVE",
        }

    def get_status(self) -> Dict[str, Any]:
        """Retorna o estado operacional consolidado do monitor, radar e sessão."""
        session_health = session_manager.verify_session_health()
        connections_today = db.get_today_connections_used()
        next_scan_in = 0
        if self.is_running and self._next_scan_ts:
            next_scan_in = max(0, int(self._next_scan_ts - time.time()))
        auto_cfg = db.get_auto_submit_config()
        try:
            from bot_99freelas.storage.cloud_sync import cloud_sync
            cs_status = cloud_sync.get_status()
        except Exception:
            cs_status = {"enabled": False}
        return {
            "active": self.is_running,
            "running": self.is_running,
            "scan_in_progress": self._scan_in_progress,
            "uptime_seconds": self.uptime_seconds,
            "interval_seconds": self._interval_seconds,
            "chat_interval_seconds": settings.CHAT_POLL_INTERVAL_SECONDS,
            "last_chat_sync": self._last_chat_sync_time or "Aguardando",
            "next_scan_in_seconds": next_scan_in,
            "cycles_completed": self._cycles_count,
            "restart_count": self._restart_count,
            "last_error": self._last_error,
            "last_scan": self._last_scan_time or "Nenhuma varredura ainda",
            "last_scan_summary": self._last_scan_summary,
            "search_config": db.get_search_config(),
            "connections_used": connections_today,
            "max_connections": db.get_max_connections_per_day(),
            "auto_submit_enabled": auto_cfg["enabled"],
            "auto_submit_min_score": auto_cfg["min_score"],
            "proposal_dry_run": settings.PROPOSAL_DRY_RUN,
            "mode": "DRY-RUN" if settings.PROPOSAL_DRY_RUN else "LIVE",
            "session_valid": session_health["valid"],
            "session_message": session_health["message"],
            "session_live_verified": session_health.get("live_verified", False),
            "system_resources": self.get_system_resources(),
            "cloud_sync": cs_status,
        }


# Instância global compartilhada
monitor_controller = MonitorController()
