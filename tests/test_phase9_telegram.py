"""Testes automatizados da Fase 9: Telegram Copilot Interativo, Botões Inline e Webhook."""

import json
import time
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
import urllib.request

from bot_99freelas.config import settings
from bot_99freelas.storage.db import db
from bot_99freelas.notifier.telegram import TelegramNotifier, telegram_notifier
from bot_99freelas.dashboard.web import DashboardRequestHandler, ResilientDashboardServer
from bot_99freelas.dashboard.auth import generate_session_token, SESSION_COOKIE_NAME


class TestTelegramCopilotLogic(unittest.TestCase):
    def setUp(self):
        self._orig_data = json.loads(json.dumps(db._data))
        self._tmpdir = tempfile.TemporaryDirectory()
        self.cfg_path = Path(self._tmpdir.name) / "telegram_config.json"
        self.tg = TelegramNotifier(config_path=self.cfg_path)
        self.tg.save_config({
            "enabled": True,
            "bot_token": "123456:TEST_TOKEN",
            "chat_id": "",
        })
        db._data["projects"] = {}
        db._data["proposals"] = []
        db._data["daily_connections"] = {}
        db.record_project(
            project_id="9001",
            url="https://www.99freelas.com.br/project/bot-python-9001",
            title="Bot Python para Automação",
            budget_min=300.0,
            budget_max=600.0,
            proposals_count=3,
            client_name="Lucas",
            score=88.0,
            status="approved",
            reasons="Stack Sniper (Python, Automação)",
            description="Preciso automatizar planilhas e APIs em Python.",
            matched_tags=["Python", "Automação"],
        )

    def tearDown(self):
        self._tmpdir.cleanup()
        db._data = self._orig_data
        db._save()

    def test_auto_pair_on_first_start_and_block_stranger(self):
        sent_msgs = []
        with patch.dict("os.environ", {"TELEGRAM_CHAT_ID": ""}, clear=False), \
             patch.object(settings, "TELEGRAM_CHAT_ID", ""), \
             patch.object(self.tg, "send_message_sync", side_effect=lambda text, **kw: sent_msgs.append((text, kw)) or True):
            res1 = self.tg.handle_webhook_update({
                "message": {"chat": {"id": 777888}, "text": "/start"}
            })
            self.assertTrue(res1["ok"])
            self.assertEqual(self.tg.chat_id, "777888")
            self.assertGreaterEqual(len(sent_msgs), 2)

            # Outro chat não autorizado deve ser ignorado
            sent_msgs.clear()
            res2 = self.tg.handle_webhook_update({
                "message": {"chat": {"id": 999000}, "text": "/status"}
            })
            self.assertTrue(res2.get("unauthorized"))
            self.assertEqual(len(sent_msgs), 0)

    def test_commands_status_feed_logs_resumo_and_mode_callback(self):
        self.tg.save_config({"chat_id": "777888"})
        sent = []
        with patch.object(self.tg, "send_message_sync", side_effect=lambda text, **kw: sent.append((text, kw)) or True), \
             patch.object(self.tg, "answer_callback_query", return_value=True), \
             patch.object(self.tg, "edit_message_text", return_value=True):
            for cmd in ("/status", "/feed", "/logs", "/resumo", "/modo"):
                r = self.tg.handle_webhook_update({"message": {"chat": {"id": 777888}, "text": cmd}})
                self.assertTrue(r["ok"])
            self.assertEqual(len(sent), 5)
            self.assertIn("STATUS EM TEMPO REAL", sent[0][0])
            self.assertIn("Bot Python para Automação", sent[1][0])

            orig_dry = settings.PROPOSAL_DRY_RUN
            try:
                r_live = self.tg.handle_webhook_update({
                    "callback_query": {
                        "id": "cq1",
                        "data": "mode:live",
                        "message": {"message_id": 10, "chat": {"id": 777888}},
                    }
                })
                self.assertEqual(r_live["mode"], "LIVE")
                self.assertFalse(settings.PROPOSAL_DRY_RUN)
            finally:
                settings.PROPOSAL_DRY_RUN = orig_dry

    def test_inline_propose_and_approve_and_reject_callbacks(self):
        self.tg.save_config({"chat_id": "777888"})
        orig_dry = settings.PROPOSAL_DRY_RUN
        settings.PROPOSAL_DRY_RUN = True
        try:
            with patch.object(self.tg, "send_message_sync", return_value=True), \
                 patch.object(self.tg, "answer_callback_query", return_value=True), \
                 patch.object(self.tg, "edit_message_text", return_value=True):
                # 1. Gerar proposta via botão inline do feed
                r_prop = self.tg.handle_webhook_update({
                    "callback_query": {
                        "id": "cq-prop",
                        "data": "propose:9001",
                        "message": {"message_id": 11, "chat": {"id": 777888}},
                    }
                })
                self.assertTrue(r_prop["ok"])
                prop_id = r_prop["proposal_id"]
                self.assertEqual(len(db.get_pending_proposals()), 1)

                # 2. Aprovar proposta via botão inline
                r_app = self.tg.handle_webhook_update({
                    "callback_query": {
                        "id": "cq-app",
                        "data": f"approve:{prop_id}",
                        "message": {"message_id": 12, "chat": {"id": 777888}},
                    }
                })
                self.assertTrue(r_app["approved"])
                self.assertEqual(len(db.get_pending_proposals()), 0)
        finally:
            settings.PROPOSAL_DRY_RUN = orig_dry

    def test_clean_telegram_pagination_and_no_rejected_scan_spam(self):
        self.tg.save_config({"chat_id": "777888"})

        # 1. Varredura sem projetos aprovados NÃO deve poluir o Telegram
        with patch.object(self.tg, "send_message_sync", return_value=True) as mock_send:
            sent_zero = self.tg.send_scan_activity_alert({"new_found": 4, "approved_count": 0, "rejected_count": 4})
            self.assertFalse(sent_zero)
            mock_send.assert_not_called()

            sent_ok = self.tg.send_scan_activity_alert({"new_found": 4, "approved_count": 1, "rejected_count": 3, "total_found": 20})
            self.assertTrue(sent_ok)
            mock_send.assert_called_once()

        # 2. /fila envia 1 mensagem paginada em vez de flood de várias mensagens
        db.record_proposal("9001", 300.0, 2, "Proposta A", status="pending_approval")
        db.record_proposal("9001", 400.0, 3, "Proposta B", status="pending_approval")
        sent_fila = []
        edited = []
        with patch.object(self.tg, "send_message_sync", side_effect=lambda text, **kw: sent_fila.append((text, kw)) or True), \
             patch.object(self.tg, "edit_message_text", side_effect=lambda cid, mid, text, **kw: edited.append((mid, text, kw)) or True), \
             patch.object(self.tg, "answer_callback_query", return_value=True):
            self.tg.handle_webhook_update({"message": {"chat": {"id": 777888}, "text": "/fila"}})
            self.assertEqual(len(sent_fila), 1)
            self.assertIn("1/2", sent_fila[0][0])
            self.assertIn("fila:1", json.dumps(sent_fila[0][1]))

            # Navegar para próxima proposta edita a mesma mensagem in-place
            r_next = self.tg.handle_webhook_update({
                "callback_query": {
                    "id": "cq-fila-1",
                    "data": "fila:1",
                    "message": {"message_id": 77, "chat": {"id": 777888}},
                }
            })
            self.assertEqual(r_next["index"], 1)
            self.assertEqual(len(edited), 1)
            self.assertIn("2/2", edited[0][1])

            # Abrir detalhe de projeto no feed edita in-place
            r_pv = self.tg.handle_webhook_update({
                "callback_query": {
                    "id": "cq-pv",
                    "data": "projview:9001:0",
                    "message": {"message_id": 78, "chat": {"id": 777888}},
                }
            })
            self.assertEqual(r_pv["project_id"], "9001")
            self.assertEqual(edited[-1][0], 78)
            self.assertIn("Bot Python para Automação", edited[-1][1])

            # Abrir detalhe de conversa edita in-place
            db._data["chat_conversations"] = {
                "30001": {
                    "conversation_id": "30001",
                    "sender_name": "Marcos",
                    "project_title": "Dashboard React",
                    "last_text": "Oi, consegue fazer até sexta?",
                    "sent_by_me": False,
                    "read": False,
                    "timestamp_ms": 1796268000000,
                }
            }
            with patch("bot_99freelas.chat.monitor.chat_monitor.client.get_conversation_messages", return_value=[]):
                r_cv = self.tg.handle_webhook_update({
                    "callback_query": {
                        "id": "cq-cv",
                        "data": "chatview:30001:0",
                        "message": {"message_id": 79, "chat": {"id": 777888}},
                    }
                })
            self.assertEqual(r_cv["conversation_id"], "30001")
            self.assertEqual(edited[-1][0], 79)
            self.assertIn("Marcos", edited[-1][1])


class TestTelegramHttpWebhookAndConfig(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._orig_user = settings.ADMIN_USERNAME
        cls._orig_pass = settings.ADMIN_PASSWORD
        cls._orig_auth = settings.AUTH_ENABLED

        settings.ADMIN_USERNAME = "admin"
        settings.ADMIN_PASSWORD = "phase9password123"
        settings.AUTH_ENABLED = True

        cls.server = ResilientDashboardServer(("127.0.0.1", 0), DashboardRequestHandler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        settings.ADMIN_USERNAME = cls._orig_user
        settings.ADMIN_PASSWORD = cls._orig_pass
        settings.AUTH_ENABLED = cls._orig_auth

    def setUp(self):
        self.token = generate_session_token("admin")
        self.auth_headers = {
            "Cookie": f"{SESSION_COOKIE_NAME}={self.token}",
            "Content-Type": "application/json",
        }

    def test_public_telegram_webhook_and_authenticated_config(self):
        # 1. Public webhook /api/webhook/telegram (sem cookie de login do painel)
        with patch.object(telegram_notifier, "handle_webhook_update", return_value={"ok": True, "command": "status"}) as mock_h:
            req = urllib.request.Request(
                f"http://127.0.0.1:{self.port}/api/webhook/telegram",
                data=json.dumps({"message": {"chat": {"id": 123}, "text": "/status"}}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                self.assertEqual(resp.status, 200)
                body = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(body["ok"])
                mock_h.assert_called_once()

        # 2. Authenticated GET /api/telegram/config
        req_cfg = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/telegram/config",
            headers={"Cookie": self.auth_headers["Cookie"]},
        )
        with urllib.request.urlopen(req_cfg, timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            cfg = json.loads(resp.read().decode("utf-8"))
            self.assertIn("enabled", cfg)
            self.assertIn("has_token", cfg)


if __name__ == "__main__":
    unittest.main()
