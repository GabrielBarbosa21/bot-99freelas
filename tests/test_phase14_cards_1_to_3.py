"""Testes automatizados dos Cards 14.1 (#54), 14.2 (#55) e 14.3 (#56) da Fase 14."""

import asyncio
import json
import unittest
from unittest.mock import patch, AsyncMock

from bot_99freelas.models.project import Project, ClientProfile, compute_client_quality_badge
from bot_99freelas.crawler.parser import FreelasParser
from bot_99freelas.filters.relevance import ProjectFilter
from bot_99freelas.storage.db import db
from bot_99freelas.chat.monitor import ChatMonitor
from bot_99freelas.chat.models import ChatMessage
from bot_99freelas.intelligence.gemini import GeminiService
from bot_99freelas.notifier.telegram import telegram_notifier
from bot_99freelas.proposals.generator import GeneratedProposal
from bot_99freelas.dashboard.templates import DASHBOARD_HTML_TEMPLATE


class TestCard141ClientQuality(unittest.TestCase):
    """Card 14.1 (#54): Qualidade do Cliente no Score, Persistência, Feed Web e Telegram."""

    def setUp(self):
        self._orig_data = json.loads(json.dumps(db._data))
        db._data = {"projects": {}, "proposals": [], "daily_connections": {}}

    def tearDown(self):
        db._data = self._orig_data

    def test_parser_extracts_paid_projects_rating_reviews_and_last_seen(self):
        html = """
        <html>
          <h1 class="project-title">Automação Python para ERP</h1>
          <div class="formatted-text">Preciso automatizar notas e relatórios em Python com FastAPI.</div>
          <table>
            <tr><th>Projetos publicados</th><td>8</td></tr>
            <tr><th>Projetos pagos</th><td>6</td></tr>
            <tr><th>Último acesso</th><td>há 12 minutos</td></tr>
          </table>
          <span data-score="4.9"></span> (6 avaliações)
        </html>
        """
        details = FreelasParser.parse_project_detail_page(html)
        self.assertEqual(details["client_projects_published"], 8)
        self.assertEqual(details["client_projects_awarded"], 6)
        self.assertEqual(details["client_rating"], 4.9)
        self.assertEqual(details["client_reviews_count"], 6)
        self.assertEqual(details["client_last_seen"], "há 12 minutos")

    def test_score_bonuses_good_buyer_and_penalizes_ghost_client(self):
        pf = ProjectFilter()
        good_proj = Project(
            id="p-good",
            url="https://www.99freelas.com.br/project/good-1",
            title="Script Python de Automação de Relatórios",
            description="Preciso de um script Python para automatizar planilhas Excel e enviar via API REST diariamente.",
            category="Web, Mobile e Software",
            proposals_count=8,
            client=ClientProfile(
                name="Carlos",
                projects_published=5,
                projects_awarded=4,
                rating=4.9,
                reviews_count=4,
                last_seen="há 15 minutos",
            ),
        )
        ghost_proj = good_proj.model_copy(
            update={
                "id": "p-ghost",
                "client": ClientProfile(
                    name="Fantasma",
                    projects_published=6,
                    projects_awarded=0,
                    rating=None,
                    last_seen="há 10 dias",
                ),
            }
        )

        res_good = pf.evaluate(good_proj, use_ai=False)
        res_ghost = pf.evaluate(ghost_proj, use_ai=False)
        res_ghost_force = pf.evaluate(ghost_proj, force_ai=True, use_ai=False)

        self.assertTrue(res_good.accepted)
        self.assertGreater(res_good.score, 90.0)
        self.assertTrue(any("Bom pagador" in r for r in res_good.reasons))
        self.assertTrue(any("ativo recentemente" in r for r in res_good.reasons))

        self.assertFalse(res_ghost.accepted)
        self.assertEqual(res_ghost.score, 25.0)
        self.assertLess(res_ghost_force.score, res_good.score)
        self.assertTrue(any("baixa contratação" in w.lower() for w in res_ghost_force.warnings))

    def test_db_persists_client_quality_and_renders_in_telegram_and_web_template(self):
        db.record_project(
            project_id="99141",
            url="https://www.99freelas.com.br/project/teste-99141",
            title="API FastAPI + Bot Telegram",
            budget_min=600.0,
            budget_max=900.0,
            proposals_count=3,
            client_name="Mariana",
            score=92.0,
            status="approved",
            reasons="Stack Sniper Python",
            description="Integração completa de API REST em FastAPI com Telegram.",
            client_last_seen="há 5 minutos",
            client_projects_published=4,
            client_projects_awarded=3,
            client_rating=4.8,
            client_reviews_count=3,
        )
        saved = db.get_project("99141")
        self.assertEqual(saved["client_projects_published"], 4)
        self.assertEqual(saved["client_projects_awarded"], 3)
        self.assertEqual(saved["client_hiring_rate"], 75.0)
        self.assertEqual(saved["client_quality"]["tier"], "ouro")
        self.assertIn("Bom pagador", saved["client_quality"]["label"])

        rebuilt = db.build_project_from_dict(saved, project_id="99141")
        self.assertEqual(rebuilt.client.projects_published, 4)
        self.assertEqual(rebuilt.client.projects_awarded, 3)
        self.assertEqual(rebuilt.client.rating, 4.8)
        self.assertEqual(rebuilt.client.last_seen, "há 5 minutos")

        # Selo aparece na mensagem de proposta e detalhe do Telegram
        msg = telegram_notifier.format_proposal_message(
            title=rebuilt.title,
            client_name=rebuilt.client.name,
            budget_min=rebuilt.budget_min,
            budget_max=rebuilt.budget_max,
            proposals_count=rebuilt.proposals_count,
            price=450.0,
            delivery_days=3,
            proposal_text="Proposta de teste",
            prop_id=1,
            score=92.0,
            client_quality=rebuilt.client.quality_badge,
        )
        self.assertIn("Bom pagador (75%)", msg)
        self.assertIn("há 5 minutos", msg)

        detail_txt, _ = telegram_notifier._build_project_detail_response("99141")
        self.assertIn("Bom pagador (75%)", detail_txt)

        # Selo presente no template web do Feed
        self.assertIn("formatClientQualityBadge", DASHBOARD_HTML_TEMPLATE)

        badge_risk = compute_client_quality_badge(projects_published=5, projects_awarded=0)
        self.assertEqual(badge_risk["tier"], "risco")


class TestCard142FullChatContext(unittest.TestCase):
    """Card 14.2 (#55): Chat IA com Briefing + Proposta Enviada + Botões Rápidos no Alerta."""

    def setUp(self):
        self._orig_data = json.loads(json.dumps(db._data))
        db._data = {"projects": {}, "proposals": [], "daily_connections": {}, "chat_conversations": {}}

    def tearDown(self):
        db._data = self._orig_data

    def test_smart_reply_injects_full_briefing_and_sent_proposal_into_gemini(self):
        db.record_project(
            project_id="5501",
            url="https://www.99freelas.com.br/project/crm-bot-5501",
            title="Bot WhatsApp para CRM",
            budget_min=500.0,
            budget_max=1000.0,
            proposals_count=4,
            client_name="Roberto",
            score=88.0,
            status="proposal_sent",
            reasons="Stack Sniper Bots",
            description="Briefing completo: integrar webhook Evolution API com Pipedrive e enviar alerta no Telegram.",
            skills_required=["Python", "FastAPI", "Webhooks"],
        )
        db.record_proposal(
            project_id="5501",
            price=680.0,
            delivery_days=4,
            proposal_text="Oi Roberto! Posso integrar o webhook da Evolution API ao Pipedrive em 4 dias úteis com 7 dias de suporte.",
            status="sent",
        )
        db._data["tracked_my_proposals"] = {
            "5501": {
                "project_id": "5501",
                "conversation_id": "88991",
                "project_title": "Bot WhatsApp para CRM",
                "offer_value": 680.0,
                "status_label": "Em aberto",
            }
        }

        monitor = ChatMonitor()
        msg = ChatMessage(
            id="m-5501",
            project_id="88991",
            conversation_id="88991",
            project_title="Bot WhatsApp para CRM",
            sender_name="Roberto",
            text="Esse valor inclui integração com Pipedrive e prazo de entrega?",
            is_client=True,
        )

        captured = {}

        def fake_answer(m, project=None, history=None, proposal_context=None):
            captured["project"] = project
            captured["proposal_context"] = proposal_context
            return "Oi Roberto! Sim, já inclui a integração com Pipedrive no prazo de 4 dias úteis."

        from bot_99freelas.intelligence.gemini import gemini_service
        with patch.object(gemini_service, "is_configured", return_value=True), \
             patch.object(gemini_service, "answer_client_message", side_effect=fake_answer):
            reply, used_ai = monitor._generate_smart_reply(msg)

        self.assertTrue(used_ai)
        self.assertIn("Pipedrive", reply)
        self.assertIn("Evolution API", captured["project"].description)
        self.assertEqual(captured["proposal_context"]["price"], 680.0)
        self.assertEqual(captured["proposal_context"]["delivery_days"], 4)
        self.assertIn("Evolution API ao Pipedrive", captured["proposal_context"]["proposal_text"])

    def test_gemini_answer_client_message_builds_prompt_with_proposal_context(self):
        svc = GeminiService(api_key="fake-key", model="gemini-2.5-flash-lite")
        proj = Project(
            id="5502",
            url="https://www.99freelas.com.br/project/5502",
            title="Painel React + FastAPI",
            description="Briefing detalhado: dashboard com gráficos financeiros e login JWT.",
            category="Web, Mobile e Software",
            skills_required=["React", "FastAPI"],
        )
        msg = ChatMessage(
            id="m-2",
            project_id="5502",
            conversation_id="99123",
            project_title=proj.title,
            sender_name="Ana",
            text="Vocês fazem login JWT no mesmo prazo?",
            is_client=True,
        )
        proposal_ctx = {
            "price": 750.0,
            "delivery_days": 5,
            "proposal_text": "Oi Ana! Entrego o painel React + FastAPI com login JWT em 5 dias úteis.",
        }

        with patch.object(svc, "call_gemini", return_value="Oi Ana! Sim, login JWT já está incluso nos 5 dias úteis.") as mock_call:
            res = svc.answer_client_message(msg, project=proj, proposal_context=proposal_ctx)

        self.assertIn("5 dias", res)
        called_prompt = mock_call.call_args.kwargs["prompt"]
        called_sys = mock_call.call_args.kwargs["system_instruction"]
        self.assertIn("Briefing detalhado: dashboard com gráficos financeiros", called_prompt)
        self.assertIn("R$ 750.00", called_prompt)
        self.assertIn("5 dia(s) úteis", called_prompt)
        self.assertIn("Texto da Proposta Enviada", called_prompt)
        self.assertIn("CONSISTÊNCIA ABSOLUTA COM A PROPOSTA", called_sys)

    def test_incoming_telegram_chat_alert_includes_mini_scope_and_extra_scope_buttons(self):
        monitor = ChatMonitor()
        msg = ChatMessage(
            id="m-alert-1",
            project_id="77889",
            conversation_id="77889",
            project_title="Sistema Web Python",
            sender_name="Lucas",
            text="Podemos incluir um app mobile junto?",
            is_client=True,
            chat_url="https://www.99freelas.com.br/talk/77889",
        )
        sent_calls = []

        async def fake_send(text, reply_markup=None, **kwargs):
            sent_calls.append((text, reply_markup))
            return True

        with patch.object(monitor.client, "get_conversation_messages", return_value=[]), \
             patch.object(telegram_notifier, "send_message", side_effect=fake_send):
            asyncio.run(monitor.handle_message(msg))

        self.assertEqual(len(sent_calls), 1)
        kb_json = json.dumps(sent_calls[0][1], ensure_ascii=False)
        self.assertIn("📋 Mini-Escopo", kb_json)
        self.assertIn("chat_close:77889:mini_scope:0", kb_json)
        self.assertIn("🛡️ Orçar Extra", kb_json)
        self.assertIn("chat_close:77889:extra_scope:0", kb_json)


class TestCard143FewShotLearningAndDiscardReason(unittest.TestCase):
    """Card 14.3 (#56): Aprendizado Few-Shot com Aprovações/Descartes + Motivo Rápido no Telegram."""

    def setUp(self):
        self._orig_data = json.loads(json.dumps(db._data))
        db._data = {"projects": {}, "proposals": [], "daily_connections": {}}

    def tearDown(self):
        db._data = self._orig_data

    def test_db_collects_last_5_approved_and_5_manual_rejected_examples(self):
        for i in range(1, 8):
            db.record_project(
                project_id=f"app-{i}",
                url=f"https://www.99freelas.com.br/project/app-{i}",
                title=f"Automação Python #{i}",
                budget_min=400.0,
                budget_max=800.0,
                proposals_count=3,
                client_name="Cliente A",
                score=85.0,
                status="proposal_sent",
                reasons="Python",
                matched_tags=["Python", "Automação"],
            )
            db.record_proposal(
                project_id=f"app-{i}",
                price=500.0,
                delivery_days=3,
                proposal_text="Proposta",
                status="sent",
            )

        for i in range(1, 7):
            db.record_project(
                project_id=f"rej-{i}",
                url=f"https://www.99freelas.com.br/project/rej-{i}",
                title=f"Loja Wordpress #{i}",
                budget_min=80.0,
                budget_max=120.0,
                proposals_count=12,
                client_name="Cliente B",
                score=55.0,
                status="approved",
                reasons="Web",
            )
            pid = db.record_proposal(
                project_id=f"rej-{i}",
                price=100.0,
                delivery_days=2,
                proposal_text="Proposta",
                status="pending_approval",
            )
            db.reject_proposal(pid, reason="Fora da área" if i % 2 == 0 else "Orçamento baixo")

        # Descarte automático por concorrência saturada deve ser ignorado no few-shot manual
        db.record_project(
            project_id="sat-1",
            url="https://www.99freelas.com.br/project/sat-1",
            title="Projeto Saturado Auto",
            budget_min=500.0,
            budget_max=900.0,
            proposals_count=40,
            client_name="Cliente C",
            score=75.0,
            status="approved",
            reasons="Python",
        )
        sat_pid = db.record_proposal("sat-1", 400.0, 2, "Prop", status="pending_approval")
        db.reject_proposal(sat_pid, reason="Concorrência saturada (40 > 15 propostas)")

        examples = db.get_learning_examples(max_approved=5, max_rejected=5)
        self.assertEqual(len(examples["approved"]), 5)
        self.assertEqual(len(examples["rejected"]), 5)
        # Mais recentes primeiro
        self.assertEqual(examples["approved"][0]["title"], "Automação Python #7")
        self.assertEqual(examples["rejected"][0]["title"], "Loja Wordpress #6")
        self.assertFalse(any("Saturado" in e["title"] for e in examples["rejected"]))

    def test_evaluate_project_injects_few_shot_examples_into_gemini_prompt(self):
        db.record_project(
            project_id="fs-ok",
            url="https://www.99freelas.com.br/project/fs-ok",
            title="Scraper Playwright com FastAPI",
            budget_min=700.0,
            budget_max=1000.0,
            proposals_count=2,
            client_name="João",
            score=90.0,
            status="proposal_sent",
            reasons="Python",
            matched_tags=["Python", "Web Scraping"],
        )
        db.record_proposal("fs-ok", 600.0, 3, "Proposta OK", status="sent")

        db.record_project(
            project_id="fs-no",
            url="https://www.99freelas.com.br/project/fs-no",
            title="Ajuste tema Elementor urgente",
            budget_min=100.0,
            budget_max=150.0,
            proposals_count=9,
            client_name="Maria",
            score=52.0,
            status="approved",
            reasons="Web",
        )
        rej_id = db.record_proposal("fs-no", 120.0, 2, "Prop", status="pending_approval")
        db.reject_proposal(rej_id, reason="Fora da área")

        svc = GeminiService(api_key="fake-key", model="gemini-2.5-flash-lite")
        target_proj = Project(
            id="fs-target",
            url="https://www.99freelas.com.br/project/fs-target",
            title="Automação Playwright para coleta de notas",
            description="Preciso coletar notas em portal web usando Python e Playwright.",
            category="Web, Mobile e Software",
        )

        mock_resp = json.dumps({"accepted": True, "score": 91.0, "reason": "Alinhado ao histórico"})
        with patch.object(svc, "call_gemini", return_value=mock_resp) as mock_call:
            res = svc.evaluate_project(target_proj)

        self.assertTrue(res["accepted"])
        sys_prompt = mock_call.call_args.kwargs["system_instruction"]
        self.assertIn("APRENDIZADO FEW-SHOT", sys_prompt)
        self.assertIn("Scraper Playwright com FastAPI", sys_prompt)
        self.assertIn("Ajuste tema Elementor urgente", sys_prompt)
        self.assertIn("Fora da área", sys_prompt)

    def test_telegram_reject_offers_quick_reasons_and_saves_selected_reason(self):
        db.record_project(
            project_id="tg-rej-1",
            url="https://www.99freelas.com.br/project/tg-rej-1",
            title="Site institucional Wix",
            budget_min=150.0,
            budget_max=200.0,
            proposals_count=6,
            client_name="Pedro",
            score=60.0,
            status="approved",
            reasons="Web",
        )
        prop_id = db.record_proposal("tg-rej-1", 180.0, 2, "Texto teste", status="pending_approval")

        telegram_notifier.save_config({"chat_id": "12345", "bot_token": "tok", "enabled": True})
        edited_calls = []

        def fake_edit(chat_id, msg_id, text, reply_markup=None, **kwargs):
            edited_calls.append((text, reply_markup))
            return True

        with patch.object(telegram_notifier, "answer_callback_query", return_value=True), \
             patch.object(telegram_notifier, "edit_message_text", side_effect=fake_edit):
            # 1. Clica em Descartar -> descarta imediatamente e oferece botões de motivo rápido
            res1 = telegram_notifier._handle_callback("cq1", "12345", 101, f"reject:{prop_id}")
            self.assertTrue(res1["rejected"])
            kb1 = json.dumps(edited_calls[0][1], ensure_ascii=False)
            self.assertIn(f"reject_reason:{prop_id}:fora_area", kb1)
            self.assertIn(f"reject_reason:{prop_id}:orcamento_baixo", kb1)
            self.assertIn(f"reject_reason:{prop_id}:cliente_ruim", kb1)

            # 2. Clica em "Orçamento baixo" -> persiste motivo no banco para aprendizado IA
            res2 = telegram_notifier._handle_callback("cq2", "12345", 101, f"reject_reason:{prop_id}:orcamento_baixo")
            self.assertTrue(res2["ok"])
            self.assertEqual(res2["reason"], "Orçamento baixo")

        prop_saved = next(p for p in db._data["proposals"] if p["id"] == prop_id)
        self.assertEqual(prop_saved["status"], "rejected")
        self.assertEqual(prop_saved["rejection_reason"], "Orçamento baixo")


if __name__ == "__main__":
    unittest.main()
