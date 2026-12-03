"""Testes automatizados do Card 10.2: Enriquecimento da Página de Detalhes e Perfil/Portfólio no Gemini."""

import json
import time
import threading
import unittest
import urllib.request
from unittest.mock import patch

from bot_99freelas.config import settings
from bot_99freelas.crawler.parser import FreelasParser
from bot_99freelas.storage.db import db
from bot_99freelas.models.project import Project, ClientProfile
from bot_99freelas.intelligence.gemini import gemini_service
from bot_99freelas.dashboard.web import DashboardRequestHandler, ResilientDashboardServer
from bot_99freelas.dashboard.auth import generate_session_token, SESSION_COOKIE_NAME


SAMPLE_DETAIL_HTML = """
<div class="item-text formatted-text">
    Preciso de uma automa&ccedil;&atilde;o em Python que integre CRM com WhatsApp.<br/>
    Inclui webhook FastAPI e painel de acompanhamento.
</div>
<!-- Habilidades requeridas -->
<div class="habilidades">
    <a class="habilidade">Python</a>
    <a class="habilidade">FastAPI</a>
    <a class="habilidade">API REST</a>
</div>
<!-- Arquivos -->
<div class="container-atividades-cliente">
    <p><b>Última visualização:</b> 02/12/2026 às 18:10</p>
</div>
<div class="info-adicionais">
    <table>
        <tr><th>Categoria:</th><td>Web, Mobile &amp; Software</td></tr>
        <tr><th>Subcategoria:</th><td>Criação &amp; Integração com IA</td></tr>
        <tr><th>Nível de experiência:</th><td>Intermediário</td></tr>
        <tr><th>Orçamento:</th><td>R$ 500,00 - R$ 1.200,00</td></tr>
        <tr><th>Propostas:</th><td>7</td></tr>
        <tr><th>Interessados:</th><td>12</td></tr>
    </table>
</div>
"""


class TestProjectDetailEnrichmentAndProfile(unittest.TestCase):
    def setUp(self):
        self._orig_data = json.loads(json.dumps(db._data))

    def tearDown(self):
        db._data = self._orig_data
        db._save()

    def test_parse_project_detail_page_extracts_full_metadata(self):
        details = FreelasParser.parse_project_detail_page(SAMPLE_DETAIL_HTML)
        self.assertIn("automação em Python que integre CRM", details["description"])
        self.assertEqual(details["skills_required"], ["Python", "FastAPI", "API REST"])
        self.assertEqual(details["subcategory"], "Criação & Integração com IA")
        self.assertEqual(details["experience_level"], "Intermediário")
        self.assertEqual(details["proposals_count"], 7)
        self.assertEqual(details["budget_min"], 500.0)
        self.assertEqual(details["budget_max"], 1200.0)
        self.assertIn("02/12/2026", details["client_last_seen"])

    def test_freelancer_profile_injected_into_gemini_proposal_prompt(self):
        db.save_freelancer_profile({
            "name": "Gabriel Barbosa",
            "portfolio_cases": "- Case exclusivo: Bot Sniper 99Freelas com IA + Telegram 24/7.",
            "github_url": "https://github.com/GabrielBarbosa21",
        })
        proj = Project(
            id="88001",
            url="https://www.99freelas.com.br/project/bot-88001",
            title="Automação CRM com IA",
            description="Integrar CRM com bot em Python.",
            category="Web",
            skills_required=["Python", "FastAPI"],
            budget_min=500.0,
            budget_max=900.0,
            client=ClientProfile(name="Renata"),
        )
        captured = {}

        def fake_call(prompt, system_instruction=None, **kw):
            captured["prompt"] = prompt
            captured["system"] = system_instruction
            return "Proposta personalizada citando case real."

        with patch.object(gemini_service, "is_configured", return_value=True), \
             patch.object(gemini_service, "call_gemini", side_effect=fake_call):
            out = gemini_service.generate_proposal(proj, price=550.0, delivery_days=3)

        self.assertEqual(out, "Proposta personalizada citando case real.")
        self.assertIn("Bot Sniper 99Freelas com IA + Telegram 24/7", captured["system"])
        self.assertIn("Python, FastAPI", captured["prompt"])


class TestProfileAndEnrichEndpoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._orig_user = settings.ADMIN_USERNAME
        cls._orig_pass = settings.ADMIN_PASSWORD
        cls._orig_auth = settings.AUTH_ENABLED

        settings.ADMIN_USERNAME = "admin"
        settings.ADMIN_PASSWORD = "phase10_2pass"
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
        db.record_project(
            project_id="88002",
            url="https://www.99freelas.com.br/project/teste-88002",
            title="Automação CRM",
            budget_min=200.0,
            budget_max=500.0,
            proposals_count=4,
            client_name="Pedro",
            score=80.0,
            status="approved",
            reasons="Match",
        )

    def tearDown(self):
        db._data = self._orig_data
        db._save()

    def test_get_post_profile_and_enrich_endpoint(self):
        # POST /api/profile
        req_p = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/profile",
            data=json.dumps({"name": "Gabriel Dev", "skills": "Python, IA, FastAPI"}).encode("utf-8"),
            headers=self.headers,
            method="POST",
        )
        with urllib.request.urlopen(req_p, timeout=10) as r:
            res = json.loads(r.read().decode("utf-8"))
        self.assertTrue(res["success"])
        self.assertEqual(res["profile"]["name"], "Gabriel Dev")

        # POST /api/projects/enrich
        fake_proj = Project(
            id="88002",
            url="https://www.99freelas.com.br/project/teste-88002",
            title="Automação CRM",
            description="Descrição completa enriquecida da página de detalhes.",
            category="Web, Mobile & Software",
            skills_required=["Python", "FastAPI"],
            budget_min=500.0,
            budget_max=1000.0,
            proposals_count=6,
            client=ClientProfile(name="Pedro"),
        )
        with patch.object(FreelasParser, "fetch_and_enrich_project", return_value=(fake_proj, {"subcategory": "IA", "experience_level": "Pleno", "client_last_seen": "Hoje"})):
            req_e = urllib.request.Request(
                f"http://127.0.0.1:{self.port}/api/projects/enrich",
                data=json.dumps({"project_id": "88002"}).encode("utf-8"),
                headers=self.headers,
                method="POST",
            )
            with urllib.request.urlopen(req_e, timeout=10) as r2:
                res2 = json.loads(r2.read().decode("utf-8"))
        self.assertTrue(res2["success"])
        self.assertTrue(res2["project"]["enriched"])
        self.assertEqual(res2["project"]["skills_required"], ["Python", "FastAPI"])


if __name__ == "__main__":
    unittest.main()
