"""Testes automatizados da Fase 15: Pré-enriquecimento IA, Perfil 2.0, Filtro QA/Mobile/Java, Sinais de Compra, Priorização e A/B."""

import asyncio
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from bot_99freelas.config import BASE_DIR, settings
from bot_99freelas.crawler.monitor import FreelasMonitor
from bot_99freelas.dashboard.analytics import analytics_service
from bot_99freelas.filters.relevance import ProjectFilter
from bot_99freelas.intelligence.gemini import gemini_service
from bot_99freelas.models.project import ClientProfile, Project
from bot_99freelas.storage.db import db


class TestPhase15ConversionSniper(unittest.TestCase):
    def setUp(self):
        self._orig_data = json.loads(json.dumps(db._data))
        db._data["projects"] = {}
        db._data["proposals"] = []
        db._data["daily_connections"] = {}
        db._data["tracked_my_proposals"] = {}
        db._data["chat_conversations"] = {}
        db._data["freelancer_profile"] = {}
        db._data["search_config"] = {}

    def tearDown(self):
        db._data = self._orig_data
        db._save()

    # Card 15.1
    def test_pre_enrichment_feeds_full_description_before_gemini_and_skips_early_reject(self):
        mon = FreelasMonitor()
        truncated = Project(
            id="15101",
            url="https://www.99freelas.com.br/project/crm-ia-15101",
            title="Testes de QA e automação em CRM",
            description="Preciso de ajuda com meu sistema...",
            category="Web, Mobile e Software",
            proposals_count=2,
            budget_min=400.0,
            budget_max=600.0,
            client=ClientProfile(name="Ariel"),
        )
        full_proj = truncated.model_copy(
            update={
                "description": (
                    "Preciso de testes de QA e usabilidade em CRM integrado ao WhatsApp e Telegram com agente de IA em Python."
                ),
                "skills_required": ["Python", "QA", "Telegram"],
                "client": ClientProfile(name="Ariel", last_seen="há 5 minutos"),
            }
        )
        seen_descriptions = []

        def fake_eval(proj):
            seen_descriptions.append(proj.description)
            return {
                "accepted": True,
                "score": 92.0,
                "reason": "Excelente fit em QA + IA",
                "technical_angle": "Usar checklist de edge-cases de LLM",
                "estimated_hours": 6.0,
                "suggested_delivery_days": 2,
            }

        with patch("bot_99freelas.crawler.parser.FreelasParser.fetch_and_enrich_project", return_value=(full_proj, {"client_last_seen": "há 5 minutos"})) as mock_enrich, \
             patch("bot_99freelas.intelligence.gemini.gemini_service.is_configured", return_value=True), \
             patch("bot_99freelas.intelligence.gemini.gemini_service.evaluate_project", side_effect=fake_eval):
            status, enriched, res = asyncio.run(mon.evaluate_and_record_project(truncated))

        self.assertEqual(status, "approved")
        self.assertEqual(mock_enrich.call_count, 1)
        self.assertEqual(len(seen_descriptions), 1)
        self.assertIn("WhatsApp e Telegram", seen_descriptions[0])
        self.assertEqual(enriched.client.last_seen, "há 5 minutos")
        self.assertTrue(any("Cliente ativo recentemente" in r for r in res.reasons))

        # Projeto na blacklist NÃO deve chamar enrich nem Gemini
        blocked = Project(
            id="15102",
            url="https://www.99freelas.com.br/project/tcc-15102",
            title="Formatação ABNT para TCC",
            description="Preciso formatar meu TCC nas normas ABNT.",
            category="Escrita",
            proposals_count=1,
            budget_min=200.0,
            budget_max=300.0,
        )
        with patch("bot_99freelas.crawler.parser.FreelasParser.fetch_and_enrich_project") as mock_enrich2, \
             patch("bot_99freelas.intelligence.gemini.gemini_service.evaluate_project") as mock_eval2:
            status2, _, _ = asyncio.run(mon.evaluate_and_record_project(blocked))
        self.assertEqual(status2, "rejected")
        mock_enrich2.assert_not_called()
        mock_eval2.assert_not_called()

    # Card 15.2
    def test_freelancer_profile_v2_includes_updated_cases_and_portfolio_url(self):
        prof = db.get_freelancer_profile()
        self.assertIn("QA/UX", prof["headline"])
        self.assertIn("gabriel-repositorio-iota.vercel.app", prof["portfolio_url"])
        self.assertIn("YOLO", prof["portfolio_cases"])
        self.assertIn("27 módulos", prof["portfolio_cases"])

        block = gemini_service._get_profile_prompt_block()
        self.assertIn("Site Portfólio: https://gabriel-repositorio-iota.vercel.app", block)

    # Card 15.3
    def test_filter_matches_qa_mobile_and_java_while_blocking_non_dev(self):
        pf = ProjectFilter(min_budget=100.0)
        qa_proj = Project(
            id="15301",
            url="https://www.99freelas.com.br/project/qa-15301",
            title="Testes de QA e relatório de bugs em app React Native",
            description="Precisamos de QA para testes funcionais, usabilidade e relatório de bugs em app React Native com backend Java.",
            category="Web, Mobile e Software",
            proposals_count=3,
            budget_min=350.0,
            budget_max=500.0,
        )
        with patch("bot_99freelas.intelligence.gemini.gemini_service.is_configured", return_value=False):
            res = pf.evaluate(qa_proj)
        self.assertTrue(res.accepted)
        self.assertIn("QA & Testes", res.matched_tags)
        self.assertIn("Mobile", res.matched_tags)
        self.assertIn("Java", res.matched_tags)

        # Demanda de design puro continua rejeitada
        design_proj = Project(
            id="15302",
            url="https://www.99freelas.com.br/project/logo-15302",
            title="Criação de logotipo e identidade visual",
            description="Preciso de um logo minimalista e banners para redes sociais.",
            category="Design & Criação",
            proposals_count=2,
            budget_min=300.0,
            budget_max=500.0,
        )
        with patch("bot_99freelas.intelligence.gemini.gemini_service.is_configured", return_value=False):
            res_design = pf.evaluate(design_proj)
        self.assertFalse(res_design.accepted)

    # Card 15.4
    def test_client_recently_online_bonus_and_exclusive_pro_handling(self):
        pf = ProjectFilter(min_budget=100.0)
        self.assertTrue(pf._is_client_recently_online("Online agora"))
        self.assertTrue(pf._is_client_recently_online("há 15 minutos"))
        self.assertTrue(pf._is_client_recently_online("há 2 horas"))
        self.assertFalse(pf._is_client_recently_online("há 3 dias"))

        p_base = Project(
            id="15401",
            url="https://www.99freelas.com.br/project/api-15401",
            title="Integração de API simples",
            description="Preciso integrar duas APIs REST em Python com tratamento de erros e logs claros.",
            category="Web, Mobile e Software",
            proposals_count=8,
            budget_min=200.0,
            budget_max=300.0,
            is_exclusive=True,
            client=ClientProfile(name="João", last_seen="há 4 dias"),
        )
        p_online = p_base.model_copy(
            update={"id": "15402", "client": ClientProfile(name="João", last_seen="há 10 minutos")}
        )
        with patch("bot_99freelas.intelligence.gemini.gemini_service.is_configured", return_value=False):
            r_off = pf.evaluate(p_base)
            r_on = pf.evaluate(p_online)
        self.assertGreater(r_on.score, r_off.score)
        self.assertTrue(any("exclusivo Pro" in w for w in r_off.warnings))

        # Quando skip_exclusive_projects=True, descarta na pré-triagem
        db.save_search_config({"skip_exclusive_projects": True})
        with patch("bot_99freelas.intelligence.gemini.gemini_service.is_configured", return_value=False):
            r_skip = pf.evaluate(p_base)
        self.assertFalse(r_skip.accepted)
        self.assertTrue(any("exclusivo" in r.lower() for r in r_skip.reasons))

    # Card 15.5
    def test_run_single_scan_prioritizes_highest_score_before_quota(self):
        db.save_search_config({"max_connections_per_day": 1, "auto_submit_enabled": False})
        p_low = Project(
            id="15501",
            url="https://www.99freelas.com.br/project/low-15501",
            title="Manutenção em sistema legado PHP",
            description="Preciso corrigir uma tela de cadastro em sistema legado PHP no servidor de testes da empresa.",
            category="Web, Mobile e Software",
            proposals_count=10,
            budget_min=150.0,
            budget_max=200.0,
        )
        p_high = Project(
            id="15502",
            url="https://www.99freelas.com.br/project/high-15502",
            title="Bot WhatsApp e Telegram com Python e IA Gemini",
            description="Preciso criar um bot em Python com FastAPI e agentes de IA Gemini para WhatsApp e Telegram.",
            category="Web, Mobile e Software",
            proposals_count=1,
            budget_min=500.0,
            budget_max=800.0,
            client=ClientProfile(name="Mariana", last_seen="há 3 minutos"),
        )

        mon = FreelasMonitor()
        dispatch_order = []

        async def fake_fetch():
            # p_low vem ANTES no HTML do feed!
            return [p_low, p_high]

        async def fake_dispatch(proj, eval_res):
            dispatch_order.append((proj.id, eval_res.score))
            return "approved"

        async def fake_chat_sync():
            return {"new_client_messages": 0}

        with patch.object(mon, "fetch_latest_projects", side_effect=fake_fetch), \
             patch.object(mon, "prepare_and_dispatch_proposal", side_effect=fake_dispatch), \
             patch("bot_99freelas.crawler.parser.FreelasParser.fetch_and_enrich_project", side_effect=lambda p, **kw: (p, {})), \
             patch("bot_99freelas.intelligence.gemini.gemini_service.is_configured", return_value=False), \
             patch("bot_99freelas.crawler.monitor.telegram_notifier.send_scan_activity_alert"), \
             patch("bot_99freelas.chat.monitor.chat_monitor.sync_and_notify", side_effect=fake_chat_sync):
            asyncio.run(mon.run_single_scan(cycle_label="Teste-15.5"))

        self.assertEqual(len(dispatch_order), 2)
        # Mesmo p_low vindo primeiro no feed, p_high DEVE ser despachado antes!
        self.assertEqual(dispatch_order[0][0], "15502")
        self.assertGreater(dispatch_order[0][1], dispatch_order[1][1])

    # Card 15.6
    def test_analytics_style_ab_exploration_winner_and_deploy_workflow(self):
        # 1. Fase de exploração: sem dados, escolhe primeiro do pool ('equilibrada')
        st1 = analytics_service.recommend_proposal_style()
        self.assertEqual(st1, "equilibrada")

        # Adiciona 1 pendente equilibrada -> próxima exploração escolhe 'direta'
        db._data["proposals"].append({"id": 1, "project_id": "p1", "price": 200.0, "status": "pending_approval", "style": "equilibrada"})
        st2 = analytics_service.recommend_proposal_style()
        self.assertEqual(st2, "direta")

        # 2. Com amostra suficiente (3 envios em dois estilos), vence o estilo com maior taxa de resposta
        db._data["proposals"] = [
            {"id": 1, "project_id": "pa1", "price": 200.0, "status": "sent", "style": "equilibrada"},
            {"id": 2, "project_id": "pa2", "price": 200.0, "status": "sent", "style": "equilibrada"},
            {"id": 3, "project_id": "pa3", "price": 200.0, "status": "sent", "style": "equilibrada"},
            {"id": 4, "project_id": "pb1", "price": 200.0, "status": "sent", "style": "perguntas"},
            {"id": 5, "project_id": "pb2", "price": 200.0, "status": "sent", "style": "perguntas"},
            {"id": 6, "project_id": "pb3", "price": 200.0, "status": "sent", "style": "perguntas"},
        ]
        db._data["tracked_my_proposals"] = {
            "pb1": {"status_label": "Em análise", "messages_count": 3},
            "pb2": {"status_label": "Em análise", "messages_count": 3},
        }
        winner = analytics_service.recommend_proposal_style(min_samples_per_style=3)
        self.assertEqual(winner, "perguntas")

        # 3. Workflow de deploy automático da VPS presente e válido
        wf_path = Path(BASE_DIR) / "deploy" / "github-deploy-vps.yml"
        self.assertTrue(wf_path.exists())
        wf_txt = wf_path.read_text(encoding="utf-8")
        self.assertIn("docker-compose.vps.yml", wf_txt)
        self.assertIn("VPS_SSH_KEY", wf_txt)


if __name__ == "__main__":
    unittest.main()
