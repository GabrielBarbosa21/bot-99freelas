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

    def test_cloud_sync_pull_large_file_via_git_blob_and_anti_wipe_guard(self):
        sync = CloudStateSync(debounce_seconds=0.1)
        remote_state = {
            "projects": {"1001": {"id": "1001", "title": "Projeto >1MB"}},
            "proposals": [{"id": 1, "project_id": "1001", "status": "sent"}],
            "daily_connections": {"2026-12-04": 13},
            "search_config": {"max_connections_per_day": 20},
        }
        b64_blob = base64.b64encode(json.dumps(remote_state).encode("utf-8")).decode("ascii")

        def fake_urlopen(req, timeout=15):
            url = req.full_url if hasattr(req, "full_url") else str(req)

            class FakeResp:
                def __init__(self, payload):
                    self._payload = payload
                def __enter__(self): return self
                def __exit__(self, *a): return False
                def read(self):
                    return json.dumps(self._payload).encode("utf-8")

            if "/contents/bot_data.json" in url:
                # Simula resposta real da GitHub Contents API para arquivo > 1 MB
                return FakeResp({
                    "sha": "blobsha999",
                    "size": 1150000,
                    "encoding": "none",
                    "content": "",
                    "download_url": "https://raw.githubusercontent.com/test/bot_data.json",
                })
            if "/git/blobs/blobsha999" in url:
                return FakeResp({"sha": "blobsha999", "encoding": "base64", "content": b64_blob})
            raise AssertionError(f"URL inesperada: {url}")

        with patch.dict(os.environ, {
            "CLOUD_SYNC_ENABLED": "true",
            "CLOUD_SYNC_REPO": "GabrielBarbosa21/bot-99freelas-state",
            "CLOUD_SYNC_GIST_ID": "",
            "GITHUB_TOKEN": "ghp_test",
        }), patch("urllib.request.urlopen", side_effect=fake_urlopen):
            pulled = sync.pull()
            self.assertIsNotNone(pulled)
            self.assertEqual(pulled["search_config"]["max_connections_per_day"], 20)
            self.assertIn("1001", pulled["projects"])

            # Proteção anti-wipe: push com estado vazio deve ser bloqueado
            empty_payload = {"projects": {}, "proposals": [], "daily_connections": {}, "tasks": []}
            self.assertFalse(sync.push_now(empty_payload))
            self.assertIn("anti-wipe", sync.last_error)

    def test_cloudflare_403_not_treated_as_expired_session_and_trips_monitor_breaker(self):
        import asyncio
        import io
        import urllib.error
        from email.message import Message
        from bot_99freelas.crawler.session import FreelasSession
        from bot_99freelas.crawler.monitor import FreelasMonitor

        with tempfile.TemporaryDirectory() as tmp:
            sess = FreelasSession(cookies_path=Path(tmp) / "cookies.json")
            sess.save_cookies({"JSESSIONID": "abc", "kmlicn": "xyz"})

            hdrs = Message()
            hdrs["Server"] = "cloudflare"
            hdrs["CF-Ray"] = "test-ray-GRU"
            cf_err = urllib.error.HTTPError(
                url="https://www.99freelas.com.br/dashboard",
                code=403,
                msg="Forbidden",
                hdrs=hdrs,
                fp=io.BytesIO(b"<html>Just a moment... Cloudflare</html>"),
            )
            with patch("urllib.request.urlopen", side_effect=cf_err):
                health = sess.verify_session_health(live_check=True, force=True)
                self.assertTrue(health["valid"])
                self.assertTrue(health.get("waf_blocked"))
                self.assertFalse(health["live_verified"])

            # HTTP 401 continua marcando sessão como inválida
            err_401 = urllib.error.HTTPError(
                url="https://www.99freelas.com.br/dashboard",
                code=401,
                msg="Unauthorized",
                hdrs=Message(),
                fp=io.BytesIO(b"Unauthorized"),
            )
            with patch("urllib.request.urlopen", side_effect=err_401):
                health_401 = sess.verify_session_health(live_check=True, force=True)
                self.assertFalse(health_401["valid"])

            # Monitor não faz 3 retentativas em 403 e ativa circuit breaker após 2 hits
            mon = FreelasMonitor()
            calls = {"n": 0}

            def raise_403(*args, **kwargs):
                calls["n"] += 1
                raise urllib.error.HTTPError(
                    url="https://www.99freelas.com.br/projects",
                    code=403,
                    msg="Forbidden",
                    hdrs=hdrs,
                    fp=io.BytesIO(b"Forbidden"),
                )

            with patch("urllib.request.urlopen", side_effect=raise_403):
                projs = asyncio.run(mon.fetch_latest_projects(targets_override=[
                    ("t1", "https://www.99freelas.com.br/projects?q=a"),
                    ("t2", "https://www.99freelas.com.br/projects?q=b"),
                    ("t3", "https://www.99freelas.com.br/projects?q=c"),
                    ("t4", "https://www.99freelas.com.br/projects?q=d"),
                    ("t5", "https://www.99freelas.com.br/projects?q=e"),
                ]))
            self.assertEqual(projs, [])
            # No máximo 2-3 chamadas (sem 3x retry em todas as 5 URLs = 15 chamadas)
            self.assertLessEqual(calls["n"], 3)
            self.assertGreaterEqual(mon._scan_waf_hits, 2)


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
             patch("bot_99freelas.notifier.telegram.TelegramNotifier.enabled", new_callable=lambda: property(lambda self: True)), \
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

    def test_whole_word_tags_spam_block_gemini_cap_and_auto_submit_90(self):
        import asyncio
        import urllib.error
        from bot_99freelas.config import settings
        from bot_99freelas.crawler.monitor import FreelasMonitor
        from bot_99freelas.intelligence.gemini import GeminiService

        pf = ProjectFilter()

        # 1. Palavra "ia" não deve dar falso positivo em "cria"/"diário"/"residencial"
        p_false = Project(
            id="90001",
            url="https://www.99freelas.com.br/project/p-90001",
            title="Prontuário diário residencial",
            description="Precisaria de uma planilha simples para controle diário.",
            category="Web, Mobile e Software",
            proposals_count=1,
            client=ClientProfile(name="João"),
        )
        with patch("bot_99freelas.intelligence.gemini.gemini_service.is_configured", return_value=False):
            ev_false = pf.evaluate(p_false)
        self.assertNotIn("Ia", ev_false.matched_tags)

        # 2. Projetos irregulares bloqueados imediatamente
        for bad_title in ("TIRA CONTA GOOGLE, CRIA FERRAMENTA", "Software de injeção na memória de jogos"):
            p_bad = Project(
                id="90002",
                url="https://www.99freelas.com.br/project/bad-90002",
                title=bad_title,
                description="Preciso urgente",
                category="Web, Mobile e Software",
                proposals_count=0,
                client=ClientProfile(name="X"),
            )
            ev_bad = pf.evaluate(p_bad)
            self.assertFalse(ev_bad.accepted)
            self.assertEqual(ev_bad.score, 0.0)

        # 3. Se Gemini está configurado mas falha (503), score fica limitado a <= 84 (nunca auto-envia >=90!)
        p_good = Project(
            id="90003",
            url="https://www.99freelas.com.br/project/python-bot-90003",
            title="Bot Python Automação API",
            description="Preciso de um script Python com FastAPI e automação urgente em 2 dias.",
            category="Web, Mobile e Software",
            proposals_count=1,
            budget_min=500.0,
            budget_max=800.0,
            client=ClientProfile(name="Ana"),
        )
        with patch("bot_99freelas.intelligence.gemini.gemini_service.is_configured", return_value=True), \
             patch("bot_99freelas.intelligence.gemini.gemini_service.evaluate_project", return_value=None), \
             patch("bot_99freelas.intelligence.gemini.gemini_service.last_error", "Erro HTTP 503"):
            ev_cap = pf.evaluate(p_good)
        self.assertLessEqual(ev_cap.score, 84.0)

        # 4. Gemini fallback em HTTP 503 tenta próximo modelo em vez de desistir
        gs = GeminiService(api_key="fake-key", model="gemini-3.5-flash-lite")
        call_urls = []

        class _FakeResp:
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False
            def read(self):
                return json.dumps({"candidates": [{"content": {"parts": [{"text": "OK_FALLBACK"}]}}]}).encode("utf-8")

        def fake_urlopen(req, timeout=20):
            call_urls.append(req.full_url)
            if len(call_urls) == 1:
                raise urllib.error.HTTPError(req.full_url, 503, "Service Unavailable", {}, None)
            return _FakeResp()

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            out = gs.call_gemini("teste")
        self.assertEqual(out, "OK_FALLBACK")
        self.assertEqual(len(call_urls), 2)

        # 5. Auto-Envio >= 90% envia direto e manda APENAS confirmação no Telegram
        db._data["projects"] = {}
        db._data["proposals"] = []
        db._data["daily_connections"] = {}
        db.save_search_config({"auto_submit_enabled": True, "auto_submit_min_score": 90.0, "max_connections_per_day": 10})
        orig_dry = settings.PROPOSAL_DRY_RUN
        settings.PROPOSAL_DRY_RUN = True
        try:
            mon = FreelasMonitor()
            confirm_calls = []
            alert_calls = []

            async def fake_confirm(*a, **kw):
                confirm_calls.append((a, kw))
                return True

            async def fake_alert(*a, **kw):
                alert_calls.append((a, kw))
                return True

            fake_ai_prop = (
                "Oi Ana, tudo bem? Vi que você precisa de um script Python com FastAPI e automação urgente em 2 dias.\n\n"
                "Consigo estruturar a API e a rotina de automação com testes e logs claros, entregando em 2 dias úteis com 7 dias de suporte.\n\n"
                "Posso te mandar um esboço rápido do fluxo ainda hoje — você já tem o ambiente ou prefere alinhar os acessos aqui?"
            )
            with patch("bot_99freelas.intelligence.gemini.gemini_service.is_configured", return_value=True), \
                 patch("bot_99freelas.intelligence.gemini.gemini_service.evaluate_project", return_value={"score": 96, "accepted": True, "reason": "Excelente fit Python"}), \
                 patch("bot_99freelas.intelligence.gemini.gemini_service.generate_proposal", return_value=fake_ai_prop), \
                 patch("bot_99freelas.crawler.parser.FreelasParser.fetch_and_enrich_project", return_value=(p_good, {})), \
                 patch("bot_99freelas.crawler.monitor.telegram_notifier.send_auto_submitted_confirmation", side_effect=fake_confirm), \
                 patch("bot_99freelas.crawler.monitor.telegram_notifier.send_proposal_alert", side_effect=fake_alert):
                asyncio.run(mon.process_project(p_good))

            self.assertEqual(len(confirm_calls), 1)
            self.assertEqual(len(alert_calls), 0)
            self.assertEqual(len(db.get_pending_proposals()), 0)
            self.assertEqual(db._data["proposals"][-1]["status"], "sent")
            self.assertTrue(db._data["proposals"][-1]["auto_submitted"])
            self.assertEqual(db.get_project("90003")["status"], "proposal_sent")
        finally:
            settings.PROPOSAL_DRY_RUN = orig_dry

        # 6. Botões Telegram auto:on / auto:off
        with patch.object(self.tg, "answer_callback_query", return_value=True), \
             patch.object(self.tg, "edit_message_text", return_value=True):
            r_off = self.tg.handle_webhook_update({
                "callback_query": {"id": "cq-a1", "data": "auto:off", "message": {"message_id": 91, "chat": {"id": 901857}}}
            })
            self.assertFalse(r_off["auto_submit_enabled"])
            self.assertFalse(db.get_auto_submit_config()["enabled"])

            r_on = self.tg.handle_webhook_update({
                "callback_query": {"id": "cq-a2", "data": "auto:on", "message": {"message_id": 91, "chat": {"id": 901857}}}
            })
            self.assertTrue(r_on["auto_submit_enabled"])
            self.assertTrue(db.get_auto_submit_config()["enabled"])


if __name__ == "__main__":
    unittest.main()
