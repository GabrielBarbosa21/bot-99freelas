"""Serviço de cálculo de métricas de faturamento e conversão (Card 4.1 & 4.3)."""

from typing import Dict, Any
from bot_99freelas.dashboard.models import DashboardMetrics
from bot_99freelas.storage.db import db
from bot_99freelas.config import settings


class DashboardService:
    """Calcula indicadores de faturamento acumulado, taxa de conversão e conexões."""

    def calculate_metrics(self) -> DashboardMetrics:
        proposals = db._data.get("proposals", [])

        # Conta apenas propostas efetivamente enviadas (exclui rascunhos/pendentes e descartadas) - Card 16.3
        sent_props = [
            p for p in proposals
            if p.get("status") in ("sent", "accepted", "completed", "canceled")
        ]
        sent_count = len(sent_props)

        # Propostas aceitas/concluídas
        accepted_props = [p for p in proposals if p.get("status") in ("accepted", "completed")]
        accepted_count = len(accepted_props)

        # Faturamento acumulado dos projetos aceitos/entregues
        total_revenue = sum(float(p.get("price", 0.0)) for p in accepted_props)

        # Pipeline em aberto (propostas enviadas ou aguardando aprovação)
        pipeline_props = [p for p in proposals if p.get("status") in ("pending_approval", "sent")]
        pipeline_value = sum(float(p.get("price", 0.0)) for p in pipeline_props)

        # Taxa de conversão real sobre propostas enviadas
        conversion_rate = round((accepted_count / sent_count * 100), 1) if sent_count > 0 else 0.0

        used_today = db.get_today_connections_used()
        max_today = db.get_max_connections_per_day()
        remaining_today = max(0, max_today - used_today)

        projects = list(db._data.get("projects", {}).values())
        projects_seen = len(projects)
        projects_approved = sum(1 for p in projects if p.get("status") in ("approved", "proposal_sent"))
        projects_rejected = sum(1 for p in projects if p.get("status") == "rejected")
        approval_rate = round((projects_approved / projects_seen * 100), 1) if projects_seen > 0 else 0.0

        return DashboardMetrics(
            proposals_sent_count=sent_count,
            accepted_projects_count=accepted_count,
            conversion_rate_percent=conversion_rate,
            total_revenue_earned=round(total_revenue, 2),
            pipeline_value=round(pipeline_value, 2),
            connections_used_today=used_today,
            connections_remaining_today=remaining_today,
            projects_seen_count=projects_seen,
            projects_approved_count=projects_approved,
            projects_rejected_count=projects_rejected,
            approval_rate_percent=approval_rate,
        )


dashboard_service = DashboardService()
