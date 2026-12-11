"""Testes automatizados da Fase 8: Crawler Multi-Fonte, Radar ao Vivo, Feed Interativo e Gemini Proativo."""

import json
import time
import threading
import unittest
from unittest.mock import patch, MagicMock
import urllib.request

from bot_99freelas.config import settings
from bot_99freelas.models.project import Project, ClientProfile
from bot_99freelas.storage.db import db
from bot_99freelas.crawler.monitor import FreelasMonitor
from bot_99freelas.crawler.controller import MonitorController
from bot_99freelas.dashboard.service import dashboard_service
from bot_99freelas.dashboard.web import DashboardRequestHandler, ResilientDashboardServer
from bot_99freelas.dashboard.auth import generate_session_token, SESSION_COOKIE_NAME
from bot_99freelas.proposals.generator import ProposalGenerator
from bot_99freelas.intelligence.gemini import gemini_service


class TestPhase8CrawlerAndMetrics(unittest.TestCase):
    def setUp(self):
        self._orig_data = json.loads(json.dumps(db._data))

    def tearDown(self):
        db._data = self._orig_data
        db._save()

    def test_build_target_urls_multi_category_pages_and_queries(self):
        monitor = FreelasMonitor()
        cfg = {
            "categories": ["web-mobile-e-software", "engenharia-e-arquitetura"],
            "search_queries": ["python", "automacao"],
            "sort_order": "mais-recentes",
            "pages_to_scan": 2,
        }
        targets = monitor.build_target_urls(cfg)
        urls = [u for _, u in targets]
        # 2 categories x 2 pages + 2 search queries = 6 URLs
        self.assertEqual(len(urls), 6)
        self.assertTrue(any("categoria=web-mobile-e-software" in u and "order=mais-recentes" in u for u in urls))
        self.assertTrue(any("categoria=web-mobile-e-software" in u and "page=2" in u for u in urls))
        self.assertTrue(any("categoria=engenharia-e-arquitetura" in u for u in urls))
        self.assertTrue(any("q=python" in u and "order=mais-recentes" in u for u in urls))
        self.assertTrue(any("q=automacao" in u for u in urls))

    def test_fetch_latest_projects_scans_all_sources_without_early_break(self):
        import asyncio

        monitor = FreelasMonitor()
        db.save_search_config({
            "categories": ["web-mobile-e-software", "engenharia-e-arquitetura"],
            "search_queries": ["python"],
            "pages_to_scan": 1,
            "sort_order": "mais-recentes",
        })

        sample_html_1 = (
            '<li class="result-item" data-id="1001">'
            '<h1 class="title"><a href="/project/1001">Script Python 1</a></h1>'
            '<div class="item-text description formatted-text">Preciso de script Python para automação de planilhas.</div>'
            'Propostas: <b>2</b>'
            '</li>'
        )
        sample_html_2 = (
            '<li class="result-item" data-id="1002">'
            '<h1 class="title"><a href="/project/1002">API FastAPI 2</a></h1>'
            '<div class="item-text description formatted-text">Desenvolvimento de API REST com FastAPI e banco de dados.</div>'
            'Propostas: <b>3</b>'
            '</li>'
        )
        sample_html_3 = (
            '<li class="result-item" data-id="1003">'
            '<h1 class="title"><a href="/project/1003">Bot Scraping 3</a></h1>'
            '<div class="item-text description formatted-text">Criar bot de web scraping com Playwright em Python.</div>'
            'Propostas: <b>1</b>'
            '</li>'
        )
        pages = [sample_html_1, sample_html_2, sample_html_3]

        async def fake_fetch(url, headers, max_retries=3):
            return pages.pop(0) if pages else ""

        with patch.object(monitor, "_fetch_url_with_retry", side_effect=fake_fetch):
            projects = asyncio.run(monitor.fetch_latest_projects())

        ids = {p.id for p in projects}
        self.assertEqual(ids, {"1001", "1002", "1003"})
        self.assertEqual(monitor.last_scan_summary.get("urls_scanned"), 3)
        self.assertEqual(monitor.last_scan_summary.get("total_found"), 3)

    def test_metrics_counts_projects_seen_and_approved(self):
        db._data["projects"] = {}
        db.record_project(
            project_id="m1",
            url="https://99freelas.com.br/project/m1",
            title="Automação Python",
            budget_min=300.0,
            budget_max=600.0,
            proposals_count=2,
            client_name="Ana",
            score=88.0,
            status="approved",
            reasons="Stack Sniper",
            description="Automatizar relatórios em Python.",
            matched_tags=["Python", "Automação"],
        )
        db.record_project(
            project_id="m2",
            url="https://99freelas.com.br/project/m2",
            title="Logo simples",
            budget_min=100.0,
            budget_max=200.0,
            proposals_count=40,
            client_name="João",
            score=10.0,
            status="rejected",
            reasons="Muitas propostas",
        )
        metrics = dashboard_service.calculate_metrics()
        self.assertEqual(metrics.projects_seen_count, 2)
        self.assertEqual(metrics.projects_approved_count, 1)
        self.assertEqual(metrics.projects_rejected_count, 1)
        self.assertEqual(metrics.approval_rate_percent, 50.0)

    def test_proposal_generator_uses_gemini_when_enabled(self):
        project = Project(
            id="g1",
            url="https://99freelas.com.br/project/g1",
            title="Bot de Automação Python com API",
            description="Preciso automatizar a integração entre ERP e planilhas usando Python.",
            category="Web, Mobile e Software",
            budget_min=400.0,
            budget_max=800.0,
            proposals_count=2,
            client=ClientProfile(name="Lucas"),
        )
        fake_ai_proposal = (
            "Olá, Lucas! Vi que você precisa integrar seu ERP com planilhas em Python. "
            "Posso estruturar essa automação com logs e tratamento de falhas em 2 dias úteis, "
            "com garantia de 7 dias de suporte pós-entrega. Vamos conversar pelo chat do 99Freelas?"
        )
        with patch.object(gemini_service, "is_configured", return_value=True), \
             patch.object(gemini_service, "generate_proposal", return_value=fake_ai_proposal):
            gen = ProposalGenerator(use_ai=True)
            prop = gen.generate(project, style="direta")
            self.assertTrue(prop.used_gemini)
            self.assertEqual(prop.text, fake_ai_proposal)


class TestPhase8InteractiveEndpoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._orig_user = settings.ADMIN_USERNAME
        cls._orig_pass = settings.ADMIN_PASSWORD
        cls._orig_auth = settings.AUTH_ENABLED

        settings.ADMIN_USERNAME = "admin"
        settings.ADMIN_PASSWORD = "phase8password123"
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
        self.headers = {
            "Cookie": f"{SESSION_COOKIE_NAME}={self.token}",
            "Content-Type": "application/json",
        }
        db.record_project(
            project_id="p8-1",
            url="https://99freelas.com.br/project/p8-1",
            title="Automação Python para scraping de preços",
            description="Preciso de um script Python com Playwright para coletar preços diariamente e gerar planilha.",
            budget_min=400.0,
            budget_max=700.0,
            proposals_count=20,
            client_name="Mariana",
            score=10.0,
            status="rejected",
            reasons="Muitas propostas (20 > 15).",
            matched_tags=["Python", "Web Scraping"],
        )

    def tearDown(self):
        db._data = self._orig_data
        db._save()

    def _post(self, path: str, payload: dict):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers=self.headers,
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def _get(self, path: str):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            headers={"Cookie": self.headers["Cookie"]},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, resp.read().decode("utf-8")

    def test_dashboard_html_has_radar_and_interactive_modals(self):
        status, html = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn("Radar 99Freelas ao Vivo", html)
        self.assertIn("modal-project-detail", html)
        self.assertIn("Buscar Agora", html)
        self.assertIn("regenerateProposalWithStyle", html)

    def test_re_evaluate_projects_updates_status_after_filter_change(self):
        db.save_search_config({"max_proposals": 30, "min_budget": 100.0})
        with patch.object(gemini_service, "is_configured", return_value=False):
            status, res = self._post("/api/projects/re-evaluate", {"use_ai": False})
        self.assertEqual(status, 200)
        self.assertTrue(res["success"])
        updated = db.get_project("p8-1")
        self.assertEqual(updated["status"], "approved")
        self.assertGreaterEqual(updated["score"], 65.0)

    def test_analyze_ai_and_create_and_regenerate_proposal(self):
        fake_eval = {
            "accepted": True,
            "score": 91.0,
            "reason": "Escopo claro e aderente a Python + Playwright.",
            "technical_angle": "Entregar pipeline modular com retry e exportação Excel.",
            "risks": ["Concorrência moderada"],
        }
        fake_prop_text = (
            "Olá, Mariana! Posso desenvolver seu scraper em Python com Playwright e exportação diária "
            "para planilha em 2 dias úteis, com garantia de 7 dias de suporte pós-entrega. Vamos conversar no chat?"
        )
        fake_regen_text = (
            "Olá, Mariana! Direto ao ponto: crio o script Python + Playwright com exportação automática "
            "em 2 dias úteis e suporte de 7 dias pós-entrega. Podemos alinhar pelo chat do 99Freelas?"
        )
        with patch.object(gemini_service, "is_configured", return_value=True), \
             patch.object(gemini_service, "evaluate_project", return_value=fake_eval), \
             patch.object(gemini_service, "generate_proposal", side_effect=[fake_prop_text, fake_regen_text]):
            # 1. Analyze with Gemini on demand
            st1, r1 = self._post("/api/projects/analyze-ai", {"project_id": "p8-1"})
            self.assertEqual(st1, 200)
            self.assertTrue(r1["success"])
            self.assertEqual(r1["ai_analysis"]["score"], 91.0)

            # 2. Create proposal directly from feed project
            st2, r2 = self._post("/api/projects/create-proposal", {"project_id": "p8-1", "style": "equilibrada"})
            self.assertEqual(st2, 200)
            self.assertTrue(r2["success"])
            self.assertTrue(r2["used_gemini"])
            prop_id = r2["proposal_id"]

            # 3. Regenerate proposal with different tone
            st3, r3 = self._post("/api/proposals/regenerate", {"proposal_id": prop_id, "style": "direta"})
            self.assertEqual(st3, 200)
            self.assertTrue(r3["success"])
            self.assertTrue(r3["used_gemini"])
            self.assertEqual(r3["proposal_text"], fake_regen_text)

    def test_ai_test_endpoint(self):
        with patch.object(gemini_service, "test_connection", return_value={
            "ok": True, "model": "gemini-3.5-flash-lite", "latency_ms": 120, "reply": "OK", "error": ""
        }):
            st, res = self._post("/api/ai/test", {})
            self.assertEqual(st, 200)
            self.assertTrue(res["ok"])
            self.assertEqual(res["model"], "gemini-3.5-flash-lite")

    def test_monitor_mode_toggle_endpoint(self):
        orig = settings.PROPOSAL_DRY_RUN
        try:
            st1, r1 = self._post("/api/monitor/mode", {"dry_run": False})
            self.assertEqual(st1, 200)
            self.assertFalse(r1["proposal_dry_run"])
            self.assertEqual(r1["mode"], "LIVE")

            st2, r2 = self._post("/api/monitor/mode", {"dry_run": True})
            self.assertEqual(st2, 200)
            self.assertTrue(r2["proposal_dry_run"])
            self.assertEqual(r2["mode"], "DRY-RUN")
        finally:
            settings.PROPOSAL_DRY_RUN = orig


class TestReal99FreelasSubmitterProtocol(unittest.TestCase):
    def setUp(self):
        self._orig_data = json.loads(json.dumps(db._data))
        db._data["daily_connections"] = {}
        self.project = Project(
            id="801824",
            url="https://www.99freelas.com.br/project/extensao-para-google-chrome-manifest-v3-801824",
            title="Extensão para Google Chrome (Manifest V3)",
            description="Desenvolver extensão Chrome Manifest V3.",
            category="Web, Mobile e Software",
            budget_min=200.0,
            budget_max=500.0,
            proposals_count=5,
            client=ClientProfile(name="Cliente"),
        )
        from bot_99freelas.proposals.generator import GeneratedProposal
        self.proposal = GeneratedProposal(
            text="Olá! Tenho experiência com extensões Chrome Manifest V3 e posso entregar em 3 dias.",
            price=250.0,
            delivery_days=3,
            summary_hook="Gancho",
            scope_protection_clause="Escopo",
        )

    def tearDown(self):
        db._data = self._orig_data
        db._save()

    def test_live_submit_sends_real_enviar_proposta_json_and_decodes_urlencoded_success(self):
        import urllib.parse
        from bot_99freelas.crawler.submitter import ProposalSubmitter

        sub = ProposalSubmitter(dry_run=False)
        captured = {}

        def fake_post(payload, cookie_header, referer_url):
            captured["payload"] = payload
            captured["cookie"] = cookie_header
            captured["referer"] = referer_url
            raw_json = json.dumps({"status": {"id": 1}, "result": {"id": 999}})
            return 200, urllib.parse.quote(raw_json)

        with patch.object(sub.session, "get_cookie_header", return_value="kmlicn=abc; JSESSIONID=xyz"), \
             patch.object(sub, "_post_json", side_effect=fake_post):
            res = sub.submit(self.project, self.proposal, increment_connection=False)

        self.assertTrue(res.success)
        self.assertFalse(res.simulated)
        self.assertEqual(captured["payload"]["idProjeto"], "801824")
        self.assertEqual(captured["payload"]["oferta"], "250.00")
        self.assertEqual(captured["payload"]["duracaoEstimada"], 3)
        self.assertTrue(captured["payload"]["confirmarAcao"])
        self.assertTrue(captured["payload"]["novaProposta"])
        self.assertEqual(
            captured["referer"],
            "https://www.99freelas.com.br/project/bid/extensao-para-google-chrome-manifest-v3-801824",
        )

    def test_live_submit_handles_logged_out_and_validation_failure(self):
        from bot_99freelas.crawler.submitter import ProposalSubmitter

        sub = ProposalSubmitter(dry_run=False)
        with patch.object(sub.session, "get_cookie_header", return_value="JSESSIONID=expired"), \
             patch.object(sub, "_post_json", return_value=(200, json.dumps({"status": {"id": 8}}))):
            res_out = sub.submit(self.project, self.proposal, increment_connection=False)
            self.assertFalse(res_out.success)
            self.assertIn("expirada", res_out.message.lower())

        fail_body = json.dumps({
            "status": {"id": 6},
            "mensagens": [{"msg": "O valor mínimo para propostas deste projeto é de R$ 50,00."}],
        })
        with patch.object(sub.session, "get_cookie_header", return_value="JSESSIONID=ok"), \
             patch.object(sub, "_post_json", return_value=(200, fail_body)):
            res_fail = sub.submit(self.project, self.proposal, increment_connection=False)
            self.assertFalse(res_fail.success)
            self.assertIn("50,00", res_fail.message)


if __name__ == "__main__":
    unittest.main()
