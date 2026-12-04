"""Testes automatizados da Fase 12: Precificação IA, Radar de Follow-up, Assistente de Fechamento e Analytics."""

import json
import tempfile
import threading
import unittest
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from bot_99freelas.chat.monitor import chat_monitor
from bot_99freelas.config import settings
from bot_99freelas.dashboard.analytics import analytics_service
from bot_99freelas.dashboard.templates import DASHBOARD_HTML_TEMPLATE
from bot_99freelas.dashboard.web import DashboardRequestHandler, ResilientDashboardServer
from bot_99freelas.intelligence.gemini import gemini_service
from bot_99freelas.models.project import ClientProfile, Project
from bot_99freelas.notifier.telegram import TelegramNotifier
from bot_99freelas.pricing.calculator import PricingCalculator
from bot_99freelas.storage.db import db


class TestCard121AIPricingAndStrategy(unittest.TestCase):
    def setUp(self):
        self._orig_data = json.loads(json.dumps(db._data))

    def tearDown(self):
        db._data = self._orig_data
        db._save()

    def test_pricing_uses_gemini_hours_and_strategy_modes(self):
        proj = Project(
            id="p-121",
            url="https://www.99freelas.com.br/project/121",
            title="Automação de CRM com Python",
            description="Integrar API do CRM com Google Sheets.",
            category="Web, Mobile e Software",
            client=ClientProfile(name="Marcos"),
        )
        ai_eval = {"estimated_hours": 10.0, "suggested_delivery_days": 4, "complexity": "media"}

        calc = PricingCalculator()
        est_conq = calc.calculate(proj, ai_analysis=ai_eval, strategy="conquista")
        est_eq = calc.calculate(proj, ai_analysis=ai_eval, strategy="equilibrado")
        est_prem = calc.calculate(proj, ai_analysis=ai_eval, strategy="premium")

        self.assertTrue(est_conq.used_ai_estimate)
        self.assertEqual(est_conq.estimated_hours, 10.0)
        self.assertEqual(est_conq.strategy, "conquista")
        self.assertEqual(est_conq.delivery_days, 3)  # conquista encurta de 4 para 3
        self.assertLess(est_conq.suggested_price, est_eq.suggested_price)
        self.assertLess(est_eq.suggested_price, est_prem.suggested_price)
        self.assertEqual(est_prem.discount_applied_percent, 0.0)

    def test_strategy_persists_in_search_config_and_proposal_metadata(self):
        db.save_search_config({"pricing_strategy": "premium", "followup_hours": 36})
        cfg = db.get_search_config()
        self.assertEqual(cfg["pricing_strategy"], "premium")
        self.assertEqual(cfg["followup_hours"], 36)

        prop_id = db.record_proposal(
            "p-121",
            500.0,
            3,
            "Texto proposta",
            status="pending_approval",
            style="perguntas",
            pricing_strategy="premium",
            pricing_rationale="Margem cheia",
        )
        stored = next(p for p in db._data["proposals"] if p["id"] == prop_id)
        self.assertEqual(stored["style"], "perguntas")
        self.assertEqual(stored["pricing_strategy"], "premium")


class TestCard122And123FollowupAndClosingHelper(unittest.TestCase):
    def setUp(self):
        self._orig_data = json.loads(json.dumps(db._data))
        old_ms = int((datetime.now() - timedelta(hours=30)).timestamp() * 1000)
        recent_ms = int((datetime.now() - timedelta(hours=2)).timestamp() * 1000)
        db._data["chat_conversations"] = {
            "555001": {
                "conversation_id": "555001",
                "sender_name": "Fernanda Alves",
                "project_title": "Bot WhatsApp Python",
                "last_text": "Legal, vou analisar sua proposta e te retorno!",
                "sent_by_me": False,
                "timestamp_ms": old_ms,
                "chat_url": "https://www.99freelas.com.br/talk/555001",
            },
            "555002": {
                "conversation_id": "555002",
                "sender_name": "Ricardo",
                "project_title": "Script Excel",
                "last_text": "Beleza, vamos conversar.",
                "sent_by_me": False,
                "timestamp_ms": recent_ms,
                "chat_url": "https://www.99freelas.com.br/talk/555002",
            },
        }
        db._save()

    def tearDown(self):
        db._data = self._orig_data
        db._save()

    def test_stale_followups_detection_generate_send_and_dismiss(self):
        stale = chat_monitor.get_stale_followups(min_hours=24)
        self.assertEqual(len(stale), 1)
        self.assertEqual(stale[0]["conversation_id"], "555001")
        self.assertEqual(stale[0]["priority"], "alta")

        with patch.object(gemini_service, "is_configured", return_value=False):
            ok_g, fu_txt, used_gem = chat_monitor.generate_followup_for_conversation("555001")
            self.assertTrue(ok_g)
            self.assertFalse(used_gem)
            self.assertIn("Fernanda", fu_txt)
            self.assertIn("Bot WhatsApp Python", fu_txt)

        # Enviar follow-up aplica cooldown anti-spam (some da lista de pendentes)
        with patch.object(chat_monitor.client, "send_message", return_value=(True, "Enviado!")):
            ok_s, msg_s = chat_monitor.send_followup("555001")
            self.assertTrue(ok_s)
            self.assertEqual(len(chat_monitor.get_stale_followups(min_hours=24)), 0)

        # Dismiss também remove da fila
        old_ms = int((datetime.now() - timedelta(hours=50)).timestamp() * 1000)
        db._data["chat_conversations"]["555002"]["timestamp_ms"] = old_ms
        self.assertEqual(len(chat_monitor.get_stale_followups(min_hours=24)), 1)
        ok_d, _ = chat_monitor.dismiss_followup("555002")
        self.assertTrue(ok_d)
        self.assertEqual(len(chat_monitor.get_stale_followups(min_hours=24)), 0)

    def test_closing_helper_mini_scope_and_extra_scope(self):
        with patch.object(gemini_service, "is_configured", return_value=False):
            ok1, txt1, _ = chat_monitor.suggest_closing_helper("555001", mode="mini_scope")
            self.assertTrue(ok1)
            self.assertIn("Bot WhatsApp Python", txt1)
            self.assertIn("7 dias de suporte", txt1)

            ok2, txt2, _ = chat_monitor.suggest_closing_helper(
                "555001",
                mode="extra_scope",
                extra_detail="painel administrativo em React",
                extra_price=180.0,
                extra_days=2,
            )
            self.assertTrue(ok2)
            self.assertIn("painel administrativo em React", txt2)
            self.assertIn("180.00", txt2)
            self.assertIn("Etapa 2", txt2)


class TestCard124AnalyticsWebAndTelegram(unittest.TestCase):
    def setUp(self):
        self._orig_data = json.loads(json.dumps(db._data))
        self._orig_auth = settings.AUTH_ENABLED
        settings.AUTH_ENABLED = False

        db._data["projects"] = {
            "p1": {
                "id": "p1",
                "title": "Bot Telegram Python",
                "status": "proposal_sent",
                "proposals_count": 3,
                "matched_tags": ["Python", "Bots"],
            },
            "p2": {
                "id": "p2",
                "title": "Scraping E-commerce",
                "status": "proposal_sent",
                "proposals_count": 12,
                "matched_tags": ["Python", "Web Scraping"],
            },
        }
        db._data["proposals"] = [
            {
                "id": 1,
                "project_id": "p1",
                "price": 180.0,
                "delivery_days": 2,
                "proposal_text": "Prop 1",
                "status": "accepted",
                "style": "perguntas",
                "pricing_strategy": "conquista",
                "initial_proposals_count": 3,
                "created_at": datetime.now().isoformat(),
            },
            {
                "id": 2,
                "project_id": "p2",
                "price": 320.0,
                "delivery_days": 3,
                "proposal_text": "Prop 2",
                "status": "sent",
                "style": "direta",
                "pricing_strategy": "equilibrado",
                "initial_proposals_count": 12,
                "created_at": datetime.now().isoformat(),
            },
        ]
        old_ms = int((datetime.now() - timedelta(hours=30)).timestamp() * 1000)
        db._data["chat_conversations"] = {
            "777001": {
                "conversation_id": "777001",
                "sender_name": "Paulo",
                "project_title": "Bot Telegram Python",
                "last_text": "Pode começar!",
                "sent_by_me": False,
                "timestamp_ms": old_ms,
            },
            "777002": {
                "conversation_id": "777002",
                "sender_name": "Sem Retorno",
                "project_title": "Scraping E-commerce",
                "last_text": "Minha proposta inicial...",
                "sent_by_me": True,
                "timestamp_ms": int((datetime.now() - timedelta(hours=2)).timestamp() * 1000),
            },
        }
        db._data["tracked_my_proposals"] = {
            "p2": {
                "project_id": "p2",
                "project_title": "Scraping E-commerce",
                "status_label": "Aguardando resposta",
                "offer_value": 320.0,
                "messages_count": 1,  # 1 = apenas a proposta inicial do freelancer (não conta como resposta)
            }
        }
        db._save()

        self.server = ResilientDashboardServer(("127.0.0.1", 0), DashboardRequestHandler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

        self._tmpdir = tempfile.TemporaryDirectory()
        self.tg = TelegramNotifier(config_path=Path(self._tmpdir.name) / "tg.json")
        self.tg.save_config({"enabled": True, "bot_token": "123:ABC", "chat_id": "901857"})

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self._tmpdir.cleanup()
        settings.AUTH_ENABLED = self._orig_auth
        db._data = self._orig_data
        db._save()

    def _req(self, method: str, path: str, payload=None):
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=data,
            headers={"Content-Type": "application/json"} if data else {},
            method=method,
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def test_analytics_report_and_web_endpoints(self):
        for marker in (
            "tab-analytics",
            "followup-radar-panel",
            "btn-chat-miniscope",
            "btn-chat-extrascope",
            "strat-btn-conquista",
            "runConversionDiagnosis",
        ):
            self.assertIn(marker, DASHBOARD_HTML_TEMPLATE)

        st, rep = self._req("GET", "/api/analytics/conversion")
        self.assertEqual(st, 200)
        self.assertEqual(rep["funnel"]["proposals_sent"], 2)
        self.assertEqual(rep["funnel"]["proposals_replied"], 1)
        self.assertEqual(rep["funnel"]["proposals_accepted"], 1)
        self.assertEqual(rep["funnel"]["reply_rate"], 50.0)
        self.assertEqual(rep["funnel"]["total_revenue"], 180.0)

        with patch.object(gemini_service, "is_configured", return_value=False):
            st_d, diag = self._req("POST", "/api/analytics/diagnose", {})
            self.assertEqual(st_d, 200)
            self.assertTrue(diag["success"])
            self.assertIn("50.0%", diag["diagnosis"])

            st_s, strat = self._req("POST", "/api/pricing/strategy", {"strategy": "equilibrado"})
            self.assertEqual(st_s, 200)
            self.assertEqual(strat["pricing_strategy"], "equilibrado")

            st_fu, fu_data = self._req("GET", "/api/followups")
            self.assertEqual(st_fu, 200)
            self.assertEqual(len(fu_data["items"]), 1)

            st_ch, ch_data = self._req("POST", "/api/chat/closing-helper", {
                "conversation_id": "777001",
                "mode": "mini_scope",
            })
            self.assertEqual(st_ch, 200)
            self.assertTrue(ch_data["success"])

    def test_telegram_phase12_commands_and_callbacks(self):
        with patch.object(self.tg, "send_message_sync", return_value=True), \
             patch.object(self.tg, "edit_message_text", return_value=True), \
             patch.object(self.tg, "answer_callback_query", return_value=True), \
             patch.object(gemini_service, "is_configured", return_value=False):
            r1 = self.tg.handle_webhook_update({"message": {"chat": {"id": 901857}, "text": "/estrategia"}})
            self.assertEqual(r1["command"], "estrategia")

            r2 = self.tg.handle_webhook_update({
                "callback_query": {
                    "id": "cq_st",
                    "data": "strat:premium",
                    "message": {"chat": {"id": 901857}, "message_id": 1},
                }
            })
            self.assertEqual(r2["pricing_strategy"], "premium")

            r3 = self.tg.handle_webhook_update({"message": {"chat": {"id": 901857}, "text": "/followup"}})
            self.assertEqual(r3["command"], "followup")

            r4 = self.tg.handle_webhook_update({"message": {"chat": {"id": 901857}, "text": "/conversao"}})
            self.assertEqual(r4["command"], "conversao")

            r5 = self.tg.handle_webhook_update({
                "callback_query": {
                    "id": "cq_cc",
                    "data": "chat_close:777001:mini_scope:0",
                    "message": {"chat": {"id": 901857}, "message_id": 2},
                }
            })
            self.assertTrue(r5["ok"])
            self.assertEqual(r5["mode"], "mini_scope")


if __name__ == "__main__":
    unittest.main()
