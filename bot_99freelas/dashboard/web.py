"""Servidor Web do Painel de Controle Unificado com Monitor 24h, Terminal ao Vivo e Login Integrado (Fase 5+ e Fase 6)."""

import os
import hmac
import json
import signal
import logging
import webbrowser
import threading
from typing import Optional
from http.server import HTTPServer, ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

from bot_99freelas.config import settings

from bot_99freelas.dashboard.service import dashboard_service
from bot_99freelas.dashboard.kanban import kanban_manager
from bot_99freelas.dashboard.models import TaskStatus
from bot_99freelas.crawler.controller import monitor_controller
from bot_99freelas.crawler.browser_login import login_manager
from bot_99freelas.storage.db import db
from bot_99freelas.dashboard.auth import (
    LOGIN_HTML_TEMPLATE,
    SESSION_COOKIE_NAME,
    SESSION_TTL_SECONDS,
    is_request_authenticated,
    generate_session_token,
    validate_credentials,
    check_rate_limit,
    record_failed_login,
    clear_failed_login,
    extract_client_ip,
    is_https_request,
)
from bot_99freelas.dashboard.templates import DASHBOARD_HTML_TEMPLATE

logger = logging.getLogger("WebDashboard")

HTML_TEMPLATE = DASHBOARD_HTML_TEMPLATE


class DashboardRequestHandler(BaseHTTPRequestHandler):
    """Manipulador de requisições do Dashboard Web Unificado."""

    def log_message(self, format, *args):
        # Desativa logs HTTP de acesso no terminal
        pass

    def _send_json(self, data: dict, status: int = 200, headers: Optional[dict] = None) -> None:
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Access-Control-Allow-Origin", "*")
        if headers:
            for k, v in headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(payload)

    def _send_html(self, html: str, status: int = 200, headers: Optional[dict] = None) -> None:
        payload = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        if headers:
            for k, v in headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(payload)

    def _redirect(self, location: str, headers: Optional[dict] = None) -> None:
        self.send_response(302)
        self.send_header("Location", location)
        if headers:
            for k, v in headers.items():
                self.send_header(k, v)
        self.end_headers()

    def do_OPTIONS(self) -> None:
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        # Healthcheck público para Render, Docker, UptimeRobot e monitoramento de nuvem (Card 7.2)
        if path in ("/health", "/api/health"):
            health = monitor_controller.get_health()
            http_status = 503 if health.get("status") == "degraded" else 200
            self._send_json(health, status=http_status)
            return

        if path == "/login":
            if is_request_authenticated(self.headers):
                self._redirect("/")
                return
            self._send_html(LOGIN_HTML_TEMPLATE)
            return

        if path == "/logout":
            cookie_hdr = f"{SESSION_COOKIE_NAME}=; Path=/; Expires=Thu, 01 Jan 1970 00:00:00 GMT; HttpOnly; SameSite=Lax"
            self._redirect("/login", {"Set-Cookie": cookie_hdr})
            return

        # Checagem de autenticação para todas as demais rotas (Card 6.1)
        if not is_request_authenticated(self.headers):
            if path.startswith("/api/"):
                self._send_json({"error": "Acesso não autorizado. Faça login primeiro.", "authenticated": False}, 401)
            else:
                self._redirect("/login")
            return

        if path == "/":
            self._send_html(HTML_TEMPLATE)

        elif path == "/api/metrics":
            metrics = dashboard_service.calculate_metrics()
            self._send_json(metrics.model_dump())

        elif path == "/api/kanban":
            columns = kanban_manager.get_board_columns()
            serializable = {
                k: [t.model_dump() for t in v] for k, v in columns.items()
            }
            self._send_json(serializable)

        elif path == "/api/projects":
            projs_dict = db._data.get("projects", {})
            projs_list = list(projs_dict.values())
            projs_list.reverse()
            self._send_json(projs_list)

        elif path == "/api/monitor/status":
            self._send_json(monitor_controller.get_status())

        elif path == "/api/monitor/logs":
            self._send_json({"logs": monitor_controller.get_logs()})

        elif path == "/api/auth/status":
            self._send_json(login_manager.get_status())

        elif path == "/api/ai/status":
            from bot_99freelas.intelligence.gemini import gemini_service
            self._send_json({
                "configured": gemini_service.is_configured(),
                "model": gemini_service.model,
                "api_version": gemini_service.api_version,
                "has_key": bool(gemini_service.get_api_key()),
                "last_error": gemini_service.last_error or "",
                "source": "env" if os.getenv("GEMINI_API_KEY") else "file",
            })

        elif path == "/api/proposals/pending":
            self._send_json(db.get_pending_proposals())

        elif path == "/api/proposals/history":
            from urllib.parse import parse_qs
            qs = parse_qs(parsed.query)
            st_filter = (qs.get("status") or ["all"])[0].strip().lower()
            if st_filter not in ("all", "sent", "rejected", "pending"):
                st_filter = "all"
            self._send_json(db.get_proposals_history(None if st_filter == "all" else st_filter))

        elif path == "/api/search/config":
            self._send_json(db.get_search_config())

        elif path == "/api/whatsapp/config":
            from bot_99freelas.notifier.whatsapp import whatsapp_service
            self._send_json(whatsapp_service.get_public_config())

        elif path == "/api/telegram/config":
            from bot_99freelas.notifier.telegram import telegram_notifier
            self._send_json(telegram_notifier.get_public_config())

        elif path == "/api/chat/conversations":
            from bot_99freelas.chat.monitor import chat_monitor
            self._send_json(chat_monitor.get_conversations())

        elif path == "/api/chat/messages":
            from urllib.parse import parse_qs
            from bot_99freelas.chat.monitor import chat_monitor
            qs = parse_qs(parsed.query)
            conv_id = (qs.get("conversation_id") or [""])[0].strip()
            if not conv_id:
                self._send_json({"error": "conversation_id obrigatório"}, 400)
                return
            self._send_json(chat_monitor.get_conversation_thread(conv_id))

        elif path == "/api/profile":
            self._send_json(db.get_freelancer_profile())

        elif path == "/api/cloud-sync/status":
            from bot_99freelas.storage.cloud_sync import cloud_sync
            self._send_json(cloud_sync.get_status())

        elif path == "/api/my-proposals":
            from bot_99freelas.crawler.proposals_tracker import my_proposals_tracker
            self._send_json(my_proposals_tracker.get_tracked_proposals())

        elif path == "/api/followups":
            from bot_99freelas.chat.monitor import chat_monitor
            cfg = db.get_search_config()
            self._send_json({
                "items": chat_monitor.get_stale_followups(),
                "followup_hours": cfg.get("followup_hours", 24),
            })

        elif path == "/api/analytics/conversion":
            from bot_99freelas.dashboard.analytics import analytics_service
            self._send_json(analytics_service.build_report())

        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
        try:
            data = json.loads(body)
        except Exception:
            data = {}

        # Endpoints de autenticação pública do painel (Card 6.1 & Card 16.1)
        if parsed.path == "/api/auth/web-login":
            raw_ip = self.client_address[0] if self.client_address else "127.0.0.1"
            client_ip = extract_client_ip(self.headers, fallback_ip=raw_ip)
            allowed, wait_sec = check_rate_limit(client_ip)
            if not allowed:
                self._send_json({
                    "success": False,
                    "error": f"Muitas tentativas falhas. Aguarde {wait_sec}s antes de tentar novamente."
                }, 429)
                return

            username = data.get("username", "")
            password = data.get("password", "")

            if validate_credentials(username, password):
                clear_failed_login(client_ip)
                token = generate_session_token(username)
                secure_attr = "; Secure" if is_https_request(self.headers) else ""
                cookie_val = f"{SESSION_COOKIE_NAME}={token}; Path=/; HttpOnly; SameSite=Lax{secure_attr}; Max-Age={SESSION_TTL_SECONDS}"
                self._send_json({"success": True, "message": "Login realizado com sucesso!"}, headers={"Set-Cookie": cookie_val})
                return
            else:
                record_failed_login(client_ip)
                self._send_json({"success": False, "error": "Usuário ou senha incorretos."}, 401)
                return

        elif parsed.path == "/api/auth/web-logout":
            cookie_val = f"{SESSION_COOKIE_NAME}=; Path=/; Expires=Thu, 01 Jan 1970 00:00:00 GMT; HttpOnly; SameSite=Lax"
            self._send_json({"success": True}, headers={"Set-Cookie": cookie_val})
            return

        # Webhook público do WhatsApp (Evolution API / Z-API / Payload Flat) - Card 6.4, 6.5 & 16.1
        elif parsed.path == "/api/webhook/whatsapp":
            from bot_99freelas.notifier.whatsapp import whatsapp_service

            expected_wa_secret = (os.getenv("WHATSAPP_WEBHOOK_SECRET") or settings.WHATSAPP_WEBHOOK_SECRET or "").strip()
            if expected_wa_secret:
                qs = parse_qs(parsed.query)
                auth_hdr = (self.headers.get("Authorization") or "").strip()
                bearer_secret = auth_hdr[7:].strip() if auth_hdr.startswith("Bearer ") else ""
                provided_secret = (
                    (self.headers.get("X-Webhook-Secret") or "").strip()
                    or (self.headers.get("apikey") or "").strip()
                    or bearer_secret
                    or ((qs.get("secret") or [""])[0]).strip()
                )
                if not provided_secret or not hmac.compare_digest(provided_secret, expected_wa_secret):
                    logger.warning("Webhook WhatsApp recusado: segredo inválido ou ausente.")
                    self._send_json({"success": False, "error": "Webhook secret inválido."}, 403)
                    return

            from_me = False
            sender = ""
            text = ""

            # Formato Evolution API v1/v2
            if "data" in data and isinstance(data["data"], dict):
                d = data["data"]
                key = d.get("key", {})
                from_me = key.get("fromMe", False)
                sender = key.get("remoteJid", "")
                msg_obj = d.get("message", {})
                if isinstance(msg_obj, dict):
                    text = msg_obj.get("conversation") or msg_obj.get("extendedTextMessage", {}).get("text") or ""

            # Formato Z-API / Payload Flat
            if not text:
                from_me = data.get("fromMe", False)
                sender = data.get("phone") or data.get("sender") or sender
                raw_text = data.get("text")
                if isinstance(raw_text, dict):
                    text = raw_text.get("message", "")
                elif isinstance(raw_text, str):
                    text = raw_text

            if from_me or not text:
                self._send_json({"success": True, "ignored": True})
                return

            if not whatsapp_service.is_authorized_sender(sender):
                logger.warning(f"Webhook WhatsApp recusado: remetente não autorizado ({sender}).")
                self._send_json({"success": False, "unauthorized": True, "error": "Remetente não autorizado."}, 403)
                return

            reply = whatsapp_service.process_incoming_command(text, sender)
            if reply:
                whatsapp_service.send_message(reply, recipient=sender)
            self._send_json({"success": True, "reply": reply})
            return

        # Webhook público oficial do Telegram Copilot (Fase 9 - Card 9.2 & Card 16.1)
        elif parsed.path == "/api/webhook/telegram":
            from bot_99freelas.notifier.telegram import telegram_notifier
            tg_secret = self.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
            if not telegram_notifier.verify_webhook_secret(tg_secret):
                logger.warning("Webhook Telegram recusado: X-Telegram-Bot-Api-Secret-Token inválido.")
                self._send_json({"ok": False, "error": "Webhook secret inválido."}, 403)
                return
            res = telegram_notifier.handle_webhook_update(data)
            self._send_json(res)
            return

        # Para todos os demais POSTs, exige autenticação
        if not is_request_authenticated(self.headers):
            self._send_json({"error": "Acesso não autorizado. Faça login primeiro.", "authenticated": False}, 401)
            return

        if parsed.path == "/api/monitor/start":
            res = monitor_controller.start()
            self._send_json(res)

        elif parsed.path == "/api/monitor/stop":
            res = monitor_controller.stop()
            self._send_json(res)

        elif parsed.path == "/api/monitor/scan-now":
            res = monitor_controller.trigger_scan_now()
            self._send_json(res, 200 if res.get("success") else 409)

        elif parsed.path == "/api/monitor/mode":
            dry_run = bool(data.get("dry_run", True))
            db.set_proposal_dry_run(dry_run)
            mode_str = "DRY-RUN (Simulação)" if dry_run else "LIVE (Envio Real no 99Freelas)"
            monitor_controller.add_log(f"⚙️ Modo de envio alterado pelo painel para: {mode_str}")
            self._send_json({
                "success": True,
                "proposal_dry_run": settings.PROPOSAL_DRY_RUN,
                "mode": "DRY-RUN" if settings.PROPOSAL_DRY_RUN else "LIVE",
                "message": f"Modo alterado para {mode_str}.",
            })

        elif parsed.path == "/api/monitor/clear-logs":
            monitor_controller.clear_logs()
            self._send_json({"success": True})

        elif parsed.path == "/api/ai/test":
            from bot_99freelas.intelligence.gemini import gemini_service
            res = gemini_service.test_connection()
            self._send_json(res, 200 if res.get("ok") else 400)

        elif parsed.path == "/api/projects/re-evaluate":
            from bot_99freelas.filters.relevance import ProjectFilter

            use_ai = bool(data.get("use_ai", False))
            pf = ProjectFilter()
            projects_map = db.get_projects_snapshot()
            approved_cnt = 0
            rejected_cnt = 0
            batch_updates = {}

            for pid, pinfo in projects_map.items():
                if pinfo.get("status") == "proposal_sent":
                    approved_cnt += 1
                    continue
                proj_obj = db.build_project_from_dict(pinfo, project_id=str(pid))
                ev = pf.evaluate(proj_obj, force_ai=use_ai, use_ai=use_ai)
                new_status = "approved" if ev.accepted else "rejected"
                if new_status == "approved":
                    approved_cnt += 1
                else:
                    rejected_cnt += 1
                batch_updates[str(pid)] = {
                    "score": ev.score,
                    "status": new_status,
                    "reasons": "; ".join(ev.reasons),
                    "matched_tags": ev.matched_tags,
                    "warnings": ev.warnings,
                    "ai_analysis": ev.ai_analysis or pinfo.get("ai_analysis"),
                }

            if batch_updates:
                db.update_projects_batch(batch_updates)

            total = len(projects_map)
            monitor_controller.add_log(
                f"🔄 Feed reavaliado com filtros atuais: {total} projetos ({approved_cnt} aprovados, {rejected_cnt} descartados)."
            )
            self._send_json({
                "success": True,
                "total": total,
                "approved": approved_cnt,
                "rejected": rejected_cnt,
                "message": f"Reavaliação concluída: {approved_cnt} aprovados e {rejected_cnt} descartados.",
            })

        elif parsed.path == "/api/projects/quick-search":
            query = str(data.get("query", "") or "").strip()
            try:
                max_pages = max(1, min(3, int(data.get("max_pages", 1))))
            except (TypeError, ValueError):
                max_pages = 1
            if not query:
                self._send_json({"success": False, "error": "Informe um termo para pesquisar no 99Freelas."}, 400)
                return
            res = monitor_controller.trigger_quick_search(query, max_pages=max_pages)
            self._send_json(res, 200 if res.get("success") else 400)

        elif parsed.path == "/api/projects/import-url":
            from bot_99freelas.crawler.parser import FreelasParser
            from bot_99freelas.crawler.session import session_manager
            from bot_99freelas.filters.relevance import ProjectFilter
            from bot_99freelas.pricing.calculator import PricingCalculator
            from bot_99freelas.proposals.generator import ProposalGenerator

            raw_url = str(data.get("url", "") or "").strip()
            generate_proposal = bool(data.get("generate_proposal", True))
            style = str(data.get("style", "equilibrada") or "equilibrada").strip()

            proj_obj, details = FreelasParser.fetch_project_from_url(
                raw_url, cookie_header=session_manager.get_cookie_header() or ""
            )
            if not proj_obj:
                self._send_json({"success": False, "error": details.get("error") or "URL inválida do 99Freelas."}, 400)
                return

            ev = ProjectFilter().evaluate(proj_obj, force_ai=True)
            status = "approved" if ev.accepted else "rejected"
            db.record_project(
                project_id=proj_obj.id,
                url=proj_obj.url,
                title=proj_obj.title,
                budget_min=proj_obj.budget_min,
                budget_max=proj_obj.budget_max,
                proposals_count=proj_obj.proposals_count,
                client_name=proj_obj.client.name,
                score=ev.score,
                status="approved" if generate_proposal else status,
                reasons="; ".join(ev.reasons),
                description=proj_obj.description,
                category=proj_obj.category,
                matched_tags=ev.matched_tags,
                warnings=ev.warnings,
                ai_analysis=ev.ai_analysis,
                skills_required=proj_obj.skills_required,
                subcategory=details.get("subcategory", ""),
                experience_level=details.get("experience_level", ""),
                client_last_seen=details.get("client_last_seen", "") or (proj_obj.client.last_seen or ""),
                client_projects_published=proj_obj.client.projects_published,
                client_projects_awarded=proj_obj.client.projects_awarded,
                client_rating=proj_obj.client.rating,
                client_reviews_count=proj_obj.client.reviews_count,
                enriched=True,
                published_at=proj_obj.published_at.isoformat() if proj_obj.published_at else None,
                is_exclusive=proj_obj.is_exclusive,
            )

            prop_id = None
            already_existed = False
            prop_payload = None
            used_gemini = False
            if generate_proposal:
                existing_pend = db.find_pending_proposal_for_project(proj_obj.id)
                if existing_pend:
                    prop_id = existing_pend["id"]
                    already_existed = True
                    prop_payload = existing_pend
                else:
                    pricing = PricingCalculator().calculate(proj_obj, ai_analysis=ev.ai_analysis)
                    tech_angle = (ev.ai_analysis or {}).get("technical_angle", "")
                    proposal = ProposalGenerator(use_ai=True).generate(
                        proj_obj,
                        pricing=pricing,
                        use_ai=True,
                        style=style,
                        technical_angle=tech_angle,
                    )
                    used_gemini = proposal.used_gemini
                    prop_id = db.record_proposal(
                        project_id=proj_obj.id,
                        price=proposal.price,
                        delivery_days=proposal.delivery_days,
                        proposal_text=proposal.text,
                        status="pending_approval",
                        style=style,
                        pricing_strategy=pricing.strategy,
                        pricing_rationale=pricing.pricing_rationale,
                    )
                    prop_payload = {
                        "id": prop_id,
                        "project_id": proj_obj.id,
                        "project_title": proj_obj.title,
                        "price": proposal.price,
                        "delivery_days": proposal.delivery_days,
                        "proposal_text": proposal.text,
                    }

            monitor_controller.add_log(
                f"🔗 Projeto importado por link: '{proj_obj.title}' (Score {ev.score:.0f}/100)"
                + (f" — Proposta #{prop_id} pronta!" if prop_id else "")
            )
            self._send_json({
                "success": True,
                "project": db.get_project(proj_obj.id),
                "proposal_id": prop_id,
                "already_existed": already_existed,
                "used_gemini": used_gemini,
                "proposal": prop_payload,
                "message": (
                    f"Projeto importado! Proposta #{prop_id} já estava na Fila de Aprovação."
                    if already_existed
                    else (
                        f"Projeto importado e proposta #{prop_id} gerada com IA!"
                        if prop_id
                        else f"Projeto '{proj_obj.title}' importado para o Feed (Score {ev.score:.0f}/100)!"
                    )
                ),
            })

        elif parsed.path == "/api/projects/analyze-ai":
            from bot_99freelas.filters.relevance import ProjectFilter

            project_id = str(data.get("project_id", "")).strip()
            pinfo = db.get_project(project_id)
            if not pinfo:
                self._send_json({"success": False, "error": "Projeto não encontrado."}, 404)
                return

            proj_obj = db.build_project_from_dict(pinfo, project_id=project_id)
            # Enriquecimento automático da página completa antes da análise Gemini (Card 10.2)
            extra_details = {}
            if not pinfo.get("enriched"):
                try:
                    from bot_99freelas.crawler.parser import FreelasParser
                    from bot_99freelas.crawler.session import session_manager
                    proj_obj, extra_details = FreelasParser.fetch_and_enrich_project(
                        proj_obj, cookie_header=session_manager.get_cookie_header() or ""
                    )
                except Exception:
                    pass
            ev = ProjectFilter().evaluate(proj_obj, force_ai=True)
            new_status = "approved" if ev.accepted else (pinfo.get("status") if pinfo.get("status") == "proposal_sent" else "rejected")
            upd_fields = {
                "score": ev.score,
                "status": new_status,
                "reasons": "; ".join(ev.reasons),
                "matched_tags": ev.matched_tags,
                "warnings": ev.warnings,
                "ai_analysis": ev.ai_analysis,
                "description": proj_obj.description,
                "skills_required": proj_obj.skills_required,
                "proposals_count": proj_obj.proposals_count,
            }
            if extra_details:
                upd_fields.update({
                    "subcategory": extra_details.get("subcategory", ""),
                    "experience_level": extra_details.get("experience_level", ""),
                    "client_last_seen": extra_details.get("client_last_seen", "") or (proj_obj.client.last_seen or ""),
                    "client_projects_published": proj_obj.client.projects_published,
                    "client_projects_awarded": proj_obj.client.projects_awarded,
                    "client_rating": proj_obj.client.rating,
                    "client_reviews_count": proj_obj.client.reviews_count,
                    "enriched": True,
                })
            updated = db.update_project(project_id, upd_fields)
            monitor_controller.add_log(
                f"🤖 Análise Gemini sob demanda para '{proj_obj.title}': Score {ev.score:.0f}/100 ({new_status})."
            )
            self._send_json({
                "success": True,
                "project": updated,
                "ai_analysis": ev.ai_analysis,
                "ai_error": ev.ai_error,
            })

        elif parsed.path == "/api/projects/create-proposal":
            from bot_99freelas.pricing.calculator import PricingCalculator
            from bot_99freelas.proposals.generator import ProposalGenerator

            project_id = str(data.get("project_id", "")).strip()
            style = str(data.get("style", "equilibrada") or "equilibrada").strip()
            force_new = bool(data.get("force_new", False))
            pinfo = db.get_project(project_id)
            if not pinfo:
                self._send_json({"success": False, "error": "Projeto não encontrado."}, 404)
                return

            # Anti-duplicidade: se já existe proposta pendente para este projeto, reutiliza (Card 11.1)
            if not force_new:
                existing_pending = db.find_pending_proposal_for_project(project_id)
                if existing_pending:
                    self._send_json({
                        "success": True,
                        "already_existed": True,
                        "proposal_id": existing_pending["id"],
                        "used_gemini": False,
                        "proposal": {
                            "id": existing_pending["id"],
                            "project_id": project_id,
                            "project_title": pinfo.get("title") or "Projeto 99Freelas",
                            "price": existing_pending.get("price"),
                            "delivery_days": existing_pending.get("delivery_days"),
                            "proposal_text": existing_pending.get("proposal_text"),
                        },
                        "message": f"Já existe a Proposta #{existing_pending['id']} pendente para este projeto — abrindo para revisão!",
                    })
                    return

            proj_obj = db.build_project_from_dict(pinfo, project_id=project_id)
            # Enriquecimento automático da página completa antes de redigir a proposta (Card 11.1)
            if not pinfo.get("enriched"):
                try:
                    from bot_99freelas.crawler.parser import FreelasParser
                    from bot_99freelas.crawler.session import session_manager
                    proj_obj, extra_details = FreelasParser.fetch_and_enrich_project(
                        proj_obj, cookie_header=session_manager.get_cookie_header() or ""
                    )
                    if extra_details:
                        db.update_project(project_id, {
                            "description": proj_obj.description,
                            "skills_required": proj_obj.skills_required,
                            "category": proj_obj.category,
                            "proposals_count": proj_obj.proposals_count,
                            "budget_min": proj_obj.budget_min,
                            "budget_max": proj_obj.budget_max,
                            "subcategory": extra_details.get("subcategory", ""),
                            "experience_level": extra_details.get("experience_level", ""),
                            "client_last_seen": extra_details.get("client_last_seen", "") or (proj_obj.client.last_seen or ""),
                            "client_projects_published": proj_obj.client.projects_published,
                            "client_projects_awarded": proj_obj.client.projects_awarded,
                            "client_rating": proj_obj.client.rating,
                            "client_reviews_count": proj_obj.client.reviews_count,
                            "enriched": True,
                        })
                except Exception:
                    pass

            pricing = PricingCalculator().calculate(proj_obj, ai_analysis=pinfo.get("ai_analysis"))
            tech_angle = (pinfo.get("ai_analysis") or {}).get("technical_angle", "")
            proposal = ProposalGenerator(use_ai=True).generate(
                proj_obj,
                pricing=pricing,
                use_ai=True,
                style=style,
                technical_angle=tech_angle,
            )
            prop_id = db.record_proposal(
                project_id=project_id,
                price=proposal.price,
                delivery_days=proposal.delivery_days,
                proposal_text=proposal.text,
                status="pending_approval",
                style=style,
                pricing_strategy=pricing.strategy,
                pricing_rationale=pricing.pricing_rationale,
            )
            if pinfo.get("status") == "rejected":
                db.update_project(project_id, {"status": "approved"})
            try:
                from bot_99freelas.notifier.telegram import telegram_notifier
                if telegram_notifier.enabled:
                    msg_tg = telegram_notifier.format_proposal_message(
                        title=proj_obj.title,
                        client_name=proj_obj.client.name,
                        budget_min=proj_obj.budget_min,
                        budget_max=proj_obj.budget_max,
                        proposals_count=proj_obj.proposals_count,
                        price=proposal.price,
                        delivery_days=proposal.delivery_days,
                        proposal_text=proposal.text,
                        prop_id=prop_id,
                        score=float(pinfo.get("score") or 0.0),
                        project_url=proj_obj.url,
                        used_gemini=proposal.used_gemini,
                    )
                    telegram_notifier.send_message_sync(
                        msg_tg,
                        reply_markup=telegram_notifier.proposal_keyboard(prop_id, proj_obj.url),
                    )
            except Exception:
                pass
            monitor_controller.add_log(
                f"✍️ Proposta #{prop_id} gerada ({'Gemini IA' if proposal.used_gemini else 'Template'}) para '{proj_obj.title}' e enviada para a Fila de Aprovação."
            )
            self._send_json({
                "success": True,
                "already_existed": False,
                "proposal_id": prop_id,
                "used_gemini": proposal.used_gemini,
                "proposal": {
                    "id": prop_id,
                    "project_id": project_id,
                    "project_title": proj_obj.title,
                    "price": proposal.price,
                    "delivery_days": proposal.delivery_days,
                    "proposal_text": proposal.text,
                },
                "message": f"Proposta #{prop_id} gerada {'com Gemini IA' if proposal.used_gemini else '(template)'} e adicionada à Fila de Aprovação!",
            })

        elif parsed.path == "/api/proposals/regenerate":
            from bot_99freelas.pricing.calculator import PricingEstimate
            from bot_99freelas.proposals.generator import ProposalGenerator
            from bot_99freelas.intelligence.gemini import gemini_service

            prop_id_raw = data.get("proposal_id")
            style = str(data.get("style", "equilibrada") or "equilibrada").strip()
            custom_instruction = str(data.get("custom_instruction", "") or "").strip()
            try:
                prop_id = int(prop_id_raw)
            except (TypeError, ValueError):
                self._send_json({"success": False, "error": "ID da proposta inválido."}, 400)
                return

            target_prop = None
            for p in db._data.get("proposals", []):
                if p.get("id") == prop_id:
                    target_prop = p
                    break
            if not target_prop:
                self._send_json({"success": False, "error": f"Proposta #{prop_id} não encontrada."}, 404)
                return

            proj_id = str(target_prop.get("project_id", ""))
            pinfo = db.get_project(proj_id) or {}
            proj_obj = db.build_project_from_dict(pinfo, project_id=proj_id or f"prop-{prop_id}")
            cur_price = float(data.get("price") or target_prop.get("price") or 200.0)
            try:
                cur_days = max(1, int(data.get("delivery_days") or target_prop.get("delivery_days") or 2))
            except (TypeError, ValueError):
                cur_days = int(target_prop.get("delivery_days") or 2)
            est = PricingEstimate(
                suggested_price=cur_price,
                standard_price=round(cur_price * 1.2, 2),
                discount_applied_percent=20.0,
                estimated_hours=max(2.0, float(cur_days * 4)),
                effective_hourly_rate=round(cur_price / max(2.0, float(cur_days * 4)), 2),
                delivery_days=cur_days,
                pricing_rationale="Refino manual via painel",
            )
            tech_angle = (pinfo.get("ai_analysis") or {}).get("technical_angle", "")
            regen = ProposalGenerator(use_ai=True).generate(
                proj_obj,
                pricing=est,
                use_ai=True,
                style=style,
                technical_angle=tech_angle,
                custom_instruction=custom_instruction,
            )
            db.update_proposal_text(prop_id, regen.text, price=cur_price, delivery_days=cur_days, style=style)
            self._send_json({
                "success": True,
                "proposal_id": prop_id,
                "proposal_text": regen.text,
                "price": cur_price,
                "delivery_days": cur_days,
                "used_gemini": regen.used_gemini,
                "style": style,
                "ai_error": gemini_service.last_error if not regen.used_gemini else "",
            })

        elif parsed.path == "/api/proposals/save-draft":
            prop_id_raw = data.get("proposal_id")
            try:
                prop_id = int(prop_id_raw)
            except (TypeError, ValueError):
                self._send_json({"success": False, "error": "ID da proposta inválido."}, 400)
                return
            edited_text = str(data.get("edited_text", "") or "").strip()
            if not edited_text:
                self._send_json({"success": False, "error": "O texto da proposta não pode ficar vazio."}, 400)
                return
            price = data.get("price")
            delivery_days = data.get("delivery_days")
            try:
                price_val = float(price) if price is not None and str(price).strip() != "" else None
            except (TypeError, ValueError):
                price_val = None
            try:
                days_val = int(delivery_days) if delivery_days is not None and str(delivery_days).strip() != "" else None
            except (TypeError, ValueError):
                days_val = None
            ok, msg = db.update_proposal_text(prop_id, edited_text, price=price_val, delivery_days=days_val)
            self._send_json({"success": ok, "message": msg}, 200 if ok else 404)

        elif parsed.path == "/api/proposals/cleanup-saturated":
            max_prop = data.get("max_proposals")
            try:
                max_prop_int = int(max_prop) if max_prop is not None else None
            except (TypeError, ValueError):
                max_prop_int = None
            res = db.cleanup_saturated_pending_proposals(max_proposals=max_prop_int)
            removed = res["removed_count"]
            self._send_json({
                "success": True,
                **res,
                "message": (
                    f"{removed} proposta(s) saturada(s) (> {res['max_proposals']} prop.) descartadas sem gastar conexão!"
                    if removed > 0
                    else f"Nenhuma proposta pendente acima de {res['max_proposals']} concorrentes."
                ),
            })

        elif parsed.path == "/api/auth/login":
            res = login_manager.start_login()
            self._send_json(res)

        elif parsed.path == "/api/auth/confirm":
            res = login_manager.confirm_login()
            self._send_json(res)

        elif parsed.path == "/api/auth/cancel":
            res = login_manager.cancel_login()
            self._send_json(res)

        elif parsed.path == "/api/auth/cookies":
            raw_cookies = data.get("cookies")
            cookie_dict = {}
            if isinstance(raw_cookies, dict):
                cookie_dict = raw_cookies
            elif isinstance(raw_cookies, str):
                for item in raw_cookies.split(";"):
                    if "=" in item:
                        k, v = item.strip().split("=", 1)
                        if k.strip():
                            cookie_dict[k.strip()] = v.strip()

            if cookie_dict:
                from bot_99freelas.crawler.session import session_manager
                session_manager.save_cookies(cookie_dict)
                health = session_manager.verify_session_health(
                    live_check=settings.SESSION_LIVE_CHECK_ENABLED,
                    force=True,
                )
                self._send_json({
                    "success": True,
                    "message": f"{len(cookie_dict)} cookies salvos com sucesso!",
                    "valid": health.get("valid", False),
                    "health": health,
                })
            else:
                self._send_json({"success": False, "error": "Nenhum cookie válido fornecido."}, 400)

        elif parsed.path == "/api/ai/config":
            from bot_99freelas.intelligence.gemini import gemini_service
            key = data.get("api_key", "").strip()
            model = data.get("model", "gemini-1.5-flash").strip()
            if key:
                gemini_service.set_api_key(key, model)
                test_call = gemini_service.call_gemini("Diga 'OK' em 1 palavra.", timeout=8)
                if test_call:
                    self._send_json({
                        "success": True,
                        "message": f"Chave validada com sucesso no Google Gemini ({gemini_service.model})!",
                        "model": gemini_service.model
                    })
                else:
                    err = gemini_service.last_error or "A API do Google Gemini recusou a chave informada."
                    self._send_json({
                        "success": False,
                        "error": f"Chave salva, mas teste de conexão falhou: {err}"
                    }, 400)
            else:
                self._send_json({"success": False, "error": "Chave de API não informada."}, 400)

        elif parsed.path == "/api/ai/test-chat":
            from bot_99freelas.intelligence.gemini import gemini_service
            from bot_99freelas.chat.models import ChatMessage
            from bot_99freelas.chat.classifier import IntentClassifier
            from bot_99freelas.chat.responder import ChatResponder

            msg_text = data.get("message", "Como funciona seu trabalho? Você tem experiência?")
            sender = data.get("sender_name", "Cliente Interessado")
            msg_obj = ChatMessage(id="test", project_id="test", sender_name=sender, text=msg_text, is_from_me=False)

            classifier = IntentClassifier()
            responder = ChatResponder()
            analysis = classifier.classify(msg_text)

            ai_error = None
            used_gemini = False
            reply = ""

            if gemini_service.is_configured():
                ai_reply = gemini_service.answer_client_message(msg_obj)
                if ai_reply and len(ai_reply.strip()) > 15:
                    reply = ai_reply.strip()
                    used_gemini = True
                else:
                    ai_error = gemini_service.last_error or "Google Gemini retornou resposta vazia ou erro de autenticação."
                    reply = responder.generate_reply(analysis, msg_obj)
            else:
                reply = responder.generate_reply(analysis, msg_obj)

            self._send_json({
                "success": True,
                "intent": analysis.intent.value,
                "is_scope_creep": analysis.is_scope_creep,
                "reply": reply,
                "used_gemini": used_gemini,
                "ai_error": ai_error
            })

        elif parsed.path == "/api/kanban/move":
            task_id = data.get("task_id")
            new_status = data.get("new_status")
            if task_id and new_status:
                try:
                    status_enum = TaskStatus(new_status)
                    success = kanban_manager.move_task(task_id, status_enum)
                    self._send_json({"success": success})
                    return
                except ValueError:
                    pass
            self._send_json({"success": False, "error": "Invalid params"}, 400)

        elif parsed.path == "/api/kanban/task":
            title = data.get("title", "Nova Tarefa")
            desc = data.get("description", "")
            proj_id = data.get("project_id", "custom")
            task = kanban_manager.create_task(proj_id, title, desc)
            self._send_json({"success": True, "task": task.model_dump()})

        elif parsed.path == "/api/proposals/approve":
            prop_id = data.get("proposal_id")
            if not prop_id:
                self._send_json({"success": False, "error": "ID da proposta não informado."}, 400)
                return
            try:
                prop_id = int(prop_id)
            except ValueError:
                self._send_json({"success": False, "error": "ID da proposta inválido."}, 400)
                return

            edited_text = data.get("edited_text")
            price = data.get("price")
            delivery_days = data.get("delivery_days")
            success, msg = db.approve_proposal(
                prop_id,
                edited_text,
                price,
                delivery_days=delivery_days,
            )
            self._send_json({"success": success, "message": msg}, 200 if success else 400)

        elif parsed.path == "/api/proposals/reject":
            prop_id = data.get("proposal_id")
            if not prop_id:
                self._send_json({"success": False, "error": "ID da proposta não informado."}, 400)
                return
            try:
                prop_id = int(prop_id)
            except ValueError:
                self._send_json({"success": False, "error": "ID da proposta inválido."}, 400)
                return

            reason = data.get("reason", "Descartado pelo usuário no painel")
            success, msg = db.reject_proposal(prop_id, reason)
            self._send_json({"success": success, "message": msg}, 200 if success else 400)

        elif parsed.path == "/api/search/config":
            updated = db.save_search_config(data)
            self._send_json({
                "success": True,
                "message": "Filtros de busca atualizados com sucesso!",
                "config": updated,
            })

        elif parsed.path == "/api/whatsapp/config":
            from bot_99freelas.notifier.whatsapp import whatsapp_service
            saved = whatsapp_service.save_config(data)
            self._send_json({"success": True, "config": saved})

        elif parsed.path == "/api/whatsapp/test":
            from bot_99freelas.notifier.whatsapp import whatsapp_service
            msg = data.get("message", "🧪 Teste de conectividade do Bot 99Freelas via WhatsApp!")
            recipient = data.get("phone")
            ok = whatsapp_service.send_message(msg, recipient=recipient)
            self._send_json({
                "success": ok,
                "message": "Mensagem de teste enviada com sucesso!" if ok else "Falha ao enviar mensagem pelo WhatsApp."
            })

        elif parsed.path == "/api/whatsapp/send-report":
            from bot_99freelas.notifier.whatsapp import whatsapp_service
            ok = whatsapp_service.send_hourly_report()
            self._send_json({
                "success": ok,
                "message": "Relatório periódico enviado com sucesso para o WhatsApp!" if ok else "Falha ao enviar relatório pelo WhatsApp."
            })

        elif parsed.path == "/api/telegram/config":
            from bot_99freelas.notifier.telegram import telegram_notifier
            telegram_notifier.save_config(data)
            self._send_json({"success": True, "config": telegram_notifier.get_public_config()})

        elif parsed.path == "/api/telegram/test":
            from bot_99freelas.notifier.telegram import telegram_notifier
            if not telegram_notifier.chat_id:
                self._send_json({
                    "success": False,
                    "message": "Chat ID ainda não pareado. Abra o bot no Telegram e clique em Iniciar (/start) primeiro!",
                }, 400)
                return
            text, kb = telegram_notifier._build_menu_response()
            ok = telegram_notifier.send_message_sync(
                "🧪 <b>Teste de Conexão — Telegram Copilot Ativo!</b>\n\n" + text,
                reply_markup=kb,
                force=True,
            )
            self._send_json({
                "success": ok,
                "message": "Menu interativo enviado com sucesso para o seu Telegram!" if ok else "Falha ao enviar mensagem para o Telegram.",
            })

        elif parsed.path == "/api/telegram/setup-webhook":
            from bot_99freelas.notifier.telegram import telegram_notifier
            webhook_url = str(data.get("webhook_url", "") or "").strip()
            if not webhook_url:
                host_hdr = self.headers.get("Host", "")
                scheme = "https" if ("onrender.com" in host_hdr or self.headers.get("X-Forwarded-Proto") == "https") else "http"
                webhook_url = f"{scheme}://{host_hdr}/api/webhook/telegram" if host_hdr else ""
            if not webhook_url.startswith("https://"):
                self._send_json({
                    "success": False,
                    "message": "O Telegram exige uma URL HTTPS pública (ex.: https://bot-99freelas.onrender.com/api/webhook/telegram).",
                }, 400)
                return
            res = telegram_notifier.setup_webhook(webhook_url)
            ok = bool(res.get("ok"))
            self._send_json({
                "success": ok,
                "webhook_url": webhook_url,
                "message": f"Webhook registrado com sucesso em {webhook_url}!" if ok else f"Erro do Telegram: {res.get('description')}",
            }, 200 if ok else 400)

        elif parsed.path == "/api/chat/sync":
            import asyncio
            from bot_99freelas.chat.monitor import chat_monitor
            res = asyncio.run(chat_monitor.sync_and_notify())
            self._send_json({
                "success": True,
                **res,
                "conversations": chat_monitor.get_conversations(),
                "message": f"Chat sincronizado: {res['conversations_total']} conversas ({res['new_client_messages']} nova(s) de cliente).",
            })

        elif parsed.path == "/api/chat/suggest":
            from bot_99freelas.chat.monitor import chat_monitor
            conv_id = str(data.get("conversation_id", "") or "").strip()
            style_hint = str(data.get("style_hint", "") or "").strip()
            ok, reply, used_gemini = chat_monitor.suggest_reply_for_conversation(conv_id, style_hint=style_hint)
            self._send_json({
                "success": ok,
                "conversation_id": conv_id,
                "reply": reply if ok else "",
                "used_gemini": used_gemini,
                "error": "" if ok else reply,
            }, 200 if ok else 404)

        elif parsed.path == "/api/chat/reply":
            from bot_99freelas.chat.monitor import chat_monitor
            conv_id = str(data.get("conversation_id", "") or "").strip()
            reply_text = str(data.get("text", "") or "").strip()
            ok, msg = chat_monitor.send_reply_to_freelas(reply_text, conversation_id=conv_id)
            self._send_json({
                "success": ok,
                "message": msg,
                "error": "" if ok else msg,
            }, 200 if ok else 400)

        elif parsed.path == "/api/profile":
            saved = db.save_freelancer_profile(data)
            self._send_json({
                "success": True,
                "profile": saved,
                "message": "Perfil e portfólio salvos! O Gemini já usará esses dados nas próximas análises e propostas.",
            })

        elif parsed.path == "/api/projects/enrich":
            from bot_99freelas.crawler.parser import FreelasParser
            from bot_99freelas.crawler.session import session_manager

            project_id = str(data.get("project_id", "")).strip()
            pinfo = db.get_project(project_id)
            if not pinfo:
                self._send_json({"success": False, "error": "Projeto não encontrado."}, 404)
                return

            proj_obj = db.build_project_from_dict(pinfo, project_id=project_id)
            enriched_proj, details = FreelasParser.fetch_and_enrich_project(
                proj_obj, cookie_header=session_manager.get_cookie_header() or ""
            )
            upd = {
                "description": enriched_proj.description,
                "skills_required": enriched_proj.skills_required,
                "category": enriched_proj.category,
                "subcategory": details.get("subcategory", ""),
                "experience_level": details.get("experience_level", ""),
                "client_last_seen": details.get("client_last_seen", "") or (enriched_proj.client.last_seen or ""),
                "client_name": enriched_proj.client.name,
                "client_projects_published": enriched_proj.client.projects_published,
                "client_projects_awarded": enriched_proj.client.projects_awarded,
                "client_rating": enriched_proj.client.rating,
                "client_reviews_count": enriched_proj.client.reviews_count,
                "proposals_count": enriched_proj.proposals_count,
                "budget_min": enriched_proj.budget_min,
                "budget_max": enriched_proj.budget_max,
                "is_exclusive": enriched_proj.is_exclusive,
                "enriched": True,
            }
            if enriched_proj.published_at:
                upd["published_at"] = enriched_proj.published_at.isoformat()
            updated = db.update_project(project_id, upd)
            self._send_json({
                "success": True,
                "project": updated,
                "details": details,
                "message": "Detalhes completos do projeto carregados do 99Freelas!",
            })

        elif parsed.path == "/api/cloud-sync/sync":
            from bot_99freelas.storage.cloud_sync import cloud_sync
            if not cloud_sync.is_enabled():
                self._send_json({
                    "success": False,
                    "status": cloud_sync.get_status(),
                    "message": "Cloud Sync não está ativo (defina CLOUD_SYNC_ENABLED=true e CLOUD_SYNC_REPO).",
                }, 400)
                return
            ok = cloud_sync.push_now(db._data)
            self._send_json({
                "success": ok,
                "status": cloud_sync.get_status(),
                "message": "Backup sincronizado na nuvem privada com sucesso!" if ok else f"Falha no sync: {cloud_sync.last_error}",
            }, 200 if ok else 500)

        elif parsed.path == "/api/my-proposals/sync":
            from bot_99freelas.crawler.proposals_tracker import my_proposals_tracker
            res = my_proposals_tracker.sync_and_notify()
            self._send_json({
                "success": True,
                "total": res["total"],
                "changes": res["changes"],
                "items": my_proposals_tracker.get_tracked_proposals(),
                "message": f"Sincronizado: {res['total']} proposta(s) em /my-proposals ({len(res['changes'])} mudança(s)).",
            })

        elif parsed.path == "/api/pricing/strategy":
            strategy = str(data.get("strategy", "") or "").strip().lower()
            if strategy not in ("conquista", "equilibrado", "premium"):
                self._send_json({"success": False, "error": "Estratégia inválida. Use: conquista, equilibrado ou premium."}, 400)
                return
            updated = db.save_search_config({"pricing_strategy": strategy})
            labels = {
                "conquista": "🎯 Conquista (Conta Nova -30%)",
                "equilibrado": "⚖️ Equilibrado (-15%)",
                "premium": "💎 Margem Cheia (Premium)",
            }
            monitor_controller.add_log(f"💰 Estratégia de precificação alterada para: {labels[strategy]}")
            self._send_json({
                "success": True,
                "pricing_strategy": updated["pricing_strategy"],
                "message": f"Estratégia alterada para {labels[strategy]}!",
            })

        elif parsed.path == "/api/followups/generate":
            from bot_99freelas.chat.monitor import chat_monitor
            conv_id = str(data.get("conversation_id", "") or "").strip()
            ok, txt, used_gem = chat_monitor.generate_followup_for_conversation(conv_id)
            self._send_json({
                "success": ok,
                "conversation_id": conv_id,
                "text": txt if ok else "",
                "used_gemini": used_gem,
                "error": "" if ok else txt,
            }, 200 if ok else 404)

        elif parsed.path == "/api/followups/send":
            from bot_99freelas.chat.monitor import chat_monitor
            conv_id = str(data.get("conversation_id", "") or "").strip()
            txt = str(data.get("text", "") or "").strip() or None
            ok, msg = chat_monitor.send_followup(conv_id, text=txt)
            self._send_json({
                "success": ok,
                "message": msg,
                "error": "" if ok else msg,
            }, 200 if ok else 400)

        elif parsed.path == "/api/followups/dismiss":
            from bot_99freelas.chat.monitor import chat_monitor
            conv_id = str(data.get("conversation_id", "") or "").strip()
            ok, msg = chat_monitor.dismiss_followup(conv_id)
            self._send_json({"success": ok, "message": msg}, 200 if ok else 404)

        elif parsed.path == "/api/chat/closing-helper":
            from bot_99freelas.chat.monitor import chat_monitor
            conv_id = str(data.get("conversation_id", "") or "").strip()
            mode = str(data.get("mode", "mini_scope") or "mini_scope").strip().lower()
            if mode not in ("mini_scope", "extra_scope"):
                mode = "mini_scope"
            extra_detail = str(data.get("extra_detail", "") or "").strip()
            try:
                extra_price = float(data["extra_price"]) if data.get("extra_price") not in (None, "") else None
            except (TypeError, ValueError):
                extra_price = None
            try:
                extra_days = int(data["extra_days"]) if data.get("extra_days") not in (None, "") else None
            except (TypeError, ValueError):
                extra_days = None
            ok, reply, used_gem = chat_monitor.suggest_closing_helper(
                conv_id,
                mode=mode,
                extra_detail=extra_detail,
                extra_price=extra_price,
                extra_days=extra_days,
            )
            self._send_json({
                "success": ok,
                "conversation_id": conv_id,
                "mode": mode,
                "reply": reply if ok else "",
                "used_gemini": used_gem,
                "error": "" if ok else reply,
            }, 200 if ok else 404)

        elif parsed.path == "/api/analytics/diagnose":
            from bot_99freelas.dashboard.analytics import analytics_service
            res = analytics_service.generate_diagnosis()
            self._send_json(res)

        else:
            self.send_response(404)
            self.end_headers()


class ResilientDashboardServer(ThreadingHTTPServer):
    """Servidor HTTP concorrente com reutilização rápida de porta e threads daemon."""

    allow_reuse_address = True
    daemon_threads = True


def start_web_dashboard(
    port: Optional[int] = None,
    host: Optional[str] = None,
    open_browser: Optional[bool] = None,
    auto_start_monitor: bool = True,
) -> None:
    """Inicia o servidor web (local ou em nuvem/Docker) e ativa o monitor 24h em background."""
    target_host = host or os.getenv("HOST", "0.0.0.0")
    target_port = port or int(os.getenv("PORT", "5000"))

    # Em contêineres Docker ou ambientes de nuvem, não tenta abrir navegador gráfico
    is_cloud = bool(
        os.getenv("DOCKER")
        or os.getenv("RAILWAY_ENVIRONMENT")
        or os.getenv("RENDER")
        or os.getenv("FLY_APP_NAME")
        or os.getenv("BOT_NO_BROWSER")
    )
    should_open_browser = open_browser if open_browser is not None else (not is_cloud)

    server = ResilientDashboardServer((target_host, target_port), DashboardRequestHandler)
    url = f"http://{'localhost' if target_host in ('0.0.0.0', '127.0.0.1') else target_host}:{target_port}"

    print("\n" + "=" * 65)
    print(f" 🌐 PAINEL DE CONTROLE WEB UNIFICADO 24H: {url} (Host: {target_host})")
    print(f" ⚙️  Modo de Envio: {'DRY-RUN (Simulação Segura)' if settings.PROPOSAL_DRY_RUN else 'LIVE (Produção Real)'}")
    print("=" * 65)
    print("👉 Acompanhe métricas, fila de aprovação humana e feed do 99Freelas!")
    print("👉 Protegido com autenticação de login e cookies criptografados.")
    print("👉 Pressione Ctrl+C para encerrar o painel.\n")

    for warn in settings.get_security_warnings():
        logger.warning(f"🔐 ALERTA DE SEGURANÇA: {warn}")
        print(f"⚠️  [SEGURANÇA] {warn}")

    # Encerramento gracioso ao receber SIGTERM (Docker / Render / Supervisor)
    def _handle_shutdown_signal(signum, _frame):
        logger.info(f"Sinal {signum} recebido. Encerrando servidor web e monitor...")
        monitor_controller.stop()
        try:
            from bot_99freelas.storage.cloud_sync import cloud_sync
            cloud_sync.flush()
        except Exception:
            pass
        threading.Thread(target=server.shutdown, daemon=True).start()

    try:
        signal.signal(signal.SIGTERM, _handle_shutdown_signal)
    except Exception:
        pass

    # Inicia automaticamente o monitor em segundo plano (Card 5.1 & Card 7.2)
    if auto_start_monitor:
        monitor_controller.start()

    if should_open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n🛑 Encerrando painel web e monitor...")
    finally:
        monitor_controller.stop()
        try:
            from bot_99freelas.storage.cloud_sync import cloud_sync
            cloud_sync.flush()
        except Exception:
            pass
        server.server_close()


if __name__ == "__main__":
    start_web_dashboard()
