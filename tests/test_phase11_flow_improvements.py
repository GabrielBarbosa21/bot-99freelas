"""Testes automatizados da Fase 11: Correções do Fluxo, Busca Instantânea, Importar Link e Central de Propostas."""

import asyncio
import json
import tempfile
import threading
import unittest
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from bot_99freelas.config import settings
from bot_99freelas.crawler.controller import monitor_controller
from bot_99freelas.crawler.monitor import FreelasMonitor
from bot_99freelas.crawler.parser import FreelasParser
from bot_99freelas.dashboard.templates import DASHBOARD_HTML_TEMPLATE
from bot_99freelas.dashboard.web import DashboardRequestHandler, ResilientDashboardServer
from bot_99freelas.intelligence.gemini import gemini_service
from bot_99freelas.models.project import ClientProfile, Project
from bot_99freelas.notifier.telegram import TelegramNotifier
from bot_99freelas.storage.db import db


SAMPLE_NO_BUDGET_BLOCK = """
<li class="result-item" data-id="900111">
    <h1 class="title"><a href="/project/automacao-planilhas-900111">Automação de Planilhas em Python</a></h1>
    <div class="item-text description formatted-text">Preciso automatizar relatórios que hoje custam R$ 50 por hora manual.</div>
    <p class="item-text information">Propostas: <b>3</b></p>
    <span class="client">Mariana Costa</span>
</li>
"""

SAMPLE_DETAIL_PAGE_HTML = """
<html>
<head><title>Bot de WhatsApp com Python e IA - 99Freelas</title></head>
<body>
    <h1 class="title">Bot de WhatsApp com Python e IA</h1>
    <div class="item-text description formatted-text">
        Precisamos de um bot em Python integrado à API do WhatsApp e FastAPI para responder leads automaticamente.
    </div>
    <!-- Habilidades requeridas -->
    <a class="habilidade">Python</a>
    <a class="habilidade">FastAPI</a>
    <a class="habilidade">WhatsApp</a>
    <!-- Arquivos -->
    <table>
        <tr><th>Categoria</th><td>Web, Mobile e Software</td></tr>
        <tr><th>Subcategoria</th><td>Desenvolvimento Web</td></tr>
        <tr><th>Nível de experiência</th><td>Intermediário</td></tr>
        <tr><th>Propostas</th><td>4</td></tr>
        <tr><th>Orçamento</th><td>R$ 500 - R$ 900</td></tr>
        <tr><th>Projetos publicados</th><td>6</td></tr>
        <tr><th>Projetos concluídos</th><td>4</td></tr>
    </table>
    <span class="info-usuario-nome">Roberto Lima</span>
    <b>Última visualização:</b> há 10 minutos
</body>
</html>
"""


class TestCard111CoreFixes(unittest.TestCase):
    def setUp(self):
        self._orig_data = json.loads(json.dumps(db._data))

    def tearDown(self):
        db._data = self._orig_data
        db._save()

    def test_parser_does_not_invent_budget_and_ignores_description_money(self):
        self.assertEqual(FreelasParser.parse_budget_string(""), (None, None))
        self.assertEqual(FreelasParser.parse_budget_string("A combinar"), (None, None))
        proj = FreelasParser.parse_project_block(SAMPLE_NO_BUDGET_BLOCK)
        self.assertIsNotNone(proj)
        self.assertIsNone(proj.budget_min)
        self.assertIsNone(proj.budget_max)
        self.assertIsNone(proj.budget_average)
        self.assertEqual(proj.proposals_count, 3)

    def test_refresh_seen_project_updates_live_competition_and_delta(self):
        db.record_project(
            project_id="900111",
            url="https://www.99freelas.com.br/project/automacao-900111",
            title="Automação Python",
            budget_min=None,
            budget_max=None,
            proposals_count=2,
            client_name="Mariana",
            score=85.0,
            status="approved",
            reasons="Sniper",
        )
        prop_id = db.record_proposal(
            project_id="900111",
            price=250.0,
            delivery_days=3,
            proposal_text="Proposta inicial",
            status="pending_approval",
        )
        mon = FreelasMonitor()
        updated_proj = Project(
            id="900111",
            url="https://www.99freelas.com.br/project/automacao-900111",
            title="Automação Python",
            description="Desc",
            category="Web",
            budget_min=400.0,
            budget_max=700.0,
            proposals_count=19,
            client=ClientProfile(name="Mariana"),
        )
        changed = mon._refresh_seen_project(updated_proj)
        self.assertTrue(changed)
        saved_proj = db.get_project("900111")
        self.assertEqual(saved_proj["proposals_count"], 19)
        self.assertEqual(saved_proj["budget_min"], 400.0)

        pending = db.get_pending_proposals()
        item = next(p for p in pending if p["id"] == prop_id)
        self.assertEqual(item["initial_proposals_count"], 2)
        self.assertEqual(item["proposals_count"], 19)
        self.assertEqual(item["proposals_delta"], 17)

    def test_build_project_from_dict_preserves_published_at_and_skills(self):
        now_dt = datetime.now() - timedelta(minutes=10)
        db.record_project(
            project_id="900222",
            url="https://www.99freelas.com.br/project/900222",
            title="Script Python",
            budget_min=300.0,
            budget_max=500.0,
            proposals_count=1,
            client_name="Lucas",
            score=80.0,
            status="approved",
            reasons="OK",
            skills_required=["Python", "FastAPI"],
            published_at=now_dt.isoformat(),
            is_exclusive=True,
        )
        pinfo = db.get_project("900222")
        rebuilt = db.build_project_from_dict(pinfo, project_id="900222")
        self.assertIsNotNone(rebuilt.published_at)
        self.assertEqual(rebuilt.skills_required, ["Python", "FastAPI"])
        self.assertTrue(rebuilt.is_exclusive)

    def test_controller_status_reflects_dynamic_auto_submit_config(self):
        db.save_search_config({"auto_submit_enabled": True, "auto_submit_min_score": 88.0})
        st = monitor_controller.get_status()
        self.assertTrue(st["auto_submit_enabled"])
        self.assertEqual(st["auto_submit_min_score"], 88.0)

    def test_parallel_fetch_and_quick_search(self):
        mon = FreelasMonitor()

        async def fake_fetch(url, headers, max_retries=3):
            return SAMPLE_NO_BUDGET_BLOCK

        with patch.object(mon, "_fetch_url_with_retry", side_effect=fake_fetch), \
             patch.object(gemini_service, "is_configured", return_value=False):
            res = asyncio.run(mon.quick_search("python", max_pages=1))
            self.assertTrue(res["success"])
            self.assertEqual(res["total_found"], 1)
            self.assertEqual(res["projects"][0]["id"], "900111")


class TestCard112And113WebAndProposals(unittest.TestCase):
    def setUp(self):
        self._orig_data = json.loads(json.dumps(db._data))
        self._orig_auth = settings.AUTH_ENABLED
        self._orig_dry = settings.PROPOSAL_DRY_RUN
        settings.AUTH_ENABLED = False
        settings.PROPOSAL_DRY_RUN = True

        self.server = ResilientDashboardServer(("127.0.0.1", 0), DashboardRequestHandler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        settings.AUTH_ENABLED = self._orig_auth
        settings.PROPOSAL_DRY_RUN = self._orig_dry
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

    def test_dashboard_template_contains_phase11_controls(self):
        for marker in (
            "quick-search-input",
            "import-url-input",
            "feed-sort-select",
            "prop-subtab-sent",
            "prop-subtab-rejected",
            "modal-prop-custom-instruction",
            "modal-prop-briefing",
            "saveProposalDraft",
            "cleanupSaturatedProposals",
            "applySearchPreset",
        ):
            self.assertIn(marker, DASHBOARD_HTML_TEMPLATE)

    def test_import_url_anti_duplicity_save_draft_approve_and_history(self):
        class FakeResp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return SAMPLE_DETAIL_PAGE_HTML.encode("utf-8")

        with patch("urllib.request.urlopen", return_value=FakeResp()), \
             patch.object(gemini_service, "is_configured", return_value=False):
            proj, details = FreelasParser.fetch_project_from_url(
                "https://www.99freelas.com.br/project/bot-whatsapp-python-801999"
            )
            self.assertIsNotNone(proj)
            self.assertEqual(proj.id, "801999")
            self.assertEqual(proj.title, "Bot de WhatsApp com Python e IA")
            self.assertIn("FastAPI", proj.skills_required)
            self.assertEqual(proj.budget_min, 500.0)
            self.assertEqual(proj.budget_max, 900.0)
            self.assertEqual(proj.client.name, "Roberto Lima")

        # Agora testa via API /api/projects/import-url (mockando apenas fetch_project_from_url)
        with patch.object(FreelasParser, "fetch_project_from_url", return_value=(proj, details)), \
             patch.object(gemini_service, "is_configured", return_value=False):
            st, body = self._req("POST", "/api/projects/import-url", {
                "url": "https://www.99freelas.com.br/project/bot-whatsapp-python-801999",
                "generate_proposal": True,
            })
            self.assertEqual(st, 200)
            self.assertTrue(body["success"])
            prop_id = body["proposal_id"]
            self.assertIsNotNone(prop_id)

            # Segunda chamada em create-proposal não duplica!
            st2, body2 = self._req("POST", "/api/projects/create-proposal", {"project_id": "801999"})
            self.assertEqual(st2, 200)
            self.assertTrue(body2["already_existed"])
            self.assertEqual(body2["proposal_id"], prop_id)

        # Salvar rascunho alterando preço e prazo
        st_d, body_d = self._req("POST", "/api/proposals/save-draft", {
            "proposal_id": prop_id,
            "price": 620.0,
            "delivery_days": 5,
            "edited_text": "Proposta revisada no rascunho para o bot de WhatsApp.",
        })
        self.assertEqual(st_d, 200)
        self.assertTrue(body_d["success"])

        # Aprovar com prazo customizado (delivery_days=6)
        st_a, body_a = self._req("POST", "/api/proposals/approve", {
            "proposal_id": prop_id,
            "price": 640.0,
            "delivery_days": 6,
            "edited_text": "Proposta final aprovada para envio.",
        })
        self.assertEqual(st_a, 200)
        self.assertTrue(body_a["success"])

        # Conferir histórico de enviadas
        st_h, sent_list = self._req("GET", "/api/proposals/history?status=sent")
        self.assertEqual(st_h, 200)
        sent_item = next(p for p in sent_list if p["id"] == prop_id)
        self.assertEqual(sent_item["price"], 640.0)
        self.assertEqual(sent_item["delivery_days"], 6)

    def test_cleanup_saturated_and_custom_instruction_gemini(self):
        db.record_project(
            project_id="900555",
            url="https://www.99freelas.com.br/project/900555",
            title="Projeto Saturado",
            budget_min=200.0,
            budget_max=300.0,
            proposals_count=32,
            client_name="João",
            score=70.0,
            status="approved",
            reasons="OK",
        )
        prop_id = db.record_proposal("900555", 180.0, 2, "Texto", status="pending_approval")

        # Testa custom_instruction chegando ao prompt do Gemini
        captured_prompts = []

        def fake_call(prompt, system_instruction=None, json_mode=False, timeout=20):
            captured_prompts.append(prompt)
            return "Proposta personalizada com entrega em 2 etapas e suporte completo de 7 dias para o seu projeto."

        with patch.object(gemini_service, "is_configured", return_value=True), \
             patch.object(gemini_service, "call_gemini", side_effect=fake_call):
            st_r, body_r = self._req("POST", "/api/proposals/regenerate", {
                "proposal_id": prop_id,
                "style": "equilibrada",
                "price": 210.0,
                "delivery_days": 4,
                "custom_instruction": "Destaque entrega em 2 etapas com Stripe",
            })
            self.assertEqual(st_r, 200)
            self.assertTrue(body_r["used_gemini"])
            self.assertEqual(body_r["delivery_days"], 4)
            self.assertTrue(any("Destaque entrega em 2 etapas com Stripe" in p for p in captured_prompts))

        # Limpeza de saturadas (> 15 propostas)
        st_c, body_c = self._req("POST", "/api/proposals/cleanup-saturated", {"max_proposals": 15})
        self.assertEqual(st_c, 200)
        self.assertEqual(body_c["removed_count"], 1)
        self.assertIn(prop_id, body_c["removed_ids"])


class TestPhase11TelegramShortcuts(unittest.TestCase):
    def setUp(self):
        self._orig_data = json.loads(json.dumps(db._data))
        self._tmpdir = tempfile.TemporaryDirectory()
        self.tg = TelegramNotifier(config_path=Path(self._tmpdir.name) / "tg.json")
        self.tg.save_config({"enabled": True, "bot_token": "123:ABC", "chat_id": "901857"})

    def tearDown(self):
        self._tmpdir.cleanup()
        db._data = self._orig_data
        db._save()

    def test_telegram_prazo_buscar_term_feed_filter_and_link_import(self):
        db.record_project(
            project_id="900777",
            url="https://www.99freelas.com.br/project/api-python-900777",
            title="API FastAPI Python",
            budget_min=400.0,
            budget_max=600.0,
            proposals_count=3,
            client_name="Ana",
            score=92.0,
            status="approved",
            reasons="OK",
        )
        prop_id = db.record_proposal("900777", 350.0, 2, "Texto", status="pending_approval")

        sent_msgs = []
        with patch.object(self.tg, "send_message_sync", side_effect=lambda txt, **kw: sent_msgs.append(txt) or True), \
             patch.object(self.tg, "edit_message_text", return_value=True), \
             patch.object(self.tg, "answer_callback_query", return_value=True):
            # 1. /prazo <id> <dias>
            res_p = self.tg.handle_webhook_update({
                "message": {"chat": {"id": 901857}, "text": f"/prazo {prop_id} 7"}
            })
            self.assertTrue(res_p["ok"])
            self.assertEqual(res_p["delivery_days"], 7)

            # 2. /buscar n8n (busca rápida)
            with patch.object(monitor_controller, "trigger_quick_search", return_value={
                "success": True,
                "message": "Busca 'n8n': 1 projetos",
                "projects": [db.get_project("900777")],
            }) as mock_qs:
                res_b = self.tg.handle_webhook_update({
                    "message": {"chat": {"id": 901857}, "text": "/buscar n8n"}
                })
                mock_qs.assert_called_once_with("n8n", max_pages=1)
                self.assertEqual(res_b["query"], "n8n")

            # 3. Filtro rápido no feed via callback feedpage:0:low
            res_f = self.tg.handle_webhook_update({
                "callback_query": {
                    "id": "cq1",
                    "data": "feedpage:0:low",
                    "message": {"chat": {"id": 901857}, "message_id": 10},
                }
            })
            self.assertEqual(res_f["filter_mode"], "low")

            # 4. Colar link do 99Freelas direto no Telegram
            fake_proj = Project(
                id="801888",
                url="https://www.99freelas.com.br/project/scraper-python-801888",
                title="Scraper Python",
                description="Extrair dados de portal web com Playwright.",
                category="Web, Mobile e Software",
                budget_min=300.0,
                budget_max=500.0,
                proposals_count=2,
                skills_required=["Python", "Playwright"],
                client=ClientProfile(name="Pedro"),
            )
            with patch.object(FreelasParser, "fetch_project_from_url", return_value=(fake_proj, {})), \
                 patch.object(gemini_service, "is_configured", return_value=False):
                res_link = self.tg.handle_webhook_update({
                    "message": {
                        "chat": {"id": 901857},
                        "text": "Olha esse projeto: https://www.99freelas.com.br/project/scraper-python-801888",
                    }
                })
                self.assertTrue(res_link["ok"])
                self.assertEqual(res_link["command"], "importar")
                self.assertEqual(res_link["project_id"], "801888")
                self.assertIsNotNone(res_link["proposal_id"])


if __name__ == "__main__":
    unittest.main()
