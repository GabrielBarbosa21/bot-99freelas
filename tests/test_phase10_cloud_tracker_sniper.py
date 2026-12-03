"""Testes automatizados dos Cards 10.3, 10.4 e 10.5: CloudSync, /my-proposals, Preço e Sniper Frescor."""

import base64
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from bot_99freelas.models.project import Project, ClientProfile
from bot_99freelas.storage.db import Database, db
from bot_99freelas.storage.cloud_sync import CloudStateSync
from bot_99freelas.crawler.parser import FreelasParser
from bot_99freelas.crawler.proposals_tracker import MyProposalsTracker
from bot_99freelas.filters.relevance import ProjectFilter
from bot_99freelas.notifier.telegram import TelegramNotifier


SAMPLE_MY_PROPOSALS_HTML = """
<ul class="proposal-list list-container">
  <li class="box-proposta">
    <div class="proposal-title">
      <span class="status status-proposta-3"> Aguardando resposta </span>
      <a class="link link-blue" href="/project/agente-ia-whatsapp-801890">Agente de IA para WhatsApp</a>
    </div>
    <div class="proposal-info">
      <p class="proposal-info-top">
        Enviada: <b>03/12/2026</b> |
        Oferta: <b>R$ 144,00</b> |
        Oferta Final: <b>R$ 180,00</b> |
        Duração estimada: <b> 1 dia </b> |
        <a class="link link-blue" href="/talk/17777342"> Mensagens (1)</a>
      </p>
    </div>
  </li>
</ul>
"""


class TestCard103CloudSync(unittest.TestCase):
    def test_cloud_sync_repo_pull_and_startup_restore(self):
        sync = CloudStateSync(debounce_seconds=0.1)
        remote_state = {
            "projects": {"999": {"id": "999", "title": "Projeto Restaurado"}},
            "proposals": [],
            "daily_connections": {},
            "freelancer_profile": {"name": "Gabriel Nuvem"},
        }
        b64_content = base64.b64encode(json.dumps(remote_state).encode("utf-8")).decode("ascii")

        class FakeResp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self):
                return json.dumps({"sha": "abc123", "content": b64_content}).encode("utf-8")

        with patch.dict(os.environ, {
            "CLOUD_SYNC_ENABLED": "true",
            "CLOUD_SYNC_REPO": "GabrielBarbosa21/bot-99freelas-state",
            "CLOUD_SYNC_GIST_ID": "",
            "GITHUB_TOKEN": "ghp_test",
        }), patch("urllib.request.urlopen", return_value=FakeResp()):
            pulled = sync.pull()
            self.assertEqual(pulled["freelancer_profile"]["name"], "Gabriel Nuvem")
            self.assertEqual(sync._remote_sha, "abc123")

            with tempfile.TemporaryDirectory() as tmp:
                local_db = Database(file_path=Path(tmp) / "bot_data.json", enable_cloud_sync=True)
                self.assertTrue(local_db.is_project_seen("999"))
                self.assertEqual(local_db.get_freelancer_profile()["name"], "Gabriel Nuvem")


class TestCard104TrackerAndTelegramPrice(unittest.TestCase):
    def setUp(self):
        self._orig_data = json.loads(json.dumps(db._data))
        self._tmpdir = tempfile.TemporaryDirectory()
        self.tg = TelegramNotifier(config_path=Path(self._tmpdir.name) / "tg.json")
        self.tg.save_config({"enabled": True, "bot_token": "123:ABC", "chat_id": "901857"})

    def tearDown(self):
        self._tmpdir.cleanup()
        db._data = self._orig_data
        db._save()

    def test_parse_my_proposals_html_and_detect_accepted_status(self):
        parsed = MyProposalsTracker.parse_my_proposals_html(SAMPLE_MY_PROPOSALS_HTML)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]["project_id"], "801890")
        self.assertEqual(parsed[0]["offer_value"], 144.0)
        self.assertEqual(parsed[0]["conversation_id"], "17777342")

        tracker = MyProposalsTracker()
        db._data["tracked_my_proposals"] = {
            "801890": {**parsed[0], "status_label": "Aguardando resposta"}
        }
        accepted_item = {**parsed[0], "status_label": "Aceita"}
        with patch.object(tracker, "fetch_my_proposals", return_value=[accepted_item]), \
             patch("bot_99freelas.notifier.telegram.telegram_notifier.send_message_sync", return_value=True) as mock_tg:
            res = tracker.sync_and_notify()

        self.assertEqual(len(res["changes"]), 1)
        self.assertEqual(res["changes"][0]["new_status"], "Aceita")
        mock_tg.assert_called_once()

    def test_telegram_price_buttons_and_preco_command(self):
        db._data["projects"]["p104"] = {"id": "p104", "title": "Bot Python", "url": "https://99freelas.com.br/project/p104"}
        prop_id = db.record_proposal("p104", 200.0, 2, "Proposta teste", status="pending_approval")

        with patch.object(self.tg, "send_message_sync", return_value=True), \
             patch.object(self.tg, "answer_callback_query", return_value=True), \
             patch.object(self.tg, "edit_message_text", return_value=True):
            # -15% de R$ 200 -> R$ 170
            r_down = self.tg.handle_webhook_update({
                "callback_query": {
                    "id": "cq-p1",
                    "data": f"price:{prop_id}:down",
                    "message": {"message_id": 77, "chat": {"id": 901857}},
                }
            })
            self.assertTrue(r_down["ok"])
            self.assertEqual(r_down["price"], 170.0)

            # Comando manual /preco <id> 285
            r_cmd = self.tg.handle_webhook_update({
                "message": {"chat": {"id": 901857}, "text": f"/preco {prop_id} 285"}
            })
            self.assertTrue(r_cmd["ok"])
            self.assertEqual(r_cmd["price"], 285.0)


class TestCard105FreshnessSniperAndTelegramFilters(unittest.TestCase):
    def setUp(self):
        self._orig_data = json.loads(json.dumps(db._data))
        self._tmpdir = tempfile.TemporaryDirectory()
        self.tg = TelegramNotifier(config_path=Path(self._tmpdir.name) / "tg.json")
        self.tg.save_config({"enabled": True, "bot_token": "123:ABC", "chat_id": "901857"})

    def tearDown(self):
        self._tmpdir.cleanup()
        db._data = self._orig_data
        db._save()

    def test_parser_extracts_published_at_and_filter_gives_freshness_bonus(self):
        ten_min_ago_ms = int((datetime.now() - timedelta(minutes=10)).timestamp() * 1000)
        future_ms = int((datetime.now() + timedelta(days=5)).timestamp() * 1000)
        html_block = f"""
        data-id="809999">
        <h1 class="title"><a href="/project/bot-python-fresco-809999">Bot Python Recente</a></h1>
        <p class="item-text information">
          Publicado: <b class="datetime" cp-datetime="{ten_min_ago_ms}"></b>
          Tempo restante: <b class="datetime-restante" cp-datetime="{future_ms}"></b>
          Propostas: <b>1</b>
        </p>
        <div class="item-text description formatted-text">Preciso de automação em Python com API REST urgente para empresa.</div>
        """
        proj = FreelasParser.parse_project_block(html_block)
        self.assertIsNotNone(proj)
        self.assertIsNotNone(proj.published_at)
        age_min = (datetime.now() - proj.published_at).total_seconds() / 60.0
        self.assertLess(age_min, 15.0)

        with patch("bot_99freelas.intelligence.gemini.gemini_service.is_configured", return_value=False):
            ev = ProjectFilter().evaluate(proj)
        self.assertTrue(ev.accepted)
        self.assertTrue(any("Recém-publicado" in r for r in ev.reasons))

    def test_telegram_filtros_callbacks_and_blacklist_busca_commands(self):
        db.save_search_config({"max_proposals": 15, "min_budget": 100.0, "blacklist_keywords": ["tcc"], "search_queries": ["python"]})
        with patch.object(self.tg, "send_message_sync", return_value=True), \
             patch.object(self.tg, "answer_callback_query", return_value=True), \
             patch.object(self.tg, "edit_message_text", return_value=True):
            # Aumentar max_proposals em +5
            self.tg.handle_webhook_update({
                "callback_query": {
                    "id": "cq-f1",
                    "data": "flt:max:+5",
                    "message": {"message_id": 88, "chat": {"id": 901857}},
                }
            })
            self.assertEqual(db.get_search_config()["max_proposals"], 20)

            # /blacklist add wordpress
            self.tg.handle_webhook_update({"message": {"chat": {"id": 901857}, "text": "/blacklist add wordpress"}})
            self.assertIn("wordpress", db.get_search_config()["blacklist_keywords"])

            # /busca add n8n
            self.tg.handle_webhook_update({"message": {"chat": {"id": 901857}, "text": "/busca add n8n"}})
            self.assertIn("n8n", db.get_search_config()["search_queries"])

    def test_strip_markdown_exclusive_flag_and_dynamic_daily_limit(self):
        from bot_99freelas.proposals.generator import strip_markdown_for_99freelas

        raw = "### Como farei\n* **Stack:** `Python` e **FastAPI**\n\n```python\nprint(1)\n```"
        cleaned = strip_markdown_for_99freelas(raw)
        self.assertNotIn("**", cleaned)
        self.assertNotIn("###", cleaned)
        self.assertNotIn("```", cleaned)
        self.assertIn("- Stack: Python e FastAPI", cleaned)

        excl_html = (
            'data-id="808888"><img src="flat_project_exclusive.png" alt="Projeto exclusivo">'
            '<h1 class="title"><a href="/project/teste-808888">Bot Exclusivo</a></h1>'
            '<div class="description">Projeto exclusivo para plano Pro.</div>'
        )
        proj = FreelasParser.parse_project_block(excl_html)
        self.assertTrue(proj.is_exclusive)

        db.save_search_config({"max_connections_per_day": 15})
        self.assertEqual(db.get_max_connections_per_day(), 15)


if __name__ == "__main__":
    unittest.main()
