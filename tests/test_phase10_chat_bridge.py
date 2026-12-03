"""Testes automatizados do Card 10.1: Ponte Real de Chat do 99Freelas -> Telegram & Gemini."""

import asyncio
import json
import time
import tempfile
import threading
import unittest
import urllib.parse
import urllib.request
from pathlib import Path
from unittest.mock import patch

from bot_99freelas.config import settings
from bot_99freelas.storage.db import db
from bot_99freelas.chat.freelas_client import FreelasChatClient
from bot_99freelas.chat.monitor import ChatMonitor, chat_monitor
from bot_99freelas.notifier.telegram import TelegramNotifier
from bot_99freelas.dashboard.web import DashboardRequestHandler, ResilientDashboardServer
from bot_99freelas.dashboard.auth import generate_session_token, SESSION_COOKIE_NAME


class TestFreelasChatClientProtocol(unittest.TestCase):
    def test_list_recent_conversations_decodes_html_entities(self):
        client = FreelasChatClient()
        fake_resp = {
            "status": {"id": 1},
            "result": [
                {
                    "id": 40059060,
                    "idConversa": 17777342,
                    "nomeRemetente": "Camilla V.",
                    "nomeProjeto": "Automa&ccedil;&atilde;o com IA",
                    "descricaoCurta": "Ol&aacute;, consegue entregar em 2 dias?",
                    "visualizada": False,
                    "enviadaPorMim": False,
                    "dhEnvioLong": 1796267797000,
                }
            ],
        }
        with patch.object(client.session, "get_cookie_header", return_value="JSESSIONID=ok"), \
             patch.object(client, "_get_json", return_value=fake_resp):
            convs = client.list_recent_conversations()

        self.assertEqual(len(convs), 1)
        self.assertEqual(convs[0]["conversation_id"], "17777342")
        self.assertEqual(convs[0]["project_title"], "Automação com IA")
        self.assertEqual(convs[0]["snippet"], "Olá, consegue entregar em 2 dias?")
        self.assertFalse(convs[0]["sent_by_me"])
        self.assertFalse(convs[0]["read"])

    def test_send_message_real_protocol_and_error_handling(self):
        client = FreelasChatClient()
        captured = {}

        def fake_post(url, payload_obj, cookie_header, referer=None):
            captured["url"] = url
            captured["payload"] = payload_obj
            captured["referer"] = referer
            return 200, urllib.parse.quote(json.dumps({"status": {"id": 1}, "result": {"id": 555}}))

        with patch.object(client.session, "get_cookie_header", return_value="JSESSIONID=ok"), \
             patch.object(client, "_post_unique_param", side_effect=fake_post):
            ok, msg = client.send_message("17777342", "Olá Camilla! Consigo sim.", dry_run=False)

        self.assertTrue(ok)
        self.assertIn("17777342", msg)
        self.assertEqual(captured["url"], FreelasChatClient.SEND_MESSAGE_URL)
        self.assertEqual(captured["payload"]["idConversa"], 17777342)
        self.assertEqual(captured["payload"]["texto"], "Olá Camilla! Consigo sim.")
        self.assertEqual(captured["referer"], "https://www.99freelas.com.br/talk/17777342")

        # Sessão expirada (status.id == 8)
        with patch.object(client.session, "get_cookie_header", return_value="JSESSIONID=exp"), \
             patch.object(client, "_post_unique_param", return_value=(200, json.dumps({"status": {"id": 8}}))):
            ok_exp, msg_exp = client.send_message("17777342", "Teste", dry_run=False)
            self.assertFalse(ok_exp)
            self.assertIn("expirada", msg_exp.lower())


class TestChatBridgeAndTelegramCallbacks(unittest.TestCase):
    def setUp(self):
        self._orig_data = json.loads(json.dumps(db._data))
        db._data["seen_chat_message_ids"] = []
        db._data["chat_conversations"] = {}
        self._tmpdir = tempfile.TemporaryDirectory()
        self.tg = TelegramNotifier(config_path=Path(self._tmpdir.name) / "tg.json")
        self.tg.save_config({"enabled": True, "bot_token": "123:ABC", "chat_id": "555111"})

    def tearDown(self):
        self._tmpdir.cleanup()
        db._data = self._orig_data
        db._save()

    def test_bootstrap_skips_old_read_and_alerts_unread_client_message(self):
        mon = ChatMonitor()
        fake_recent = [
            {
                "message_id": "100",
                "conversation_id": "10001",
                "sender_name": "Antigo",
                "project_title": "Projeto Velho",
                "snippet": "Obrigado!",
                "sent_by_me": False,
                "read": True,
                "timestamp_ms": 1700000000000,
                "chat_url": "https://www.99freelas.com.br/talk/10001",
            },
            {
                "message_id": "200",
                "conversation_id": "20002",
                "sender_name": "Camilla",
                "project_title": "Agente IA WhatsApp",
                "snippet": "Consegue começar hoje?",
                "sent_by_me": False,
                "read": False,
                "timestamp_ms": 1796268000000,
                "chat_url": "https://www.99freelas.com.br/talk/20002",
            },
        ]
        sent_tg = []

        async def fake_tg_send(text, **kw):
            sent_tg.append((text, kw))
            return True

        with patch.object(mon.client, "list_recent_conversations", return_value=fake_recent), \
             patch.object(mon.client, "get_conversation_messages", return_value=[]), \
             patch("bot_99freelas.chat.monitor.telegram_notifier.send_message", side_effect=fake_tg_send), \
             patch("bot_99freelas.intelligence.gemini.gemini_service.is_configured", return_value=False):
            res = asyncio.run(mon.sync_and_notify())

        # Só a mensagem não lida (200) gerou alerta
        self.assertEqual(res["new_client_messages"], 1)
        self.assertEqual(len(sent_tg), 1)
        self.assertIn("Camilla", sent_tg[0][0])
        self.assertIn("chat_send:20002", json.dumps(sent_tg[0][1]))

    def test_telegram_chat_commands_and_send_callback(self):
        db._data["chat_conversations"]["20002"] = {
            "conversation_id": "20002",
            "sender_name": "Camilla",
            "project_title": "Agente IA WhatsApp",
            "last_text": "Consegue começar hoje?",
            "suggested_reply": "Olá Camilla! Consigo começar ainda hoje assim que aceitar a proposta.",
            "chat_url": "https://www.99freelas.com.br/talk/20002",
            "sent_by_me": False,
            "read": False,
            "timestamp_ms": 1796268000000,
        }
        with patch.object(self.tg, "send_message_sync", return_value=True), \
             patch.object(self.tg, "answer_callback_query", return_value=True), \
             patch.object(self.tg, "edit_message_text", return_value=True), \
             patch.object(chat_monitor, "send_reply_to_freelas", return_value=(True, "Enviado!")) as mock_send:
            # 1. /chat
            r_chat = self.tg.handle_webhook_update({"message": {"chat": {"id": 555111}, "text": "/chat"}})
            self.assertEqual(r_chat["command"], "chat")

            # 2. Botão inline chat_send:20002
            r_cb = self.tg.handle_webhook_update({
                "callback_query": {
                    "id": "cq-chat-1",
                    "data": "chat_send:20002",
                    "message": {"message_id": 50, "chat": {"id": 555111}},
                }
            })
            self.assertTrue(r_cb["sent"])
            mock_send.assert_called_once()

            # 3. Comando manual /r 20002 Olá!
            r_man = self.tg.handle_webhook_update({"message": {"chat": {"id": 555111}, "text": "/r 20002 Olá, vamos fechar!"}})
            self.assertTrue(r_man["sent"])


class TestChatHttpEndpoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._orig_user = settings.ADMIN_USERNAME
        cls._orig_pass = settings.ADMIN_PASSWORD
        cls._orig_auth = settings.AUTH_ENABLED

        settings.ADMIN_USERNAME = "admin"
        settings.ADMIN_PASSWORD = "phase10password"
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
        self._orig_data = json.loads(json.dumps(db._data))
        self.token = generate_session_token("admin")
        self.headers = {"Cookie": f"{SESSION_COOKIE_NAME}={self.token}", "Content-Type": "application/json"}
        db._data["chat_conversations"] = {
            "20002": {
                "conversation_id": "20002",
                "sender_name": "Camilla",
                "project_title": "Agente IA",
                "last_text": "Qual o prazo?",
                "timestamp_ms": 1796268000000,
                "chat_url": "https://www.99freelas.com.br/talk/20002",
                "sent_by_me": False,
                "read": False,
            }
        }

    def tearDown(self):
        db._data = self._orig_data
        db._save()

    def test_chat_api_endpoints(self):
        # GET /api/chat/conversations
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/chat/conversations", headers={"Cookie": self.headers["Cookie"]})
        with urllib.request.urlopen(req, timeout=10) as r:
            convs = json.loads(r.read().decode("utf-8"))
        self.assertEqual(len(convs), 1)
        self.assertEqual(convs[0]["conversation_id"], "20002")

        # POST /api/chat/reply
        with patch.object(chat_monitor, "send_reply_to_freelas", return_value=(True, "Mensagem enviada!")):
            req2 = urllib.request.Request(
                f"http://127.0.0.1:{self.port}/api/chat/reply",
                data=json.dumps({"conversation_id": "20002", "text": "Entrego em 2 dias!"}).encode("utf-8"),
                headers=self.headers,
                method="POST",
            )
            with urllib.request.urlopen(req2, timeout=10) as r2:
                res2 = json.loads(r2.read().decode("utf-8"))
            self.assertTrue(res2["success"])

    def test_chat_messages_thread_endpoint_and_clean_inbox_ui(self):
        fake_hist = [
            {"id": "m2", "sender_name": "Você", "text": "Entrego em 2 dias!", "is_from_me": True, "timestamp_ms": 1796268100000},
            {"id": "m1", "sender_name": "Camilla", "text": "Qual o prazo?", "is_from_me": False, "timestamp_ms": 1796268000000},
        ]
        with patch.object(chat_monitor.client, "get_conversation_messages", return_value=fake_hist):
            req = urllib.request.Request(
                f"http://127.0.0.1:{self.port}/api/chat/messages?conversation_id=20002",
                headers={"Cookie": self.headers["Cookie"]},
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        self.assertEqual(data["conversation"]["conversation_id"], "20002")
        self.assertEqual([m["id"] for m in data["messages"]], ["m1", "m2"])

        # Verifica HTML do inbox 2 colunas no dashboard
        req_html = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/",
            headers={"Cookie": self.headers["Cookie"]},
        )
        with urllib.request.urlopen(req_html, timeout=10) as resp_html:
            html_body = resp_html.read().decode("utf-8")
        self.assertIn("chat-thread-messages", html_body)
        self.assertIn("chat-composer-input", html_body)
        self.assertIn("chat-playground-panel", html_body)


class TestChatMultiFollowUpChronologicalOrder(unittest.TestCase):
    def setUp(self):
        self._orig_data = json.loads(json.dumps(db._data))
        db._data["seen_chat_message_ids"] = ["40068259", "40068263"]
        db._data["chat_conversations"] = {}
        self._tmpdir = tempfile.TemporaryDirectory()
        self.tg = TelegramNotifier(config_path=Path(self._tmpdir.name) / "tg.json")
        self.tg.save_config({"enabled": True, "bot_token": "123:ABC", "chat_id": "555111"})

    def tearDown(self):
        self._tmpdir.cleanup()
        db._data = self._orig_data
        db._save()

    def test_dhCriacaoInMillis_chronological_order_and_grouped_followup_messages(self):
        client = FreelasChatClient()
        # API do 99Freelas retorna newest-first com dhCriacaoInMillis
        fake_conv_resp = {
            "status": {"id": 1},
            "result": {
                "conversaPessoa": {"pessoa": {"id": 2466657}},
                "mensagensDaConversa": [
                    {"id": 40068383, "pessoa": {"id": 2658282, "nomeDecoded": "Rodrigo S."}, "texto": "51 991 0202 25", "dhCriacaoInMillis": 1796320738000},
                    {"id": 40068376, "pessoa": {"id": 2658282, "nomeDecoded": "Rodrigo S."}, "texto": "Me chama no wp", "dhCriacaoInMillis": 1796320700000},
                    {"id": 40068363, "pessoa": {"id": 2658282, "nomeDecoded": "Rodrigo S."}, "texto": "Preciso de um ajuste específico", "dhCriacaoInMillis": 1796320640000},
                    {"id": 40068337, "pessoa": {"id": 2466657, "nomeDecoded": "Gabriel"}, "texto": "Boa tarde! Vamos alinhar.", "dhCriacaoInMillis": 1796320500000},
                    {"id": 40068263, "pessoa": {"id": 2658282, "nomeDecoded": "Rodrigo S."}, "texto": "Tudo bem Gabriel", "dhCriacaoInMillis": 1796320400000},
                    {"id": 40068259, "pessoa": {"id": 2658282, "nomeDecoded": "Rodrigo S."}, "texto": "Boa tarde", "dhCriacaoInMillis": 1796320390000},
                ],
            },
        }
        with patch.object(client.session, "get_cookie_header", return_value="JSESSIONID=ok"), \
             patch.object(client, "_get_json", return_value=fake_conv_resp):
            msgs = client.get_conversation_messages("17782132", limit=15)

        # 1. Ordem cronológica estrita (mais antiga -> mais recente) e timestamps preenchidos
        self.assertEqual([m["id"] for m in msgs], ["40068259", "40068263", "40068337", "40068363", "40068376", "40068383"])
        self.assertEqual(msgs[-1]["timestamp_ms"], 1796320738000)

        # 2. Monitor agrupa as 3 mensagens seguidas mais recentes do cliente (em vez de pegar "Boa tarde")
        mon = ChatMonitor()
        fake_recent = [{
            "message_id": "40068383",
            "conversation_id": "17782132",
            "sender_name": "Rodrigo S.",
            "project_title": "Projeto Teste",
            "snippet": "51 991 0202 25",
            "sent_by_me": False,
            "read": False,
            "timestamp_ms": 1796320738000,
            "chat_url": "https://www.99freelas.com.br/talk/17782132",
        }]
        with patch.object(mon.client, "list_recent_conversations", return_value=fake_recent), \
             patch.object(mon.client, "get_conversation_messages", return_value=msgs):
            incoming = asyncio.run(mon.fetch_incoming_messages())

        self.assertEqual(len(incoming), 1)
        self.assertIn("Preciso de um ajuste específico", incoming[0].text)
        self.assertIn("Me chama no wp", incoming[0].text)
        self.assertIn("51 991 0202 25", incoming[0].text)
        self.assertNotIn("Boa tarde", incoming[0].text)

        # 3. Telegram chatview exibe as 3 mensagens mais recentes (não ficam escondidas!)
        with patch.object(chat_monitor.client, "get_conversation_messages", return_value=msgs):
            card_text, _ = self.tg._build_chat_detail_response("17782132", back_page=0)
        self.assertIn("Preciso de um ajuste específico", card_text)
        self.assertIn("Me chama no wp", card_text)
        self.assertIn("51 991 0202 25", card_text)


if __name__ == "__main__":
    unittest.main()
