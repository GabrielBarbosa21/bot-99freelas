"""Testes da Fase 7: Segurança, Watchdog 24/7, Healthcheck Real, Persistência Atômica, Submissão e Supervisor."""

import json
import os
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from bot_99freelas.config import Settings, settings
from bot_99freelas.crawler.controller import MonitorController
from bot_99freelas.crawler.session import FreelasSession
from bot_99freelas.crawler.submitter import ProposalSubmitter
from bot_99freelas.dashboard.auth import validate_credentials
from bot_99freelas.dashboard.web import DashboardRequestHandler, ResilientDashboardServer
from bot_99freelas.storage.db import Database, db
from bot_99freelas.supervisor import BotSupervisor


class TestPhase7Security(unittest.TestCase):
    """Card 7.1: Segurança e higiene de credenciais."""

    def test_empty_admin_password_rejected(self):
        orig_user = settings.ADMIN_USERNAME
        orig_pass = settings.ADMIN_PASSWORD
        try:
            settings.ADMIN_USERNAME = "admin"
            settings.ADMIN_PASSWORD = ""
            self.assertFalse(validate_credentials("admin", ""))
            self.assertFalse(validate_credentials("admin", "qualquer"))
        finally:
            settings.ADMIN_USERNAME = orig_user
            settings.ADMIN_PASSWORD = orig_pass

    def test_security_warnings_detect_weak_defaults(self):
        cfg = Settings(AUTH_ENABLED=True, ADMIN_USERNAME="admin", ADMIN_PASSWORD="")
        warnings = cfg.get_security_warnings()
        self.assertGreaterEqual(len(warnings), 2)

        cfg_ok = Settings(
            AUTH_ENABLED=True,
            ADMIN_USERNAME="admin",
            ADMIN_PASSWORD="StrongPassword#2026",
            SESSION_SECRET="x" * 40,
        )
        self.assertEqual(cfg_ok.get_security_warnings(), [])

    def test_render_yaml_has_no_hardcoded_password(self):
        render_path = Path(__file__).resolve().parent.parent / "render.yaml"
        content = render_path.read_text(encoding="utf-8")
        self.assertIn("sync: false", content)
        self.assertIn("DATA_DIR", content)
        self.assertNotIn("IsaBielPaulo", content)


class TestPhase7ResilienceAndHealth(unittest.TestCase):
    """Card 7.2: ThreadingHTTPServer, Watchdog com auto-restart e /health real."""

    def test_watchdog_auto_restarts_on_crash(self):
        controller = MonitorController(
            max_log_history=50,
            initial_backoff_seconds=1,
            max_backoff_seconds=2,
        )
        attempts = {"count": 0}

        class CrashingMonitor:
            def __init__(self):
                self.stop_requested = False

            def stop(self):
                self.stop_requested = True

            async def run_loop(self):
                attempts["count"] += 1
                if attempts["count"] == 1:
                    raise RuntimeError("Falha simulada de rede")
                # Segunda execução roda até stop()
                while not self.stop_requested:
                    time.sleep(0.05)

        with patch.object(controller, "_create_monitor", side_effect=lambda _i: CrashingMonitor()):
            res = controller.start(interval_seconds=1)
            self.assertTrue(res["success"])

            deadline = time.time() + 5.0
            while attempts["count"] < 2 and time.time() < deadline:
                time.sleep(0.05)

            self.assertGreaterEqual(attempts["count"], 2)
            self.assertGreaterEqual(controller._restart_count, 1)
            self.assertTrue(controller.is_running)

            health = controller.get_health()
            self.assertEqual(health["status"], "healthy")
            self.assertTrue(health["monitor_running"])

            controller.stop()
            time.sleep(0.2)
            self.assertFalse(controller.is_running)

    def test_health_endpoint_reports_degraded_when_expected_monitor_dead(self):
        server = ResilientDashboardServer(("127.0.0.1", 0), DashboardRequestHandler)
        port = server.server_port
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            # Cenário saudável
            with patch(
                "bot_99freelas.dashboard.web.monitor_controller.get_health",
                return_value={"status": "healthy", "service": "bot-99freelas", "monitor_running": True},
            ):
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    data = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(data["status"], "healthy")

            # Cenário degradado -> HTTP 503
            with patch(
                "bot_99freelas.dashboard.web.monitor_controller.get_health",
                return_value={"status": "degraded", "service": "bot-99freelas", "monitor_running": False},
            ):
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5)
                self.assertEqual(ctx.exception.code, 503)
                ctx.exception.close()
        finally:
            server.shutdown()
            server.server_close()


class TestPhase7PersistenceAndSession(unittest.TestCase):
    """Card 7.3: Persistência atômica e gestão real de cookies/sessão."""

    def test_atomic_database_save_and_reload(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "nested" / "bot_data.json"
            local_db = Database(file_path=db_path)
            local_db.record_project(
                project_id="999001",
                url="https://99freelas.com.br/project/999001",
                title="Automação Python",
                budget_min=200.0,
                budget_max=500.0,
                proposals_count=3,
                client_name="João",
                score=91.0,
                status="approved",
                reasons="Match perfeito",
            )
            self.assertTrue(db_path.exists())
            self.assertFalse(db_path.with_suffix(".json.tmp").exists())

            reloaded = Database(file_path=db_path)
            self.assertTrue(reloaded.is_project_seen("999001"))

    def test_cookie_file_precedence_over_env_var(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cookie_file = Path(tmpdir) / "session_cookies.json"
            sess = FreelasSession(cookies_path=cookie_file)

            with patch.dict(os.environ, {"SESSION_COOKIES_JSON": '{"JSESSIONID": "env-old"}'}):
                # Antes de salvar arquivo, usa env como bootstrap
                self.assertEqual(sess.load_cookies().get("JSESSIONID"), "env-old")

                # Depois de salvar pelo painel, arquivo prevalece sobre env antiga
                sess.save_cookies({"JSESSIONID": "panel-fresh", "kmlicn": "abc"})
                loaded = sess.load_cookies()
                self.assertEqual(loaded.get("JSESSIONID"), "panel-fresh")
                self.assertEqual(loaded.get("kmlicn"), "abc")

    def test_live_session_health_detects_expired_and_caches(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            sess = FreelasSession(cookies_path=Path(tmpdir) / "session_cookies.json")
            sess.save_cookies({"JSESSIONID": "expired123", "kmlicn": "hash"})

            expired_resp = {
                "reachable": True,
                "authenticated": False,
                "message": "Sessão expirada no 99Freelas.",
            }
            with patch.object(sess, "_check_live_session", return_value=expired_resp) as mock_live:
                h1 = sess.verify_session_health(live_check=True)
                self.assertFalse(h1["valid"])
                self.assertTrue(h1["live_verified"])

                # Segunda chamada dentro do TTL usa cache
                h2 = sess.verify_session_health(live_check=True)
                self.assertFalse(h2["valid"])
                self.assertEqual(mock_live.call_count, 1)


class TestPhase7SubmitterAndSupervisor(unittest.TestCase):
    """Card 7.4 e Card 7.5: Submissão configurável e lockfile do Supervisor."""

    def test_approve_proposal_preserves_pending_when_live_submit_fails(self):
        orig_dry_run = settings.PROPOSAL_DRY_RUN
        try:
            settings.PROPOSAL_DRY_RUN = False
            db._data["projects"] = {
                "proj-live-fail": {
                    "id": "proj-live-fail",
                    "title": "Bot WhatsApp",
                    "url": "https://www.99freelas.com.br/project/proj-live-fail",
                    "client_name": "Maria",
                    "score": 90.0,
                    "status": "approved",
                }
            }
            db._data["proposals"] = []
            db._data["daily_connections"] = {}
            prop_id = db.record_proposal(
                project_id="proj-live-fail",
                price=300.0,
                delivery_days=2,
                proposal_text="Proposta teste live",
                status="pending_approval",
            )

            with patch("bot_99freelas.crawler.submitter.session_manager.get_cookie_header", return_value=None):
                ok, msg = db.approve_proposal(prop_id)
                self.assertFalse(ok)
                self.assertIn("Nenhuma sessão ativa", msg)
                # Continua pendente e sem gastar conexão
                self.assertEqual(len(db.get_pending_proposals()), 1)
                self.assertEqual(db.get_today_connections_used(), 0)
        finally:
            settings.PROPOSAL_DRY_RUN = orig_dry_run

    def test_submitter_respects_dynamic_dry_run_setting(self):
        orig_dry_run = settings.PROPOSAL_DRY_RUN
        try:
            sub = ProposalSubmitter()
            settings.PROPOSAL_DRY_RUN = True
            self.assertTrue(sub.dry_run)
            settings.PROPOSAL_DRY_RUN = False
            self.assertFalse(sub.dry_run)
        finally:
            settings.PROPOSAL_DRY_RUN = orig_dry_run

    def test_supervisor_lockfile_prevents_duplicate_and_recovers_stale(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            lock_path = Path(tmpdir) / "supervisor.lock"
            sup = BotSupervisor(port=5555, lock_path=lock_path)

            # Lock órfão com PID inexistente deve ser recuperado
            lock_path.write_text(json.dumps({"pid": 99999999, "port": 5555}), encoding="utf-8")
            with patch("bot_99freelas.supervisor.is_pid_running", return_value=False):
                self.assertTrue(sup.acquire_lock())

            # Outro supervisor com PID ativo deve ser bloqueado
            lock_path.write_text(json.dumps({"pid": 12345, "port": 5555}), encoding="utf-8")
            with patch("bot_99freelas.supervisor.is_pid_running", return_value=True):
                self.assertFalse(sup.acquire_lock())

            # Limpeza segura
            lock_path.write_text(json.dumps({"pid": os.getpid(), "port": 5555}), encoding="utf-8")
            sup.release_lock()
            self.assertFalse(lock_path.exists())


if __name__ == "__main__":
    unittest.main()
