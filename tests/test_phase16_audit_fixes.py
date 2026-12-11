"""Testes automatizados da Fase 16: Auditoria Geral, Blindagem de Segurança & Correções de Fluxo."""

import asyncio
import json
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch, MagicMock

from bot_99freelas.config import settings
from bot_99freelas.storage.db import db, Database
from bot_99freelas.models.project import Project, ClientProfile
from bot_99freelas.filters.relevance import ProjectFilter
from bot_99freelas.intelligence.gemini import GeminiService, gemini_service
from bot_99freelas.proposals.generator import ProposalGenerator, check_proposal_consistency
from bot_99freelas.chat.models import ChatMessage, MessageIntent, IntentAnalysis
from bot_99freelas.chat.responder import ChatResponder
from bot_99freelas.chat.monitor import chat_monitor
from bot_99freelas.crawler.parser import FreelasParser
from bot_99freelas.crawler.monitor import FreelasMonitor
from bot_99freelas.crawler.controller import MonitorController
from bot_99freelas.crawler.submitter import SubmissionResult
from bot_99freelas.dashboard.auth import (
    extract_client_ip,
    is_https_request,
    generate_session_token,
    SESSION_COOKIE_NAME,
)
from bot_99freelas.dashboard.web import DashboardRequestHandler, ResilientDashboardServer
from bot_99freelas.notifier.telegram import TelegramNotifier, telegram_notifier
from bot_99freelas.notifier.whatsapp import whatsapp_service


class TestCard161WebhookSecurityAndAuth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._orig_user = settings.ADMIN_USERNAME
        cls._orig_pass = settings.ADMIN_PASSWORD
        cls._orig_auth = settings.AUTH_ENABLED
        settings.ADMIN_USERNAME = "admin"
        settings.ADMIN_PASSWORD = "StrongPassword16!"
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

    def tearDown(self):
        db._data = self._orig_data
        db._save()
        settings.WHATSAPP_WEBHOOK_SECRET = ""
        whatsapp_service._load_config()

    def test_extract_client_ip_and_https_detection(self):
        self.assertEqual(
            extract_client_ip({"CF-Connecting-IP": "203.0.113.5", "X-Forwarded-For": "10.0.0.1"}, "127.0.0.1"),
            "203.0.113.5",
        )
        self.assertEqual(
            extract_client_ip({"X-Forwarded-For": "198.51.100.2, 10.0.0.1"}, "127.0.0.1"),
            "198.51.100.2",
        )
        self.assertEqual(extract_client_ip({}, "127.0.0.1"), "127.0.0.1")
        self.assertTrue(is_https_request({"X-Forwarded-Proto": "https"}))
        self.assertFalse(is_https_request({"X-Forwarded-Proto": "http"}))

    def test_whatsapp_webhook_enforces_secret_and_authorized_sender(self):
        settings.WHATSAPP_WEBHOOK_SECRET = "super-wa-secret-16"
        whatsapp_service.save_config({"phone": "5511988887777", "api_key": "my_secret_wa_key_999"})

        url = f"http://127.0.0.1:{self.port}/api/webhook/whatsapp"
        payload = json.dumps({"phone": "5511988887777", "text": "STATUS"}).encode("utf-8")

        # 1. Sem secret -> 403
        req_no_secret = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req_no_secret, timeout=5)
        self.assertEqual(ctx.exception.code, 403)

        # 2. Com secret válido, mas remetente invasor -> 403
        bad_sender = json.dumps({"phone": "5521911112222", "text": "SIM 1"}).encode("utf-8")
        req_bad_sender = urllib.request.Request(
            url,
            data=bad_sender,
            headers={"Content-Type": "application/json", "X-Webhook-Secret": "super-wa-secret-16"},
        )
        with self.assertRaises(urllib.error.HTTPError) as ctx2:
            urllib.request.urlopen(req_bad_sender, timeout=5)
        self.assertEqual(ctx2.exception.code, 403)

        # 3. Com secret válido e remetente autorizado -> 200
        req_ok = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json", "X-Webhook-Secret": "super-wa-secret-16"},
        )
        with urllib.request.urlopen(req_ok, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            body = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(body["success"])

        # 4. GET /api/whatsapp/config mascara api_key
        req_cfg = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/whatsapp/config",
            headers={"Cookie": f"{SESSION_COOKIE_NAME}={self.token}"},
        )
        with urllib.request.urlopen(req_cfg, timeout=5) as resp_cfg:
            cfg = json.loads(resp_cfg.read().decode("utf-8"))
            self.assertNotIn("api_key", cfg)
            self.assertTrue(cfg["has_api_key"])
            self.assertTrue(cfg["api_key_masked"].startswith("•••"))

    def test_telegram_webhook_enforces_secret_token(self):
        with tempfile.TemporaryDirectory() as tmp:
            orig_path = telegram_notifier._config_path
            telegram_notifier._config_path = Path(tmp) / "tg_sec.json"
            try:
                telegram_notifier.save_config({
                    "enabled": True,
                    "bot_token": "123:TEST",
                    "chat_id": "555",
                    "webhook_secret": "tg-secret-token-16",
                })
                url = f"http://127.0.0.1:{self.port}/api/webhook/telegram"
                body = json.dumps({"message": {"chat": {"id": 555}, "text": "/status"}}).encode("utf-8")

                # Sem header X-Telegram-Bot-Api-Secret-Token -> 403
                req_bad = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(req_bad, timeout=5)
                self.assertEqual(ctx.exception.code, 403)

                # Com header válido -> 200
                with patch.object(telegram_notifier, "handle_webhook_update", return_value={"ok": True}):
                    req_ok = urllib.request.Request(
                        url,
                        data=body,
                        headers={
                            "Content-Type": "application/json",
                            "X-Telegram-Bot-Api-Secret-Token": "tg-secret-token-16",
                        },
                    )
                    with urllib.request.urlopen(req_ok, timeout=5) as resp:
                        self.assertEqual(resp.status, 200)
            finally:
                telegram_notifier._config_path = orig_path


class TestCard162DatabaseLockingAndModePersistence(unittest.TestCase):
    def setUp(self):
        self._orig_data = json.loads(json.dumps(db._data))
        self._orig_dry = settings.PROPOSAL_DRY_RUN

    def tearDown(self):
        db._data = self._orig_data
        db._save()
        settings.PROPOSAL_DRY_RUN = self._orig_dry

    def test_concurrent_approve_proposal_prevents_double_submission(self):
        db._data["projects"] = {
            "p162": {
                "id": "p162",
                "url": "https://www.99freelas.com.br/project/test-162",
                "title": "Projeto Concorrente",
                "description": "Descrição completa do projeto",
                "client_name": "Bruno",
                "client_last_seen": "Online agora",
                "proposals_count": 2,
                "status": "approved",
            }
        }
        db._data["proposals"] = []
        db._data["daily_connections"] = {}
        db.save_search_config({"max_connections_per_day": 5})
        prop_id = db.record_proposal("p162", 300.0, 2, "Texto completo de proposta.", status="pending_approval")

        submit_calls = 0
        submit_lock = threading.Lock()

        def slow_submit(proj, prop, increment_connection=False):
            nonlocal submit_calls
            with submit_lock:
                submit_calls += 1
            time.sleep(0.15)
            return SubmissionResult(success=True, simulated=True, message="OK", response_code=200)

        results = []
        with patch("bot_99freelas.crawler.submitter.proposal_submitter.submit", side_effect=slow_submit):
            t1 = threading.Thread(target=lambda: results.append(db.approve_proposal(prop_id)))
            t2 = threading.Thread(target=lambda: results.append(db.approve_proposal(prop_id)))
            t1.start()
            t2.start()
            t1.join()
            t2.join()

        self.assertEqual(submit_calls, 1)
        self.assertEqual(sum(1 for ok, _ in results if ok), 1)
        self.assertEqual(sum(1 for ok, _ in results if not ok), 1)
        self.assertEqual(db.get_today_connections_used(), 1)

    def test_approve_proposal_rolls_back_status_on_submit_failure(self):
        db._data["projects"] = {"p163": {"id": "p163", "title": "Teste Rollback", "status": "approved"}}
        db._data["proposals"] = []
        db._data["daily_connections"] = {}
        prop_id = db.record_proposal("p163", 250.0, 2, "Texto teste.", status="pending_approval")

        fail_res = SubmissionResult(success=False, simulated=False, message="Sessão expirada", response_code=401)
        with patch("bot_99freelas.crawler.submitter.proposal_submitter.submit", return_value=fail_res):
            ok, msg = db.approve_proposal(prop_id)
        self.assertFalse(ok)
        self.assertIn("Sessão expirada", msg)
        pending = db.get_pending_proposals()
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0]["status"], "pending_approval")

    def test_dry_run_mode_persists_in_db_and_build_project_preserves_last_seen(self):
        db.set_proposal_dry_run(False)
        self.assertFalse(settings.PROPOSAL_DRY_RUN)
        self.assertFalse(db._data["search_config"]["proposal_dry_run"])
        # save_search_config não deve apagar proposal_dry_run salvo
        db.save_search_config({"max_proposals": 12})
        self.assertFalse(db._data["search_config"]["proposal_dry_run"])

        proj = db.build_project_from_dict({
            "id": "999",
            "title": "API Python",
            "client_name": "Carla",
            "client_last_seen": "há 10 minutos",
        })
        self.assertEqual(proj.client.last_seen, "há 10 minutos")


class TestCard163AIFilterGeminiAndProposals(unittest.TestCase):
    def test_filter_evaluate_with_use_ai_false_never_calls_gemini(self):
        pf = ProjectFilter(min_budget=100.0)
        proj = Project(
            id="p-noai",
            url="https://www.99freelas.com.br/project/api-python-99",
            title="Automação e API em Python",
            description="Criar script Python com FastAPI para integrar planilhas e webhook.",
            category="Web, Mobile e Software",
            proposals_count=2,
            budget_min=300.0,
            budget_max=500.0,
        )
        with patch.object(gemini_service, "is_configured", return_value=True), \
             patch.object(gemini_service, "evaluate_project") as mock_eval:
            res = pf.evaluate(proj, force_ai=False, use_ai=False)
        self.assertTrue(res.accepted)
        mock_eval.assert_not_called()

    def test_gemini_init_respects_persisted_model_and_heals_deprecated_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_file = Path(tmp) / "gemini_config.json"
            cfg_file.write_text(json.dumps({"api_key": "k-persisted", "model": "gemini-2.5-flash", "api_version": "v1beta"}), encoding="utf-8")
            with patch("bot_99freelas.intelligence.gemini.CONFIG_AI_FILE", cfg_file), \
                 patch.dict("os.environ", {"GEMINI_MODEL": "gemini-3.5-flash-lite"}, clear=False):
                svc = GeminiService()
                self.assertEqual(svc.model, "gemini-2.5-flash")

            # Sem arquivo e com modelo depreciado -> auto-corrige para gemini-2.5-flash-lite
            missing_file = Path(tmp) / "missing.json"
            with patch("bot_99freelas.intelligence.gemini.CONFIG_AI_FILE", missing_file), \
                 patch.dict("os.environ", {"GEMINI_MODEL": "gemini-3.5-flash-lite"}, clear=False):
                svc2 = GeminiService(api_key="k-test")
                self.assertEqual(svc2.model, "gemini-2.5-flash-lite")

    def test_proposal_fallback_has_no_brl_currency_and_passes_consistency(self):
        gen = ProposalGenerator(use_ai=False)
        proj = Project(
            id="p-cons",
            url="https://www.99freelas.com.br/project/bot-163",
            title="Bot Telegram Python",
            description="Criar bot em Python para notificações de vendas.",
            category="Web, Mobile e Software",
            budget_min=200.0,
            budget_max=400.0,
            client=ClientProfile(name="Rafael"),
        )
        prop = gen.generate(proj)
        self.assertNotIn("R$", prop.text)
        ok, issue = check_proposal_consistency(prop.text, prop.delivery_days)
        self.assertTrue(ok, f"Fallback inconsistente: {issue}")


class TestCard164And165ChatParserAndMonitor(unittest.TestCase):
    def setUp(self):
        self._orig_data = json.loads(json.dumps(db._data))
        self._orig_dry = settings.PROPOSAL_DRY_RUN

    def tearDown(self):
        db._data = self._orig_data
        db._save()
        settings.PROPOSAL_DRY_RUN = self._orig_dry

    def test_chat_responder_has_no_markdown_and_monitor_uses_real_price_without_double_gemini(self):
        db._data["projects"] = {"p-chat": {"id": "p-chat", "title": "API FastAPI"}}
        db._data["proposals"] = [{"id": 1, "project_id": "p-chat", "price": 520.0, "delivery_days": 3, "status": "sent"}]
        db._data["chat_conversations"] = {
            "88801": {"conversation_id": "88801", "project_title": "API FastAPI", "sender_name": "Marcos"}
        }
        msg = ChatMessage(
            id="m164",
            project_id="88801",
            conversation_id="88801",
            project_title="API FastAPI",
            sender_name="Marcos",
            text="Consegue um desconto no valor?",
        )
        with patch.object(gemini_service, "is_configured", return_value=True), \
             patch.object(gemini_service, "answer_client_message", return_value=None) as mock_ai:
            reply, used_gem = chat_monitor._generate_smart_reply(msg)
        # Deve chamar Gemini apenas UMA vez (não duas!)
        self.assertEqual(mock_ai.call_count, 1)
        self.assertFalse(used_gem)
        self.assertIn("520.00", reply)
        self.assertNotIn("**", reply)

        # Closing fallback também sem ** Markdown
        closing_reply = ChatResponder().generate_reply(
            IntentAnalysis(intent=MessageIntent.CLOSING, confidence=0.95),
            msg,
            use_ai=False,
        )
        self.assertNotIn("**", closing_reply)

    def test_chat_dry_run_send_does_not_overwrite_real_state(self):
        settings.PROPOSAL_DRY_RUN = True
        db._data["chat_conversations"] = {
            "88802": {
                "conversation_id": "88802",
                "sender_name": "Ana",
                "project_title": "Scraper Python",
                "last_text": "Qual o prazo?",
                "suggested_reply": "Consigo em 2 dias úteis!",
                "sent_by_me": False,
                "followup_count": 0,
            }
        }
        ok, msg = chat_monitor.send_reply_to_freelas("Consigo em 2 dias úteis!", conversation_id="88802")
        self.assertTrue(ok)
        self.assertIn("[DRY-RUN]", msg)
        conv = db._data["chat_conversations"]["88802"]
        self.assertFalse(conv["sent_by_me"])
        self.assertEqual(conv["suggested_reply"], "Consigo em 2 dias úteis!")

    def test_parser_enrich_propagates_client_name_published_at_and_exclusive(self):
        html_detail = """
        <html><body>
          <h1>Sistema Python</h1>
          <span class="info-usuario-nome">Fernanda Lima</span>
          <span class="datetime" cp-datetime="1796268000000">há 5 min</span>
          <span class="flat_project_exclusive">Projeto exclusivo</span>
          <div class="formatted-text">Descrição muito detalhada do projeto em Python com FastAPI e Playwright.</div>
        </body></html>
        """
        proj = Project(
            id="555",
            url="https://www.99freelas.com.br/project/sistema-python-555",
            title="Sistema Python",
            description="Resumo curto",
            category="Web, Mobile e Software",
            client=ClientProfile(name="Cliente"),
        )
        mock_resp = MagicMock()
        mock_resp.read.return_value = html_detail.encode("utf-8")
        mock_resp.__enter__.return_value = mock_resp
        with patch("urllib.request.urlopen", return_value=mock_resp):
            enriched, _ = FreelasParser.fetch_and_enrich_project(proj)
        self.assertEqual(enriched.client.name, "Fernanda Lima")
        self.assertIsNotNone(enriched.published_at)
        self.assertTrue(enriched.is_exclusive)

    def test_monitor_queues_draft_even_when_daily_quota_full_and_blocks_auto_submit(self):
        db._data["projects"] = {}
        db._data["proposals"] = []
        db._data["daily_connections"] = {}
        db.save_search_config({"max_connections_per_day": 1, "auto_submit_enabled": True, "auto_submit_min_score": 80.0})
        db.increment_today_connections()  # Cota cheia (1/1)

        proj = Project(
            id="p-quota",
            url="https://www.99freelas.com.br/project/bot-python-165",
            title="Bot Python FastAPI",
            description="Automação completa com FastAPI e Playwright para coleta diária.",
            category="Web, Mobile e Software",
            proposals_count=1,
            budget_min=400.0,
            budget_max=600.0,
            client=ClientProfile(name="João"),
        )
        mon = FreelasMonitor()
        eval_res = ProjectFilter(min_budget=100.0).evaluate(proj, use_ai=False)
        eval_res.ai_analysis = {"score": 95.0, "accepted": True, "technical_angle": "FastAPI modular"}
        eval_res.score = 95.0

        with patch("bot_99freelas.crawler.monitor.telegram_notifier.send_proposal_alert", return_value=True), \
             patch("bot_99freelas.notifier.whatsapp.whatsapp_service.send_proposal_alert", return_value=True):
            asyncio.run(mon.prepare_and_dispatch_proposal(proj, eval_res))

        # Deve existir na fila pendente (não perdido!), e NÃO deve ter sido auto-enviado
        pending = db.get_pending_proposals()
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0]["project_id"], "p-quota")

    def test_manual_scan_does_not_reset_loop_next_scan_timestamp(self):
        ctrl = MonitorController()
        ctrl.record_scan_event(summary={"total_found": 5}, from_loop=True)
        loop_next = ctrl._next_scan_ts
        time.sleep(0.05)
        ctrl.record_scan_event(summary={"total_found": 3}, from_loop=False)
        self.assertEqual(ctrl._next_scan_ts, loop_next)

    def test_github_actions_workflow_template_exists(self):
        wf = Path(__file__).resolve().parent.parent / "deploy" / "github-deploy-vps.yml"
        self.assertTrue(wf.exists(), "Template de workflow deploy/github-deploy-vps.yml deve existir.")


if __name__ == "__main__":
    unittest.main()
