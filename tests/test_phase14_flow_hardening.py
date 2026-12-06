"""Testes automatizados das correções de fluxo 24h (CloudSync, Filtro Dev, Analytics e Cancelados)."""

import asyncio
import json
import unittest
from unittest.mock import patch

from bot_99freelas.chat.monitor import ChatMonitor
from bot_99freelas.crawler.monitor import FreelasMonitor
from bot_99freelas.crawler.parser import FreelasParser
from bot_99freelas.crawler.proposals_tracker import MyProposalsTracker
from bot_99freelas.dashboard.analytics import analytics_service
from bot_99freelas.filters.relevance import ProjectFilter
from bot_99freelas.models.project import Project, ClientProfile
from bot_99freelas.storage.cloud_sync import CloudStateSync
from bot_99freelas.storage.db import db


class TestFlow24hHardening(unittest.TestCase):
    def setUp(self):
        self._orig_data = json.loads(json.dumps(db._data))

    def tearDown(self):
        db._data = self._orig_data
        db._save()

    def test_chat_polling_does_not_save_when_conversations_unchanged(self):
        db._data["chat_conversations"] = {}
        db._data["seen_chat_message_ids"] = ["m1", "m2"]
        mon = ChatMonitor()
        mon.processed_message_ids = {"m1", "m2"}

        sample_recent = [
            {
                "conversation_id": "101",
                "message_id": "m1",
                "sender_name": "Ana",
                "project_title": "Bot Python",
                "snippet": "Enviei uma proposta...",
                "sent_by_me": True,
                "read": True,
                "timestamp_ms": 1700000000000,
                "chat_url": "https://www.99freelas.com.br/talk/101",
            },
            {
                "conversation_id": "102",
                "message_id": "m2",
                "sender_name": "Bruno",
                "project_title": "API FastAPI",
                "snippet": "Enviei uma proposta...",
                "sent_by_me": True,
                "read": True,
                "timestamp_ms": 1700000005000,
                "chat_url": "https://www.99freelas.com.br/talk/102",
            },
        ]

        with patch.object(mon.client, "list_recent_conversations", return_value=sample_recent), \
             patch.object(db, "_save") as mock_save:
            # 1ª vez: conversas novas -> salva em lote apenas 1 vez
            asyncio.run(mon.fetch_incoming_messages())
            self.assertEqual(mock_save.call_count, 1)
            first_updated = db._data["chat_conversations"]["101"]["updated_at"]

            # 2ª vez: mesmos dados -> 0 chamadas a db._save() e updated_at preservado
            asyncio.run(mon.fetch_incoming_messages())
            self.assertEqual(mock_save.call_count, 1)
            self.assertEqual(db._data["chat_conversations"]["101"]["updated_at"], first_updated)

            # 3ª vez: refresh_conversations_cache com mesmos dados -> continua 0 saves extras
            mon.refresh_conversations_cache()
            self.assertEqual(mock_save.call_count, 1)

    def test_cloud_sync_deduplicates_identical_payload_pushes(self):
        cs = CloudStateSync(debounce_seconds=0.05)
        payload = {"projects": {"1": {"id": "1", "title": "Bot"}}, "proposals": []}
        with patch.object(cs, "is_enabled", return_value=True), \
             patch.object(cs, "_get_gist_id", return_value=""), \
             patch.object(cs, "_push_repo", return_value=True) as mock_push:
            self.assertTrue(cs.push_now(payload))
            self.assertEqual(mock_push.call_count, 1)

            # Mesmo conteúdo -> skip push sem chamar GitHub API
            self.assertTrue(cs.push_now(payload))
            self.assertEqual(mock_push.call_count, 1)

            # schedule_push com mesmo conteúdo -> nem agenda timer
            cs.schedule_push(payload)
            self.assertIsNone(cs._timer)

            # Conteúdo alterado -> faz novo push
            payload2 = {"projects": {"1": {"id": "1", "title": "Bot v2"}}, "proposals": []}
            self.assertTrue(cs.push_now(payload2))
            self.assertEqual(mock_push.call_count, 2)

    def test_search_queries_inherit_single_category_and_parser_extracts_real_category(self):
        mon = FreelasMonitor()
        targets = mon.build_target_urls({
            "categories": ["web-mobile-e-software"],
            "search_queries": ["python", "ia"],
            "sort_order": "mais-recentes",
            "pages_to_scan": 1,
        })
        urls = [u for _, u in targets]
        self.assertEqual(len(urls), 3)
        for u in urls:
            self.assertIn("categoria=web-mobile-e-software", u)

        html_card = """
        <li class="result-item" data-id="999888">
            <h1 class="title"><a href="/project/videoclipe-ia-999888">Geração de videoclipe com IA</a></h1>
            <p class="item-text information">Fotografia &amp; Audiovisual - Edição de Vídeo | Propostas: <b>4</b></p>
            <div class="item-text description formatted-text">Preciso de um videoclipe musical gerado com IA para minha música.</div>
        </li>
        """
        projs = FreelasParser.parse_projects_page(html_card)
        self.assertEqual(len(projs), 1)
        self.assertEqual(projs[0].category, "Fotografia & Audiovisual")

    def test_filter_blocks_non_dev_ai_video_and_support_before_gemini(self):
        db._data["search_config"] = {
            "categories": ["web-mobile-e-software"],
            "target_keywords": ["python", "ia", "automacao", "api"],
            "blacklist_keywords": ["tcc"],
            "max_proposals": 15,
            "min_budget": 100.0,
        }
        pf = ProjectFilter(max_proposals=15)

        video_ai = Project(
            id="v1",
            url="https://www.99freelas.com.br/project/v1",
            title="Geração de videoclipe com IA",
            description="Quero criar um videoclipe animado usando inteligência artificial para YouTube.",
            category="Web, Mobile e Software",
            proposals_count=3,
            client=ClientProfile(name="Cliente"),
        )
        shopee_support = Project(
            id="v2",
            url="https://www.99freelas.com.br/project/v2",
            title="Assistente virtual para atendimento na Shopee e pedidos",
            description="Responder clientes no chat da Shopee e acompanhar pedidos diariamente.",
            category="Web, Mobile e Software",
            proposals_count=3,
            client=ClientProfile(name="Cliente"),
        )
        real_dev = Project(
            id="v3",
            url="https://www.99freelas.com.br/project/v3",
            title="Automação Python com API e Agente de IA",
            description="Desenvolver script Python integrado a FastAPI e webhook do WhatsApp.",
            category="Web, Mobile e Software",
            proposals_count=2,
            client=ClientProfile(name="Cliente"),
        )

        with patch("bot_99freelas.intelligence.gemini.gemini_service.evaluate_project") as mock_gem, \
             patch("bot_99freelas.intelligence.gemini.gemini_service.is_configured", return_value=True):
            mock_gem.return_value = {"accepted": True, "score": 92.0, "reason": "Excelente fit"}
            r1 = pf.evaluate(video_ai)
            r2 = pf.evaluate(shopee_support)
            self.assertFalse(r1.accepted)
            self.assertEqual(r1.score, 0.0)
            self.assertFalse(r2.accepted)
            self.assertEqual(r2.score, 0.0)
            # Nenhuma chamada ao Gemini para os dois projetos fora de escopo
            self.assertEqual(mock_gem.call_count, 0)

            r3 = pf.evaluate(real_dev)
            self.assertTrue(r3.accepted)
            self.assertEqual(mock_gem.call_count, 1)

    def test_tracker_marks_canceled_distinct_from_rejected_and_skips_noop_save(self):
        db._data["projects"] = {"5001": {"id": "5001", "title": "Bot Python"}}
        db._data["proposals"] = [
            {"id": 1, "project_id": "5001", "price": 350.0, "delivery_days": 2, "proposal_text": "Ok.", "status": "sent"}
        ]
        base_item = {
            "project_id": "5001",
            "project_title": "Bot Python",
            "project_url": "https://www.99freelas.com.br/project/5001",
            "status_code": "",
            "status_label": "Aguardando resposta",
            "sent_date": "06/12/2026",
            "offer_value": 350.0,
            "final_value": 411.76,
            "delivery_text": "2 dias",
            "conversation_id": "9001",
            "chat_url": "https://www.99freelas.com.br/talk/9001",
            "messages_count": 1,
        }
        db._data["tracked_my_proposals"] = {"5001": dict(base_item)}
        tracker = MyProposalsTracker()

        # Sem mudança real -> não chama db._save()
        with patch.object(tracker, "fetch_my_proposals", return_value=[dict(base_item)]), \
             patch.object(db, "_save") as mock_save:
            res_noop = tracker.sync_and_notify()
            self.assertEqual(res_noop["changes"], [])
            self.assertEqual(mock_save.call_count, 0)

        # Cliente cancela projeto -> status local vira "canceled" (não "rejected") e permanece no histórico "sent"
        canceled_item = {**base_item, "status_label": "Projeto Cancelado"}
        with patch.object(tracker, "fetch_my_proposals", return_value=[canceled_item]), \
             patch("bot_99freelas.notifier.telegram.telegram_notifier.send_message_sync", return_value=True):
            res_cancel = tracker.sync_and_notify()
            self.assertEqual(len(res_cancel["changes"]), 1)

        self.assertEqual(db._data["proposals"][0]["status"], "canceled")
        sent_hist = db.get_proposals_history("sent")
        rej_hist = db.get_proposals_history("rejected")
        self.assertEqual(len(sent_hist), 1)
        self.assertEqual(len(rej_hist), 0)

    def test_analytics_does_not_count_freelancer_followup_as_client_reply(self):
        db._data["projects"] = {
            "p_fu": {"id": "p_fu", "title": "Projeto Sem Resposta", "status": "proposal_sent", "proposals_count": 3},
            "p_ok": {"id": "p_ok", "title": "Projeto Respondido", "status": "proposal_sent", "proposals_count": 2},
            "p_can": {"id": "p_can", "title": "Projeto Cancelado", "status": "proposal_sent", "proposals_count": 4},
        }
        db._data["proposals"] = [
            {"id": 1, "project_id": "p_fu", "price": 300.0, "status": "sent"},
            {"id": 2, "project_id": "p_ok", "price": 500.0, "status": "sent"},
            {"id": 3, "project_id": "p_can", "price": 400.0, "status": "canceled"},
        ]
        db._data["tracked_my_proposals"] = {
            "p_fu": {
                "project_id": "p_fu",
                "project_title": "Projeto Sem Resposta",
                "status_label": "Aguardando resposta",
                "offer_value": 300.0,
                "conversation_id": "c_fu",
                "messages_count": 2,  # 1 proposta + 1 follow-up seu!
            },
            "p_ok": {
                "project_id": "p_ok",
                "project_title": "Projeto Respondido",
                "status_label": "Aguardando resposta",
                "offer_value": 500.0,
                "conversation_id": "c_ok",
                "messages_count": 2,
            },
            "p_can": {
                "project_id": "p_can",
                "project_title": "Projeto Cancelado",
                "status_label": "Projeto Cancelado",
                "offer_value": 400.0,
                "conversation_id": "c_can",
                "messages_count": 1,
            },
        }
        db._data["chat_conversations"] = {
            "c_fu": {
                "conversation_id": "c_fu",
                "project_title": "Projeto Sem Resposta",
                "sent_by_me": True,
                "followup_count": 1,
            },
            "c_ok": {
                "conversation_id": "c_ok",
                "project_title": "Projeto Respondido",
                "sent_by_me": False,
            },
            "c_can": {
                "conversation_id": "c_can",
                "project_title": "Projeto Cancelado",
                "sent_by_me": True,
            },
        }

        rep = analytics_service.build_report()
        funnel = rep["funnel"]
        self.assertEqual(funnel["proposals_sent"], 3)
        self.assertEqual(funnel["proposals_canceled"], 1)
        self.assertEqual(funnel["proposals_replied"], 1)
        self.assertEqual(funnel["reply_rate"], 33.3)


if __name__ == "__main__":
    unittest.main()
