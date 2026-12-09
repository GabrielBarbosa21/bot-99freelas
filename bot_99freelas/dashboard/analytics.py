"""Serviço de Analytics de Conversão e Funil Real com Diagnóstico IA (Fase 12 - Card 12.4)."""

from datetime import datetime
from typing import Any, Dict, List, Set

from bot_99freelas.storage.db import db


class ConversionAnalyticsService:
    """Cruza projetos, propostas, /my-proposals e conversas reais para medir o que mais converte."""

    @staticmethod
    def _hour_bucket(iso_str: str) -> str:
        if not iso_str:
            return "Não registrado"
        try:
            h = datetime.fromisoformat(str(iso_str)).hour
            if 6 <= h < 12:
                return "Manhã (06h-12h)"
            if 12 <= h < 18:
                return "Tarde (12h-18h)"
            if 18 <= h < 24:
                return "Noite (18h-00h)"
            return "Madrugada (00h-06h)"
        except Exception:
            return "Não registrado"

    @staticmethod
    def _competition_bucket(count: int) -> str:
        if count <= 5:
            return "0-5 prop. (Baixa)"
        if count <= 15:
            return "6-15 prop. (Média)"
        return "16+ prop. (Alta)"

    @staticmethod
    def _price_bucket(price: float) -> str:
        if price <= 200.0:
            return "Até R$ 200"
        if price <= 500.0:
            return "R$ 201 - R$ 500"
        return "Acima de R$ 500"

    @staticmethod
    def _finalize_breakdown(buckets: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
        rows: List[Dict[str, Any]] = []
        for label, d in buckets.items():
            sent = int(d["sent"])
            replied = int(d["replied"])
            accepted = int(d["accepted"])
            total_val = float(d["total_price"])
            rows.append({
                "label": label,
                "sent": sent,
                "replied": replied,
                "accepted": accepted,
                "reply_rate": round((replied / sent) * 100, 1) if sent > 0 else 0.0,
                "win_rate": round((accepted / sent) * 100, 1) if sent > 0 else 0.0,
                "avg_price": round(total_val / sent, 2) if sent > 0 else 0.0,
            })
        rows.sort(key=lambda r: (r["reply_rate"], r["sent"]), reverse=True)
        return rows

    def build_report(self) -> Dict[str, Any]:
        """Gera relatório consolidado de funil e taxas de conversão."""
        projects = db._data.get("projects", {})
        proposals = db._data.get("proposals", [])
        tracked = db._data.get("tracked_my_proposals", {})
        conversations = db._data.get("chat_conversations", {})

        # Mapeia conversas por ID e por título para distinguir resposta real do cliente vs follow-up do freelancer
        conv_by_id: Dict[str, Dict[str, Any]] = {}
        conv_by_title: Dict[str, Dict[str, Any]] = {}
        replied_project_ids: Set[str] = set()
        replied_titles: Set[str] = set()
        accepted_project_ids: Set[str] = set()

        for cid, conv in conversations.items():
            conv_id_str = str(conv.get("conversation_id") or cid or "").strip()
            pt = (conv.get("project_title") or "").strip().lower()
            if conv_id_str:
                conv_by_id[conv_id_str] = conv
            if pt:
                conv_by_title[pt] = conv
            has_client_reply = (not bool(conv.get("sent_by_me"))) or bool(conv.get("received_at"))
            if pt and has_client_reply:
                replied_titles.add(pt)

        def _tracked_has_client_reply(t: Dict[str, Any]) -> bool:
            st_low = str(t.get("status_label") or "").lower()
            if any(k in st_low for k in ("aceit", "andamento", "contratad", "escolhid")):
                return True
            cid = str(t.get("conversation_id") or "").strip()
            t_title = str(t.get("project_title") or "").strip().lower()
            conv = conv_by_id.get(cid) or (conv_by_title.get(t_title) if t_title else None)
            msgs_cnt = int(t.get("messages_count") or 0)
            if conv is not None:
                if (not bool(conv.get("sent_by_me"))) or bool(conv.get("received_at")):
                    return True
                # Última mensagem foi enviada por você e nenhuma entrada de cliente foi registrada:
                # 1 msg = proposta inicial; 2 msgs com última sua = proposta + 1 follow-up seu (0 msgs do cliente).
                my_followups = int(conv.get("followup_count") or (1 if conv.get("last_followup_sent_at") else 0))
                min_my_msgs = max(2 if msgs_cnt >= 2 else 1, 1 + my_followups)
                return msgs_cnt > min_my_msgs
            # Fallback quando não há registro em chat_conversations
            return msgs_cnt >= 2

        for pid, t in tracked.items():
            st_low = str(t.get("status_label") or "").lower()
            if _tracked_has_client_reply(t):
                replied_project_ids.add(str(pid))
                if t.get("project_title"):
                    replied_titles.add(str(t["project_title"]).strip().lower())
            if any(k in st_low for k in ("aceit", "andamento", "contratad", "escolhid")):
                accepted_project_ids.add(str(pid))
                replied_project_ids.add(str(pid))

        projects_seen = len(projects)
        projects_approved = sum(1 for p in projects.values() if p.get("status") in ("approved", "proposal_sent"))
        pending_count = sum(1 for p in proposals if p.get("status") == "pending_approval")
        rejected_count = sum(1 for p in proposals if p.get("status") == "rejected")
        canceled_count = sum(1 for p in proposals if p.get("status") == "canceled")

        sent_props = [p for p in proposals if p.get("status") in ("sent", "accepted", "completed", "canceled")]

        by_style: Dict[str, Dict[str, Any]] = {}
        by_strategy: Dict[str, Dict[str, Any]] = {}
        by_comp: Dict[str, Dict[str, Any]] = {}
        by_price: Dict[str, Dict[str, Any]] = {}
        by_tag: Dict[str, Dict[str, Any]] = {}
        by_hour: Dict[str, Dict[str, Any]] = {}

        def _acc(bucket_map: Dict[str, Dict[str, Any]], key: str, is_rep: bool, is_acc: bool, price: float) -> None:
            entry = bucket_map.setdefault(key, {"sent": 0, "replied": 0, "accepted": 0, "total_price": 0.0})
            entry["sent"] += 1
            if is_rep:
                entry["replied"] += 1
            if is_acc:
                entry["accepted"] += 1
            entry["total_price"] += price

        replied_total = 0
        accepted_total = 0
        sent_value_sum = 0.0
        won_value_sum = 0.0

        for p in sent_props:
            pid = str(p.get("project_id") or "")
            proj = projects.get(pid, {})
            title_low = (proj.get("title") or "").strip().lower()
            price = float(p.get("price") or 0.0)
            sent_value_sum += price

            is_accepted = p.get("status") in ("accepted", "completed") or pid in accepted_project_ids
            is_replied = is_accepted or (pid in replied_project_ids) or (bool(title_low) and title_low in replied_titles)

            if is_replied:
                replied_total += 1
            if is_accepted:
                accepted_total += 1
                won_value_sum += price

            style_key = str(p.get("style") or "equilibrada").capitalize()
            strat_key = str(p.get("pricing_strategy") or "conquista").capitalize()
            comp_cnt = int(
                p.get("initial_proposals_count")
                if p.get("initial_proposals_count") is not None
                else proj.get("proposals_count") or 0
            )
            comp_key = self._competition_bucket(comp_cnt)
            price_key = self._price_bucket(price)
            hour_key = self._hour_bucket(p.get("approved_at") or p.get("created_at") or "")

            _acc(by_style, style_key, is_replied, is_accepted, price)
            _acc(by_strategy, strat_key, is_replied, is_accepted, price)
            _acc(by_comp, comp_key, is_replied, is_accepted, price)
            _acc(by_price, price_key, is_replied, is_accepted, price)
            _acc(by_hour, hour_key, is_replied, is_accepted, price)

            tags = proj.get("matched_tags") or []
            for t in tags[:3]:
                _acc(by_tag, str(t), is_replied, is_accepted, price)

        # Inclui propostas sincronizadas de /my-proposals que não estejam no histórico local
        local_sent_pids = {str(p.get("project_id") or "") for p in sent_props}
        extra_tracked_sent = 0
        for pid, t in tracked.items():
            if str(pid) in local_sent_pids:
                continue
            extra_tracked_sent += 1
            val = float(t.get("offer_value") or 0.0)
            sent_value_sum += val
            st_low = str(t.get("status_label") or "").lower()
            is_acc = any(k in st_low for k in ("aceit", "andamento", "contratad", "escolhid"))
            t_title = str(t.get("project_title") or "").strip().lower()
            is_rep = is_acc or _tracked_has_client_reply(t) or (bool(t_title) and t_title in replied_titles)
            if is_rep:
                replied_total += 1
            if is_acc:
                accepted_total += 1
                won_value_sum += val
            _acc(by_price, self._price_bucket(val), is_rep, is_acc, val)

        total_sent = len(sent_props) + extra_tracked_sent
        approval_rate = round((projects_approved / projects_seen) * 100, 1) if projects_seen > 0 else 0.0
        reply_rate = round((replied_total / total_sent) * 100, 1) if total_sent > 0 else 0.0
        win_rate = round((accepted_total / total_sent) * 100, 1) if total_sent > 0 else 0.0
        avg_ticket_sent = round(sent_value_sum / total_sent, 2) if total_sent > 0 else 0.0
        avg_ticket_won = round(won_value_sum / accepted_total, 2) if accepted_total > 0 else 0.0

        style_rows = self._finalize_breakdown(by_style)
        strat_rows = self._finalize_breakdown(by_strategy)
        comp_rows = self._finalize_breakdown(by_comp)
        price_rows = self._finalize_breakdown(by_price)
        tag_rows = self._finalize_breakdown(by_tag)[:6]
        hour_rows = self._finalize_breakdown(by_hour)

        insights: List[str] = []
        if total_sent == 0:
            insights.append("Ainda não há propostas enviadas suficientes — envie as primeiras oportunidades com ≤5 concorrentes para calibrar o funil.")
        else:
            insights.append(f"Taxa de resposta atual no chat: {reply_rate:.1f}% ({replied_total} de {total_sent} propostas enviadas).")
            if comp_rows:
                best_comp = comp_rows[0]
                insights.append(f"Melhor faixa de concorrência: {best_comp['label']} ({best_comp['reply_rate']:.1f}% de resposta em {best_comp['sent']} envio(s)).")
            if style_rows:
                best_st = style_rows[0]
                insights.append(f"Estilo com maior retorno: {best_st['label']} ({best_st['reply_rate']:.1f}% de resposta).")
            if reply_rate < 15.0 and total_sent >= 5:
                insights.append("Dica rápida: priorize projetos recém-publicados (<30 min) com ≤5 concorrentes e use o modo Conquista + estilo Perguntas.")

        return {
            "funnel": {
                "projects_seen": projects_seen,
                "projects_approved": projects_approved,
                "proposals_pending": pending_count,
                "proposals_sent": total_sent,
                "proposals_replied": replied_total,
                "proposals_accepted": accepted_total,
                "proposals_canceled": canceled_count,
                "proposals_rejected": rejected_count,
                "approval_rate": approval_rate,
                "reply_rate": reply_rate,
                "win_rate": win_rate,
                "avg_ticket_sent": avg_ticket_sent,
                "avg_ticket_won": avg_ticket_won,
                "total_revenue": round(won_value_sum, 2),
                "active_conversations": len(conversations),
            },
            "breakdowns": {
                "by_style": style_rows,
                "by_strategy": strat_rows,
                "by_competition": comp_rows,
                "by_price_tier": price_rows,
                "by_tag": tag_rows,
                "by_hour": hour_rows,
            },
            "insights": insights,
            "generated_at": datetime.now().strftime("%d/%m %H:%M"),
        }

    def recommend_proposal_style(
        self,
        min_samples_per_style: int = 3,
        default_style: str = "equilibrada",
    ) -> str:
        """Escolhe o melhor estilo de proposta via Analytics real ou rotação A/B controlada (Card 15.6)."""
        valid_styles = ("equilibrada", "direta", "perguntas", "tecnica")
        explore_pool = ("equilibrada", "direta", "perguntas")

        try:
            cfg = db.get_search_config() if db else {}
            if not bool(cfg.get("ab_style_testing", True)):
                return default_style
        except Exception:
            pass

        report = self.build_report()
        by_style = report.get("breakdowns", {}).get("by_style", [])
        counts_by_style: Dict[str, int] = {s: 0 for s in explore_pool}
        qualified: List[Dict[str, Any]] = []

        for row in by_style:
            key = str(row.get("label") or "").strip().lower()
            if key not in valid_styles:
                continue
            sent_n = int(row.get("sent") or 0)
            if key in counts_by_style:
                counts_by_style[key] = sent_n
            if sent_n >= min_samples_per_style:
                qualified.append({
                    "style": key,
                    "sent": sent_n,
                    "reply_rate": float(row.get("reply_rate") or 0.0),
                    "win_rate": float(row.get("win_rate") or 0.0),
                })

        # Se já temos amostra relevante em pelo menos 2 estilos e algum gerou retorno, prioriza o vencedor
        if len(qualified) >= 2:
            qualified.sort(key=lambda r: (r["win_rate"], r["reply_rate"], r["sent"]), reverse=True)
            if qualified[0]["reply_rate"] > 0 or qualified[0]["win_rate"] > 0:
                return qualified[0]["style"]

        # Fase de exploração A/B: escolhe o estilo menos testado (considerando também pendentes)
        for p in db._data.get("proposals", []):
            if p.get("status") == "pending_approval":
                st = str(p.get("style") or "").strip().lower()
                if st in counts_by_style:
                    counts_by_style[st] += 1

        least_used = min(explore_pool, key=lambda s: counts_by_style.get(s, 0))
        return least_used

    def generate_diagnosis(self) -> Dict[str, Any]:
        """Gera diagnóstico estratégico com Gemini AI (com fallback analítico garantido)."""
        report = self.build_report()
        used_gemini = False
        diagnosis = ""
        try:
            from bot_99freelas.intelligence.gemini import gemini_service
            from bot_99freelas.proposals.generator import strip_markdown_for_99freelas
            if gemini_service.is_configured():
                ai_diag = gemini_service.generate_conversion_diagnosis({
                    "funnel": report["funnel"],
                    "breakdowns": report["breakdowns"],
                })
                if ai_diag and len(ai_diag.strip()) >= 25:
                    diagnosis = strip_markdown_for_99freelas(ai_diag)
                    used_gemini = True
        except Exception:
            pass

        if not diagnosis:
            diagnosis = "\n".join(f"- {line}" for line in report["insights"])

        return {
            "success": True,
            "used_gemini": used_gemini,
            "diagnosis": diagnosis,
            "report": report,
        }


analytics_service = ConversionAnalyticsService()
