"""Testes automatizados da Fase 13: Blindagem Gemini, Trava de Qualidade Auto-Envio, Follow-up Proativo e WhatsApp."""

import asyncio
import json
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

from bot_99freelas.config import settings
from bot_99freelas.models.project import Project, ClientProfile
from bot_99freelas.intelligence.gemini import GeminiService
from bot_99freelas.proposals.generator import ProposalGenerator, is_proposal_text_complete
from bot_99freelas.crawler.monitor import FreelasMonitor
from bot_99freelas.chat.monitor import chat_monitor
from bot_99freelas.notifier.whatsapp import WhatsAppNotifier
from bot_99freelas.storage.db import db


class TestPhase13ConversionBoost(unittest.TestCase):
    def setUp(self):
        self._orig_data = json.loads(json.dumps(db._data))

    def tearDown(self):
        db._data = self._orig_data
        db._save()

    def test_proposal_completeness_rejects_truncated_and_placeholders(self):
        self.assertFalse(is_proposal_text_complete("Olá! Vi sua demanda e posso"))
        self.assertFalse(
            is_proposal_text_complete(
                "Olá, tudo bem? Vi que você já deu o pontapé inicial usando ferramentas de IA no GitHub. "
                "Eu sou o Gabriel Barbosa, desenvolvedor full-stack. O meu trabalho ex"
            )
        )
        self.assertFalse(
            is_proposal_text_complete(
                "Olá [Nome], tudo bem? Consigo desenvolver a automação em Python com testes completos em 2 dias úteis por R$ 300,00. Posso começar hoje?"
            )
        )
        self.assertTrue(
            is_proposal_text_complete(
                "Oi Carlos, tudo bem? Vi que você precisa automatizar o envio de relatórios em Python com FastAPI e integração de planilhas.\n\n"
                "Consigo entregar em 2 dias úteis por R$ 320,00 já com 7 dias de suporte. Você já tem o modelo da planilha pronto?"
            )
        )

    def test_gemini_retries_when_max_tokens_truncates_and_skips_thought_parts(self):
        gs = GeminiService(api_key="fake-key", model="gemini-3.5-flash-lite")
        calls = {"n": 0}

        class _Resp:
            def __init__(self, payload):
                self._payload = payload
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return json.dumps(self._payload).encode("utf-8")

        def fake_urlopen(req, timeout=20):
            calls["n"] += 1
            body = json.loads(req.data.decode("utf-8"))
            self.assertGreaterEqual(body["generationConfig"]["maxOutputTokens"], 4096)
            if calls["n"] == 1:
                return _Resp({
                    "candidates": [{
                        "finishReason": "MAX_TOKENS",
                        "content": {"parts": [{"text": "Texto cortado no me"}]},
                    }]
                })
            return _Resp({
                "candidates": [{
                    "finishReason": "STOP",
                    "content": {
                        "parts": [
                            {"thought": True, "text": "pensamento interno que nao deve vazar"},
                            {"text": "Proposta completa e natural finalizada corretamente."},
                        ]
                    },
                }]
            })

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            out = gs.call_gemini("Escreva uma proposta")
        self.assertEqual(out, "Proposta completa e natural finalizada corretamente.")
        self.assertEqual(calls["n"], 2)

    def test_auto_submit_quality_gate_blocks_fallback_template(self):
        db._data["projects"] = {}
        db._data["proposals"] = []
        db._data["daily_connections"] = {}
        db.save_search_config({"auto_submit_enabled": True, "auto_submit_min_score": 90.0, "max_connections_per_day": 10})

        p = Project(
            id="93001",
            url="https://www.99freelas.com.br/project/bot-python-93001",
            title="Automação Python com API",
            description="Preciso de uma automação em Python com FastAPI urgente.",
            category="Web, Mobile e Software",
            proposals_count=1,
            budget_min=400.0,
            budget_max=600.0,
            client=ClientProfile(name="Lucas"),
        )

        orig_dry = settings.PROPOSAL_DRY_RUN
        settings.PROPOSAL_DRY_RUN = True
        try:
            mon = FreelasMonitor()
            confirm_calls = []
            alert_calls = []

            async def fake_confirm(*a, **kw):
                confirm_calls.append(a)
                return True

            async def fake_alert(*a, **kw):
                alert_calls.append(a)
                return True

            # Simula Gemini falhando na redação da proposta (cai no template -> used_gemini=False)
            with patch("bot_99freelas.intelligence.gemini.gemini_service.is_configured", return_value=True), \
                 patch("bot_99freelas.intelligence.gemini.gemini_service.evaluate_project", return_value={"score": 95, "accepted": True, "reason": "Ótimo fit"}), \
                 patch("bot_99freelas.intelligence.gemini.gemini_service.generate_proposal", return_value=None), \
                 patch("bot_99freelas.crawler.parser.FreelasParser.fetch_and_enrich_project", return_value=(p, {})), \
                 patch("bot_99freelas.crawler.monitor.telegram_notifier.send_auto_submitted_confirmation", side_effect=fake_confirm), \
                 patch("bot_99freelas.crawler.monitor.telegram_notifier.send_proposal_alert", side_effect=fake_alert):
                asyncio.run(mon.process_project(p))

            # Trava de qualidade deve impedir auto-envio e mandar para revisão manual no Telegram
            self.assertEqual(len(confirm_calls), 0)
            self.assertEqual(len(alert_calls), 1)
            self.assertEqual(len(db.get_pending_proposals()), 1)
            self.assertEqual(db.get_today_connections_used(), 0)
        finally:
            settings.PROPOSAL_DRY_RUN = orig_dry

    def test_proactive_followup_skips_closed_projects_and_enforces_antispam(self):
        old_ms = int((datetime.now() - timedelta(hours=30)).timestamp() * 1000)
        db._data["chat_conversations"] = {
            "5001": {
                "conversation_id": "5001",
                "sender_name": "Marcos Silva",
                "project_title": "Bot Python WhatsApp",
                "last_text": "Proposta enviada",
                "sent_by_me": True,
                "timestamp_ms": old_ms,
                "chat_url": "https://www.99freelas.com.br/talk/5001",
            },
            "5002": {
                "conversation_id": "5002",
                "sender_name": "Ana Souza",
                "project_title": "Projeto Já Fechado",
                "last_text": "Proposta enviada",
                "sent_by_me": True,
                "timestamp_ms": old_ms,
                "chat_url": "https://www.99freelas.com.br/talk/5002",
            },
        }
        db._data["tracked_my_proposals"] = {
            "p5001": {"conversation_id": "5001", "project_title": "Bot Python WhatsApp", "status_label": "Aguardando resposta", "offer_value": 250.0},
            "p5002": {"conversation_id": "5002", "project_title": "Projeto Já Fechado", "status_label": "Projeto Fechado", "offer_value": 300.0},
        }
        db._data["followup_alert_counts"] = {}

        stale = chat_monitor.get_stale_followups(min_hours=18)
        stale_ids = [s["conversation_id"] for s in stale]
        self.assertIn("5001", stale_ids)
        self.assertNotIn("5002", stale_ids)

        sent_payloads = []

        def fake_tg_send(text, reply_markup=None, **kw):
            sent_payloads.append((text, reply_markup))
            return True

        from unittest.mock import PropertyMock
        from bot_99freelas.notifier.telegram import TelegramNotifier

        with patch.object(TelegramNotifier, "enabled", new_callable=PropertyMock, return_value=True), \
             patch("bot_99freelas.chat.monitor.telegram_notifier.send_message_sync", side_effect=fake_tg_send), \
             patch("bot_99freelas.intelligence.gemini.gemini_service.is_configured", return_value=False):
            r1 = chat_monitor.dispatch_proactive_followup_alerts(max_per_run=2, max_per_day=3, business_hours_only=False, min_hours=18)
            self.assertEqual(r1["sent_count"], 1)
            self.assertEqual(r1["conversation_ids"], ["5001"])
            self.assertIn("RADAR DE FOLLOW-UP PROATIVO", sent_payloads[0][0])
            self.assertEqual(sent_payloads[0][1]["inline_keyboard"][0][0]["callback_data"], "fu:send:5001")

            # Segunda chamada imediata não pode duplicar alerta para a mesma conversa (anti-spam 48h)
            r2 = chat_monitor.dispatch_proactive_followup_alerts(max_per_run=2, max_per_day=3, business_hours_only=False, min_hours=18)
            self.assertEqual(r2["sent_count"], 0)

    def test_whatsapp_hourly_report_uses_dynamic_max_connections(self):
        db.save_search_config({"max_connections_per_day": 20})
        ws = WhatsAppNotifier()
        report = ws.generate_hourly_report()
        self.assertIn("/20", report)

    def test_live_chat_polls_independently_during_long_scan_wait(self):
        mon = FreelasMonitor(check_interval_seconds=25, chat_interval_seconds=10)
        chat_calls = {"n": 0}
        fake_now = {"t": 1000.0}

        async def fake_scan(cycle_label="Ciclo #1"):
            return {"waf_blocked": False, "total_found": 0, "new_found": 0}

        async def fake_sleep(_sec):
            fake_now["t"] += 1.0
            if fake_now["t"] >= 1022.0:
                mon.stop()

        async def fake_chat_sync():
            chat_calls["n"] += 1
            return {"new_client_messages": 1}

        with patch.object(mon, "run_single_scan", side_effect=fake_scan), \
             patch("bot_99freelas.crawler.monitor.asyncio.sleep", side_effect=fake_sleep), \
             patch("bot_99freelas.crawler.monitor.time.time", side_effect=lambda: fake_now["t"]), \
             patch("bot_99freelas.crawler.session.session_manager.verify_session_health", return_value={"valid": True, "message": "ok"}), \
             patch("bot_99freelas.crawler.proposals_tracker.my_proposals_tracker.sync_and_notify", return_value={"changes": []}), \
             patch("bot_99freelas.chat.monitor.chat_monitor.sync_and_notify", side_effect=fake_chat_sync):
            asyncio.run(mon.run_loop(single_run=False))

        # Durante 22s de espera (com chat_interval=10s), o chat ao vivo deve ter sincronizado 2 vezes!
        self.assertEqual(chat_calls["n"], 2)


if __name__ == "__main__":
    unittest.main()
