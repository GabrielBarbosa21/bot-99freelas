"""Copiloto Interativo via Telegram em Tempo Real (Card 2.3 & Fase 9 - Cards 9.1 e 9.2)."""

import os
import re
import hmac
import json
import html
import secrets
import logging
import urllib.request
import urllib.error
from pathlib import Path
from typing import Optional, Dict, Any, List

from bot_99freelas.config import settings
from bot_99freelas.models.project import Project, ClientProfile
from bot_99freelas.proposals.generator import GeneratedProposal
from bot_99freelas.storage.db import db

logger = logging.getLogger("TelegramNotifier")


def _esc(text: Any) -> str:
    """Escapa texto com segurança para parse_mode='HTML' do Telegram."""
    return html.escape(str(text or ""), quote=False)


class TelegramNotifier:
    """Copiloto interativo bidirecional via Telegram (alertas, botões inline e comandos em tempo real)."""

    def __init__(self, config_path: Optional[Path] = None):
        self._config_path = config_path or (settings.get_data_dir() / "telegram_config.json")
        self._config = self._load_config()

    @property
    def bot_token(self) -> str:
        return self._load_config().get("bot_token", "").strip()

    @property
    def chat_id(self) -> str:
        return str(self._load_config().get("chat_id", "") or "").strip()

    @property
    def enabled(self) -> bool:
        cfg = self._load_config()
        return bool(cfg.get("enabled")) and bool(cfg.get("bot_token")) and bool(cfg.get("chat_id"))

    def is_bot_ready(self) -> bool:
        """Retorna True se o bot tem token configurado (mesmo antes do pareamento do chat_id)."""
        cfg = self._load_config()
        return bool(cfg.get("bot_token"))

    def _load_config(self) -> Dict[str, Any]:
        """Carrega configuração mesclando variáveis de ambiente (.env/Render) e arquivo local persistente."""
        env_enabled = os.getenv("TELEGRAM_ALERT_ENABLED")
        default_enabled = (
            env_enabled.lower() in ("true", "1", "yes")
            if env_enabled is not None
            else settings.TELEGRAM_ALERT_ENABLED
        )
        cfg: Dict[str, Any] = {
            "enabled": default_enabled,
            "bot_token": os.getenv("TELEGRAM_BOT_TOKEN") or settings.TELEGRAM_BOT_TOKEN or "",
            "chat_id": os.getenv("TELEGRAM_CHAT_ID") or settings.TELEGRAM_CHAT_ID or "",
            "notify_proposals": True,
            "notify_scans": True,
            "notify_hourly": True,
            "webhook_url": "",
            "webhook_secret": os.getenv("TELEGRAM_WEBHOOK_SECRET") or settings.TELEGRAM_WEBHOOK_SECRET or "",
        }
        if self._config_path.exists():
            try:
                with open(self._config_path, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                if isinstance(saved, dict):
                    for k, v in saved.items():
                        # Não sobrescreve token/chat_id/secret válido do env com string vazia
                        if k in ("bot_token", "chat_id", "webhook_secret") and not v and cfg.get(k):
                            continue
                        cfg[k] = v
            except Exception as e:
                logger.debug(f"Erro ao ler telegram_config.json: {e}")
        self._config = cfg
        return cfg

    def save_config(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        """Persiste configurações do Telegram de forma atômica."""
        cfg = self._load_config()
        for key in ("enabled", "notify_proposals", "notify_scans", "notify_hourly"):
            if key in updates:
                cfg[key] = bool(updates[key])
        for key in ("bot_token", "chat_id", "webhook_url", "webhook_secret"):
            if key in updates and updates[key] is not None:
                val = str(updates[key]).strip()
                if key == "bot_token" and val.startswith("•••"):
                    continue
                cfg[key] = val

        try:
            self._config_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._config_path.with_suffix(".json.tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=2, ensure_ascii=False)
            os.replace(tmp, self._config_path)
        except Exception as e:
            logger.warning(f"Falha ao salvar telegram_config.json: {e}")

        self._config = cfg
        return cfg

    def get_public_config(self) -> Dict[str, Any]:
        """Retorna configuração segura para o painel (mascarando o token)."""
        cfg = self._load_config()
        token = cfg.get("bot_token", "")
        masked = f"•••{token[-8:]}" if len(token) > 10 else ("•••" if token else "")
        return {
            "enabled": bool(cfg.get("enabled")),
            "has_token": bool(token),
            "bot_token_masked": masked,
            "chat_id": str(cfg.get("chat_id", "") or ""),
            "paired": bool(cfg.get("chat_id")),
            "notify_proposals": bool(cfg.get("notify_proposals", True)),
            "notify_scans": bool(cfg.get("notify_scans", True)),
            "notify_hourly": bool(cfg.get("notify_hourly", True)),
            "webhook_url": cfg.get("webhook_url", ""),
        }

    # --- Camada HTTP oficial do Telegram ---

    def _api_call(self, method: str, payload: Optional[Dict[str, Any]] = None, timeout: int = 12) -> Dict[str, Any]:
        token = self.bot_token
        if not token:
            return {"ok": False, "description": "TELEGRAM_BOT_TOKEN não configurado."}
        url = f"https://api.telegram.org/bot{token}/{method}"
        data = json.dumps(payload or {}, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json", "User-Agent": "Bot-99Freelas/9.0"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", errors="replace")
            try:
                return json.loads(raw)
            except Exception:
                return {"ok": False, "description": f"HTTP {e.code}: {raw[:180]}"}
        except Exception as e:
            logger.error(f"Erro na chamada Telegram ({method}): {e}")
            return {"ok": False, "description": str(e)}

    def send_message_sync(
        self,
        text: str,
        chat_id: Optional[str] = None,
        reply_markup: Optional[Dict[str, Any]] = None,
        parse_mode: str = "HTML",
        disable_web_page_preview: bool = True,
        force: bool = False,
    ) -> bool:
        """Envia mensagem síncrona no Telegram com suporte a botões inline."""
        cfg = self._load_config()
        target_chat = str(chat_id or cfg.get("chat_id") or "").strip()
        token = cfg.get("bot_token", "").strip()

        if not token or not target_chat or (not force and not cfg.get("enabled")):
            logger.info(f"[TELEGRAM LOCAL/INATIVO]:\n{text[:300]}")
            return not token or not cfg.get("enabled")

        # Telegram limita mensagem a 4096 caracteres
        safe_text = text if len(text) <= 4000 else (text[:3980] + "\n... (truncado)")
        payload: Dict[str, Any] = {
            "chat_id": target_chat,
            "text": safe_text,
            "parse_mode": parse_mode,
            "disable_web_page_preview": disable_web_page_preview,
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup

        res = self._api_call("sendMessage", payload)
        if not res.get("ok") and parse_mode == "HTML":
            # Fallback sem formatação caso algum caractere HTML falhe
            payload.pop("parse_mode", None)
            res = self._api_call("sendMessage", payload)
        return bool(res.get("ok"))

    async def send_message(
        self,
        text: str,
        chat_id: Optional[str] = None,
        reply_markup: Optional[Dict[str, Any]] = None,
        parse_mode: str = "HTML",
    ) -> bool:
        """Wrapper assíncrono compatível com o FreelasMonitor."""
        return self.send_message_sync(
            text=text,
            chat_id=chat_id,
            reply_markup=reply_markup,
            parse_mode=parse_mode,
        )

    def edit_message_text(
        self,
        chat_id: str,
        message_id: int,
        text: str,
        reply_markup: Optional[Dict[str, Any]] = None,
        parse_mode: str = "HTML",
    ) -> bool:
        safe_text = text if len(text) <= 4000 else (text[:3980] + "\n...")
        payload: Dict[str, Any] = {
            "chat_id": str(chat_id),
            "message_id": int(message_id),
            "text": safe_text,
            "parse_mode": parse_mode,
            "disable_web_page_preview": True,
        }
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup
        res = self._api_call("editMessageText", payload)
        return bool(res.get("ok"))

    def answer_callback_query(self, callback_query_id: str, text: str = "", show_alert: bool = False) -> bool:
        res = self._api_call("answerCallbackQuery", {
            "callback_query_id": callback_query_id,
            "text": text[:190],
            "show_alert": show_alert,
        })
        return bool(res.get("ok"))

    def get_webhook_secret(self) -> str:
        """Retorna o segredo configurado para validar X-Telegram-Bot-Api-Secret-Token."""
        cfg = self._load_config()
        return str(cfg.get("webhook_secret") or "").strip()

    def verify_webhook_secret(self, incoming_secret: Optional[str]) -> bool:
        """Valida o header X-Telegram-Bot-Api-Secret-Token quando houver segredo configurado (Card 16.1)."""
        expected = self.get_webhook_secret()
        if not expected:
            return True
        provided = str(incoming_secret or "").strip()
        if not provided:
            return False
        return hmac.compare_digest(provided, expected)

    def setup_webhook(self, webhook_url: str, secret_token: Optional[str] = None) -> Dict[str, Any]:
        """Registra o Webhook oficial com secret_token e os comandos de menu no Telegram."""
        chosen_secret = (secret_token or self.get_webhook_secret() or secrets.token_urlsafe(24)).strip()
        payload: Dict[str, Any] = {
            "url": webhook_url,
            "allowed_updates": ["message", "callback_query"],
            "secret_token": chosen_secret,
        }
        res = self._api_call("setWebhook", payload)
        if res.get("ok"):
            self.save_config({"webhook_url": webhook_url, "webhook_secret": chosen_secret})
            self.register_bot_commands()
        return res

    def register_bot_commands(self) -> Dict[str, Any]:
        """Registra o menu de comandos oficial no botão Menu do Telegram."""
        commands = [
            {"command": "menu", "description": "Abrir painel de botões rápidos"},
            {"command": "status", "description": "Ver status ao vivo, modo e conexões"},
            {"command": "fila", "description": "Propostas aguardando aprovação"},
            {"command": "propostas", "description": "Status real das suas propostas no 99Freelas"},
            {"command": "chat", "description": "Ver conversas reais do 99Freelas"},
            {"command": "feed", "description": "Últimos projetos encontrados no 99Freelas"},
            {"command": "filtros", "description": "Calibrar filtros de busca pelo Telegram"},
            {"command": "buscar", "description": "Disparar varredura imediata no 99Freelas"},
            {"command": "logs", "description": "Ver o que o bot está fazendo agora"},
            {"command": "resumo", "description": "Relatório executivo da última hora"},
            {"command": "modo", "description": "Alternar entre LIVE (real) e DRY-RUN"},
            {"command": "ajuda", "description": "Lista de comandos disponíveis"},
        ]
        return self._api_call("setMyCommands", {"commands": commands})

    # --- Teclados Inline e Formatação Dinâmica ---

    @staticmethod
    def main_menu_keyboard() -> Dict[str, Any]:
        return {
            "inline_keyboard": [
                [
                    {"text": "📊 Status", "callback_data": "cmd:status"},
                    {"text": "📋 Fila de Aprovação", "callback_data": "cmd:fila"},
                ],
                [
                    {"text": "📈 Minhas Propostas", "callback_data": "cmd:propostas"},
                    {"text": "💬 Conversas 99F", "callback_data": "cmd:chat"},
                ],
                [
                    {"text": "📡 Feed Recente", "callback_data": "cmd:feed"},
                    {"text": "⚡ Buscar Agora", "callback_data": "cmd:buscar"},
                ],
                [
                    {"text": "🔁 Follow-ups", "callback_data": "cmd:followup"},
                    {"text": "📊 Conversão", "callback_data": "cmd:conversao"},
                    {"text": "💰 Estratégia", "callback_data": "cmd:estrategia"},
                ],
                [
                    {"text": "🎯 Filtros", "callback_data": "cmd:filtros"},
                    {"text": "🖥️ Logs", "callback_data": "cmd:logs"},
                    {"text": "⚙️ Modo", "callback_data": "cmd:modo"},
                ],
            ]
        }

    @staticmethod
    def proposal_keyboard(
        prop_id: Optional[int],
        project_url: str = "",
        fila_index: Optional[int] = None,
        fila_total: int = 0,
    ) -> Dict[str, Any]:
        rows: List[List[Dict[str, Any]]] = []
        if prop_id:
            rows.append([
                {"text": "✅ Aprovar & Enviar", "callback_data": f"approve:{prop_id}"},
                {"text": "❌ Descartar", "callback_data": f"reject:{prop_id}"},
            ])
            rows.append([
                {"text": "💰 -15%", "callback_data": f"price:{prop_id}:down"},
                {"text": "💰 +15%", "callback_data": f"price:{prop_id}:up"},
                {"text": "⚡ +Direta", "callback_data": f"regen:{prop_id}:direta"},
                {"text": "🧠 +Técnica", "callback_data": f"regen:{prop_id}:tecnica"},
            ])
        if fila_index is not None and fila_total > 1:
            prev_idx = (fila_index - 1) % fila_total
            next_idx = (fila_index + 1) % fila_total
            rows.append([
                {"text": "◀ Anterior", "callback_data": f"fila:{prev_idx}"},
                {"text": f"📋 {fila_index + 1}/{fila_total}", "callback_data": "noop"},
                {"text": "Próxima ▶", "callback_data": f"fila:{next_idx}"},
            ])
        nav_row: List[Dict[str, Any]] = []
        if project_url:
            nav_row.append({"text": "🔗 Abrir 99F", "url": project_url})
        nav_row.append({"text": "🏠 Menu", "callback_data": "cmd:menu"})
        rows.append(nav_row)
        return {"inline_keyboard": rows}

    REJECT_REASON_OPTIONS: Dict[str, str] = {
        "fora_area": "Fora da área",
        "orcamento_baixo": "Orçamento baixo",
        "cliente_ruim": "Cliente ruim",
    }

    @staticmethod
    def _format_client_quality_summary(client_quality: Optional[Dict[str, Any]]) -> str:
        """Formata selo compacto de qualidade do cliente para mensagens no Telegram (Card 14.1)."""
        if not isinstance(client_quality, dict):
            return ""
        summary = str(client_quality.get("summary") or client_quality.get("label") or "").strip()
        return summary

    def format_proposal_message(
        self,
        title: str,
        client_name: str,
        budget_min: Optional[float],
        budget_max: Optional[float],
        proposals_count: int,
        price: float,
        delivery_days: int,
        proposal_text: str,
        prop_id: Optional[int] = None,
        score: float = 0.0,
        project_url: str = "",
        used_gemini: bool = False,
        page_label: str = "",
        client_quality: Optional[Dict[str, Any]] = None,
    ) -> str:
        mode_tag = "🚀 LIVE" if not settings.PROPOSAL_DRY_RUN else "🧪 DRY-RUN"
        ai_tag = "✨ Gemini" if used_gemini else "📝 Proposta"
        budget_str = (
            f"R$ {budget_min:.0f}-{budget_max:.0f}"
            if (budget_min and budget_max and budget_min != budget_max)
            else (f"R$ {(budget_min or budget_max):.0f}" if (budget_min or budget_max) else "A combinar")
        )
        preview = (proposal_text or "").strip()
        if len(preview) > 1300:
            preview = preview[:1300].rstrip() + "\n… (texto completo no painel)"

        page_suffix = f" ({page_label})" if page_label else ""
        header = f"🔔 <b>PROPOSTA #{prop_id}{page_suffix}</b>" if prop_id else "🔔 <b>NOVA OPORTUNIDADE</b>"
        cq_summary = self._format_client_quality_summary(client_quality)
        cq_line = f"🕵️ <b>Qualidade do Cliente:</b> {_esc(cq_summary)}\n" if cq_summary else ""
        return (
            f"{header} • <i>{mode_tag} • {ai_tag} • ⭐ {score:.0f}/100</i>\n\n"
            f"📌 <b>{_esc(title)}</b>\n"
            f"👤 {_esc(client_name)} | 👥 {proposals_count} prop. | 💰 {budget_str}\n"
            f"{cq_line}"
            f"💵 <b>Oferta:</b> R$ {price:.2f} ({delivery_days} dia(s))\n\n"
            f"<pre>{_esc(preview)}</pre>"
        )

    # --- Alertas Proativos disparados pelo Monitor ---

    async def send_proposal_alert(
        self,
        project: Project,
        proposal: GeneratedProposal,
        prop_id: Optional[int] = None,
        score: float = 0.0,
    ) -> bool:
        """Envia alerta interativo com botões inline quando uma proposta vai para a fila."""
        cfg = self._load_config()
        if not cfg.get("notify_proposals", True):
            return False
        msg = self.format_proposal_message(
            title=project.title,
            client_name=project.client.name,
            budget_min=project.budget_min,
            budget_max=project.budget_max,
            proposals_count=project.proposals_count,
            price=proposal.price,
            delivery_days=proposal.delivery_days,
            proposal_text=proposal.text,
            prop_id=prop_id,
            score=score,
            project_url=project.url,
            used_gemini=getattr(proposal, "used_gemini", False),
            client_quality=project.client.quality_badge,
        )
        kb = self.proposal_keyboard(prop_id, project.url)
        return await self.send_message(msg, reply_markup=kb)

    async def send_auto_submitted_confirmation(
        self,
        project: Project,
        proposal: GeneratedProposal,
        prop_id: Optional[int] = None,
        score: float = 0.0,
        simulated: bool = False,
        min_score: float = 90.0,
    ) -> bool:
        """Envia confirmação limpa no Telegram quando uma proposta ≥90% é enviada automaticamente."""
        cfg = self._load_config()
        if not cfg.get("notify_proposals", True):
            return False
        mode_tag = "🧪 DRY-RUN" if simulated else "🚀 LIVE (Enviada no 99F)"
        used = db.get_today_connections_used()
        max_c = db.get_max_connections_per_day()
        preview = (proposal.text or "").strip()
        if len(preview) > 1000:
            preview = preview[:1000].rstrip() + "\n… (texto completo no painel)"
        cq_summary = self._format_client_quality_summary(project.client.quality_badge)
        cq_line = f"🕵️ <b>Qualidade do Cliente:</b> {_esc(cq_summary)}\n" if cq_summary else ""
        msg = (
            f"⚡ <b>PROPOSTA #{prop_id or '-'} ENVIADA AUTOMATICAMENTE!</b>\n"
            f"<i>{mode_tag} • ⭐ Score {score:.0f}/100 (≥ {min_score:.0f}%) • Conexões hoje: {used}/{max_c}</i>\n\n"
            f"📌 <b>{_esc(project.title)}</b>\n"
            f"👤 {_esc(project.client.name)} | 👥 {project.proposals_count} prop.\n"
            f"{cq_line}"
            f"💵 <b>Oferta enviada:</b> R$ {proposal.price:.2f} ({proposal.delivery_days} dia(s))\n\n"
            f"<pre>{_esc(preview)}</pre>"
        )
        kb = {
            "inline_keyboard": [
                [{"text": "🔗 Abrir no 99Freelas", "url": project.url or "https://www.99freelas.com.br/my-proposals"}],
                [
                    {"text": "📈 Minhas Propostas", "callback_data": "cmd:propostas"},
                    {"text": "⚙️ Auto-Envio", "callback_data": "cmd:modo"},
                    {"text": "🏠 Menu", "callback_data": "cmd:menu"},
                ],
            ]
        }
        return await self.send_message(msg, reply_markup=kb)

    def send_scan_activity_alert(self, summary: Dict[str, Any]) -> bool:
        """Notifica no Telegram apenas quando uma varredura aprova oportunidades reais (evita poluição)."""
        cfg = self._load_config()
        if not self.enabled or not cfg.get("notify_scans", True):
            return False
        new_found = int(summary.get("new_found", 0))
        approved = int(summary.get("approved_count", 0))
        if new_found <= 0 or approved <= 0:
            return False
        rejected = int(summary.get("rejected_count", 0))
        total = int(summary.get("total_found", 0))
        cycle = summary.get("cycle_label", "Varredura")
        msg = (
            f"📡 <b>Radar ({_esc(cycle)})</b> — ✅ <b>{approved}</b> aprovado(s)\n"
            f"<i>Lidos: {total} | Novos: {new_found} | Descartados: {rejected} • {_esc(summary.get('timestamp', ''))}</i>"
        )
        kb = {
            "inline_keyboard": [[
                {"text": "📋 Abrir Fila", "callback_data": "cmd:fila"},
                {"text": "📡 Ver Feed", "callback_data": "cmd:feed"},
            ]]
        }
        return self.send_message_sync(msg, reply_markup=kb)

    def send_hourly_report(self) -> bool:
        """Envia relatório executivo periódico no Telegram."""
        cfg = self._load_config()
        if not self.enabled or not cfg.get("notify_hourly", True):
            return False
        text, kb = self._build_resumo_response()
        return self.send_message_sync(text, reply_markup=kb)

    # --- Construtores de Respostas dos Comandos ---

    def _build_menu_response(self) -> tuple[str, Dict[str, Any]]:
        mode = "🚀 LIVE" if not settings.PROPOSAL_DRY_RUN else "🧪 DRY-RUN"
        auto_cfg = db.get_auto_submit_config()
        auto_tag = f"⚡ Auto ≥{auto_cfg['min_score']:.0f}%" if auto_cfg["enabled"] else "✋ Manual"
        pending = len(db.get_pending_proposals())
        used = db.get_today_connections_used()
        text = (
            "🤖 <b>Bot 99Freelas — Central Telegram</b>\n"
            f"<b>{mode}</b> • <b>{auto_tag}</b> • Conexões: <b>{used}/{db.get_max_connections_per_day()}</b> • Fila: <b>{pending}</b>\n\n"
            "Escolha uma ação abaixo para acompanhar ou controlar o bot em tempo real:"
        )
        return text, self.main_menu_keyboard()

    def _build_status_response(self) -> tuple[str, Dict[str, Any]]:
        from bot_99freelas.crawler.controller import monitor_controller
        from bot_99freelas.intelligence.gemini import gemini_service

        st = monitor_controller.get_status()
        cfg = st.get("search_config", {})
        s = st.get("last_scan_summary", {})
        cats = ", ".join(cfg.get("categories", [])) or "nenhuma"
        queries = ", ".join(cfg.get("search_queries", [])) or "nenhum"
        auto_cfg = db.get_auto_submit_config()

        # Observabilidade VPS + Chat ao Vivo + CloudSync (Card 14.4)
        scan_sec = int(st.get("interval_seconds") or 60)
        scan_label = f"{scan_sec // 60}min" if scan_sec >= 60 and scan_sec % 60 == 0 else f"{scan_sec}s"
        chat_sec = int(st.get("chat_interval_seconds") or 25)
        last_chat = st.get("last_chat_sync") or "Aguardando"

        sys_res = st.get("system_resources") or {}
        infra_parts = []
        if sys_res.get("ram_total_mb"):
            infra_parts.append(
                f"RAM {sys_res['ram_used_mb']}/{sys_res['ram_total_mb']} MB ({sys_res['ram_percent']}%)"
            )
        if sys_res.get("disk_total_gb"):
            infra_parts.append(
                f"Disco {sys_res['disk_used_gb']}/{sys_res['disk_total_gb']} GB ({sys_res['disk_percent']}%)"
            )
        if sys_res.get("db_size_kb"):
            infra_parts.append(f"DB {sys_res['db_size_kb']:.0f} KB")
        infra_line = " | ".join(infra_parts) if infra_parts else "Métricas locais"

        cs = st.get("cloud_sync") or {}
        if cs.get("enabled"):
            last_push_raw = cs.get("last_push_at") or ""
            push_hhmm = last_push_raw[11:16] if len(last_push_raw) >= 16 else "ativo"
            cs_line = f"☁️ <b>Ativo</b> (sync: {push_hhmm})" if not cs.get("last_error") else f"⚠️ {_esc(str(cs['last_error'])[:60])}"
        else:
            cs_line = "Desativado"

        text = (
            "📊 <b>STATUS EM TEMPO REAL — BOT 99FREELAS</b>\n\n"
            f"• Monitor: {'🟢 <b>Ativo</b>' if st.get('running') else '⏸️ <b>Pausado</b>'} (Ciclos: {st.get('cycles_completed', 0)})\n"
            f"• Modo de envio: {'🚀 <b>LIVE (Real)</b>' if not st.get('proposal_dry_run') else '🧪 <b>DRY-RUN</b>'}\n"
            f"• Auto-Envio: {'⚡ <b>ATIVO (≥ ' + str(int(auto_cfg['min_score'])) + '%)</b>' if auto_cfg['enabled'] else '✋ <b>Desativado</b>'}\n"
            f"• Sessão 99Freelas: {'🔑 <b>Conectada</b>' if st.get('session_valid') else '⚠️ <b>Desconectada</b>'}\n"
            f"• Gemini IA: {'✨ <b>' + _esc(gemini_service.model) + '</b>' if gemini_service.is_configured() else 'Off'}\n"
            f"• Conexões hoje: <b>{st.get('connections_used', 0)}/{st.get('max_connections', 3)}</b>\n"
            f"• Fila de aprovação: <b>{len(db.get_pending_proposals())}</b>\n"
            f"• Última varredura: <b>{_esc(st.get('last_scan', '-'))}</b> (a cada {scan_label})\n"
            f"  └ Fontes: {s.get('urls_scanned', 0)} | Lidos: {s.get('total_found', 0)} | Novos: {s.get('new_found', 0)}\n\n"
            f"🖥️ <b>VPS &amp; Chat ao Vivo:</b>\n"
            f"• Chat ao Vivo: <b>a cada {chat_sec}s</b> (últ. ping: <b>{_esc(last_chat)}</b>)\n"
            f"• Recursos: <code>{_esc(infra_line)}</code>\n"
            f"• CloudSync: {cs_line}\n\n"
            f"🎯 <b>O que o bot está buscando agora:</b>\n"
            f"• Categorias: <code>{_esc(cats)}</code>\n"
            f"• Buscas (?q=): <code>{_esc(queries)}</code>\n"
            f"• Ordem: <code>{_esc(cfg.get('sort_order', 'mais-recentes'))}</code> | Máx. propostas: <b>{cfg.get('max_proposals', 15)}</b> | Mín.: <b>R$ {cfg.get('min_budget', 100):.0f}</b>"
        )
        kb = {
            "inline_keyboard": [
                [
                    {"text": "🔄 Atualizar Status", "callback_data": "cmd:status"},
                    {"text": "⚡ Buscar Agora", "callback_data": "cmd:buscar"},
                ],
                [
                    {"text": "📡 Feed Recente", "callback_data": "cmd:feed"},
                    {"text": "📋 Fila", "callback_data": "cmd:fila"},
                    {"text": "🏠 Menu", "callback_data": "cmd:menu"},
                ],
            ]
        }
        return text, kb

    def _build_resumo_response(self) -> tuple[str, Dict[str, Any]]:
        m = db.get_hourly_metrics()
        reasons_lines = ""
        if m.get("top_rejection_reasons"):
            reasons_lines = "\n🚫 <b>Principais motivos de descarte:</b>\n" + "\n".join(
                f"• {_esc(r[:90])} ({c}x)" for r, c in m["top_rejection_reasons"]
            )
        text = (
            "📈 <b>RELATÓRIO EXECUTIVO — ÚLTIMA 1 HORA</b>\n\n"
            f"• Varreduras (novos): <b>{m.get('projects_scanned', 0)}</b> projetos\n"
            f"• Aprovados: <b>{m.get('projects_approved', 0)}</b> | Descartados: <b>{m.get('projects_rejected', 0)}</b>\n"
            f"• Total no feed: <b>{m.get('total_projects_stored', 0)}</b> projetos\n"
            f"• Propostas aguardando revisão: <b>{m.get('pending_proposals', 0)}</b>\n"
            f"• Conexões usadas hoje: <b>{m.get('connections_used_today', 0)}</b> (Restantes: {m.get('connections_remaining', 0)})"
            f"{reasons_lines}"
        )
        return text, self.main_menu_keyboard()

    def _build_logs_response(self) -> tuple[str, Dict[str, Any]]:
        from bot_99freelas.crawler.controller import monitor_controller
        logs = monitor_controller.get_logs(limit=12)
        if not logs:
            body = "Nenhum log registrado ainda."
        else:
            body = "\n".join(logs[-12:])
        text = f"🖥️ <b>ÚLTIMOS LOGS DO BOT (AO VIVO)</b>\n\n<pre>{_esc(body)}</pre>"
        kb = {
            "inline_keyboard": [[
                {"text": "🔄 Atualizar Logs", "callback_data": "cmd:logs"},
                {"text": "⚡ Buscar Agora", "callback_data": "cmd:buscar"},
                {"text": "🏠 Menu", "callback_data": "cmd:menu"},
            ]]
        }
        return text, kb

    def _build_feed_response(self, page: int = 0, filter_mode: str = "all") -> tuple[str, Dict[str, Any]]:
        projs = list(db._data.get("projects", {}).values())
        projs.reverse()
        if not projs:
            return (
                "📡 <b>Feed vazio no momento.</b>\nToque em <b>⚡ Buscar Agora</b> ou digite <code>/buscar python</code>!",
                self.main_menu_keyboard(),
            )

        mode = filter_mode if filter_mode in ("all", "approved", "low", "fresh") else "all"
        filtered = projs
        if mode == "approved":
            filtered = [p for p in projs if p.get("status") in ("approved", "proposal_sent")]
        elif mode == "low":
            filtered = [p for p in projs if int(p.get("proposals_count") or 0) <= 5]
        elif mode == "fresh":
            from datetime import datetime as _dt
            now_dt = _dt.now()
            fresh_list = []
            for p in projs:
                raw_pub = p.get("published_at")
                if raw_pub:
                    try:
                        dt = _dt.fromisoformat(str(raw_pub))
                        if (now_dt - dt).total_seconds() <= 7200:
                            fresh_list.append(p)
                    except Exception:
                        pass
            filtered = fresh_list

        filter_labels = {
            "all": "Todos",
            "approved": "✅ Aprovados",
            "low": "👥 ≤5 prop.",
            "fresh": "🔥 Recentes (<2h)",
        }

        per_page = 5
        total_pages = max(1, (len(filtered) + per_page - 1) // per_page)
        page = max(0, min(page, total_pages - 1))
        start = page * per_page
        slice_projs = filtered[start : start + per_page]

        lines = [
            f"📡 <b>FEED DE PROJETOS — {filter_labels[mode]}</b> "
            f"<i>(Pág. {page + 1}/{total_pages} • {len(filtered)} projetos)</i>\n"
        ]
        kb_rows: List[List[Dict[str, Any]]] = [
            [
                {"text": ("• Todos •" if mode == "all" else "Todos"), "callback_data": "feedpage:0:all"},
                {"text": ("• ✅ Aprov •" if mode == "approved" else "✅ Aprov"), "callback_data": "feedpage:0:approved"},
                {"text": ("• 👥 ≤5 •" if mode == "low" else "👥 ≤5"), "callback_data": "feedpage:0:low"},
                {"text": ("• 🔥 2h •" if mode == "fresh" else "🔥 2h"), "callback_data": "feedpage:0:fresh"},
            ]
        ]

        if not slice_projs:
            lines.append("<i>Nenhum projeto neste filtro agora. Troque o filtro acima ou use <code>/buscar termo</code>!</i>")
        else:
            for idx, p in enumerate(slice_projs, start + 1):
                pid = str(p.get("id", ""))
                st_icon = "✅" if p.get("status") in ("approved", "proposal_sent") else "❌"
                excl_tag = " ⭐Pro" if p.get("is_exclusive") else ""
                short_title = (p.get("title") or "Projeto")[:44]
                cq_badge = (p.get("client_quality") or {}).get("label", "")
                cq_suffix = f" | {_esc(cq_badge)}" if cq_badge else ""
                lines.append(
                    f"{idx}. {st_icon}{excl_tag} <b>{_esc(short_title)}</b>\n"
                    f"   👥 {p.get('proposals_count', 0)} prop. | ⭐ {float(p.get('score') or 0):.0f}/100{cq_suffix}"
                )
                kb_rows.append([
                    {"text": f"{idx}. {st_icon} {short_title[:36]}", "callback_data": f"projview:{pid}:{page}"},
                ])

        if total_pages > 1:
            prev_p = (page - 1) % total_pages
            next_p = (page + 1) % total_pages
            kb_rows.append([
                {"text": "◀ Anterior", "callback_data": f"feedpage:{prev_p}:{mode}"},
                {"text": f"{page + 1}/{total_pages}", "callback_data": "noop"},
                {"text": "Próxima ▶", "callback_data": f"feedpage:{next_p}:{mode}"},
            ])
        kb_rows.append([
            {"text": "⚡ Buscar Agora", "callback_data": "cmd:buscar"},
            {"text": "🏠 Menu", "callback_data": "cmd:menu"},
        ])
        return "\n".join(lines), {"inline_keyboard": kb_rows}

    def _build_project_detail_response(self, proj_id: str, back_page: int = 0) -> tuple[str, Dict[str, Any]]:
        p = db.get_project(proj_id)
        if not p:
            return "❌ Projeto não encontrado.", self.main_menu_keyboard()
        st_icon = "✅ Aprovado" if p.get("status") in ("approved", "proposal_sent") else "❌ Descartado"
        excl_tag = " • ⭐ Exclusivo Pro" if p.get("is_exclusive") else ""
        bmin, bmax = p.get("budget_min"), p.get("budget_max")
        budget_str = (
            f"R$ {bmin:.0f}-{bmax:.0f}"
            if (bmin and bmax and bmin != bmax)
            else (f"R$ {(bmin or bmax):.0f}" if (bmin or bmax) else "A combinar")
        )
        desc = (p.get("description") or "").strip()
        if len(desc) > 600:
            desc = desc[:600].rstrip() + "…"
        reason = (p.get("reasons") or "").split(";")[0][:120]
        url = p.get("url") or f"https://www.99freelas.com.br/project/{proj_id}"
        cq_summary = self._format_client_quality_summary(p.get("client_quality"))
        cq_line = f"🕵️ <b>Cliente:</b> {_esc(cq_summary)}\n" if cq_summary else ""
        text = (
            f"📌 <b>{_esc(p.get('title') or 'Projeto 99Freelas')}</b>\n"
            f"<i>{st_icon}{excl_tag} • ⭐ {float(p.get('score') or 0):.0f}/100</i>\n\n"
            f"👤 {_esc(p.get('client_name') or 'Cliente')} | 👥 {p.get('proposals_count', 0)} prop. | 💰 {budget_str}\n"
            f"{cq_line}"
            + (f"🎯 Motivo: <i>{_esc(reason)}</i>\n\n" if reason else "\n")
            + f"{_esc(desc)}"
        )
        kb = {
            "inline_keyboard": [
                [
                    {"text": "🤖 Analisar IA", "callback_data": f"analyze:{proj_id}"},
                    {"text": "✍️ Gerar Proposta", "callback_data": f"propose:{proj_id}"},
                ],
                [
                    {"text": "🔗 Abrir 99F", "url": url},
                    {"text": "◀ Voltar ao Feed", "callback_data": f"feedpage:{back_page}"},
                ],
            ]
        }
        return text, kb

    def _build_chat_response(self, page: int = 0, refresh: bool = True) -> tuple[str, Dict[str, Any]]:
        from bot_99freelas.chat.monitor import chat_monitor

        convs = chat_monitor.refresh_conversations_cache() if refresh else chat_monitor.get_conversations()
        if not convs:
            convs = chat_monitor.refresh_conversations_cache()

        if not convs:
            return (
                "💬 <b>Nenhuma conversa encontrada no 99Freelas ainda.</b>\nQuando clientes responderem suas propostas, elas aparecerão aqui em tempo real!",
                self.main_menu_keyboard(),
            )

        per_page = 5
        total_pages = max(1, (len(convs) + per_page - 1) // per_page)
        page = max(0, min(page, total_pages - 1))
        start = page * per_page
        slice_convs = convs[start : start + per_page]

        unread_total = sum(1 for c in convs if not c.get("read") and not c.get("sent_by_me"))
        unread_hdr = f" • 🔴 {unread_total} não lida(s)" if unread_total else ""
        lines = [f"💬 <b>CONVERSAS 99FREELAS</b> <i>(Pág. {page + 1}/{total_pages}{unread_hdr})</i>\n"]
        kb_rows: List[List[Dict[str, Any]]] = []
        for idx, c in enumerate(slice_convs, start + 1):
            cid = str(c.get("conversation_id", ""))
            who = "Você" if c.get("sent_by_me") else (c.get("sender_name") or "Cliente")
            unread = "🔴 " if (not c.get("read") and not c.get("sent_by_me")) else ""
            snippet = (c.get("last_text") or "").replace("\n", " ").strip()[:65]
            sender = (c.get("sender_name") or "Cliente")[:22]
            proj_t = (c.get("project_title") or "Conversa")[:34]
            lines.append(
                f"{idx}. {unread}<b>{_esc(sender)}</b> — {_esc(proj_t)}\n"
                f"   <i>{_esc(who)}: {_esc(snippet)}</i>"
            )
            btn_label = f"{idx}. {unread}{sender} — {proj_t}"[:42]
            kb_rows.append([
                {"text": btn_label, "callback_data": f"chatview:{cid}:{page}"},
            ])

        if total_pages > 1:
            prev_p = (page - 1) % total_pages
            next_p = (page + 1) % total_pages
            kb_rows.append([
                {"text": "◀ Anterior", "callback_data": f"chatpage:{prev_p}"},
                {"text": f"{page + 1}/{total_pages}", "callback_data": "noop"},
                {"text": "Próxima ▶", "callback_data": f"chatpage:{next_p}"},
            ])
        kb_rows.append([
            {"text": "🔄 Atualizar", "callback_data": f"chatpage:{page}"},
            {"text": "🏠 Menu", "callback_data": "cmd:menu"},
        ])
        return "\n".join(lines), {"inline_keyboard": kb_rows}

    def _build_chat_detail_response(self, conv_id: str, back_page: int = 0) -> tuple[str, Dict[str, Any]]:
        """Mostra o histórico recente (ordem cronológica) de uma única conversa com botões de ação no mesmo card."""
        from datetime import datetime as _dt
        from bot_99freelas.chat.monitor import chat_monitor

        thread = chat_monitor.get_conversation_thread(conv_id, limit=12)
        conv = thread.get("conversation") or {}
        msgs = thread.get("messages") or []
        chat_url = conv.get("chat_url") or f"https://www.99freelas.com.br/talk/{conv_id}"
        sender_name = conv.get("sender_name") or "Cliente"
        proj_title = conv.get("project_title") or f"Conversa #{conv_id}"

        lines = [
            f"💬 <b>{_esc(sender_name)}</b> <i>(#{_esc(conv_id)})</i>",
            f"📌 {_esc(proj_title)}\n",
        ]
        if not msgs:
            lines.append("<i>Nenhuma mensagem carregada ainda.</i>")
        else:
            for m in msgs[-6:]:
                ts_label = ""
                ts_ms = int(m.get("timestamp_ms") or 0)
                if ts_ms > 0:
                    try:
                        ts_label = f" <i>[{_dt.fromtimestamp(ts_ms / 1000.0).strftime('%H:%M')}]</i>"
                    except Exception:
                        ts_label = ""
                prefix = f"🙋 <b>Você{ts_label}:</b>" if m.get("is_from_me") else f"👤 <b>{_esc(m.get('sender_name') or sender_name)}{ts_label}:</b>"
                body = (m.get("text") or "").strip()
                if len(body) > 320:
                    body = body[:320].rstrip() + "…"
                lines.append(f"{prefix} {_esc(body)}")

        suggested = (conv.get("suggested_reply") or "").strip()
        if suggested:
            lines.append(f"\n💡 <b>Sugestão pronta:</b>\n<pre>{_esc(suggested[:900])}</pre>")

        lines.append(f"\n✏️ Responder manual: <code>/r {_esc(conv_id)} sua mensagem</code>")

        kb_rows: List[List[Dict[str, Any]]] = []
        if suggested:
            kb_rows.append([
                {"text": "📤 Enviar Resposta IA", "callback_data": f"chat_send:{conv_id}"},
                {"text": "✨ Reescrever IA", "callback_data": f"chat_regen:{conv_id}:{back_page}"},
            ])
        else:
            kb_rows.append([
                {"text": "✨ Sugerir Resposta IA", "callback_data": f"chat_regen:{conv_id}:{back_page}"},
                {"text": "🔄 Atualizar", "callback_data": f"chatview:{conv_id}:{back_page}"},
            ])
        kb_rows.append([
            {"text": "📋 Mini-Escopo", "callback_data": f"chat_close:{conv_id}:mini_scope:{back_page}"},
            {"text": "🛡️ Orçar Extra", "callback_data": f"chat_close:{conv_id}:extra_scope:{back_page}"},
        ])
        nav_row = [
            {"text": "🔄 Atualizar", "callback_data": f"chatview:{conv_id}:{back_page}"} if suggested else {"text": "🔗 Abrir 99F", "url": chat_url},
            {"text": "◀ Conversas", "callback_data": f"chatpage:{back_page}"},
            {"text": "🏠 Menu", "callback_data": "cmd:menu"},
        ]
        if suggested:
            kb_rows.append([{"text": "🔗 Abrir no 99Freelas", "url": chat_url}])
        kb_rows.append(nav_row)
        return "\n".join(lines), {"inline_keyboard": kb_rows}

    def _build_propostas_response(self) -> tuple[str, Dict[str, Any]]:
        """Mostra status real das propostas enviadas em /my-proposals no 99Freelas (Card 10.4)."""
        from bot_99freelas.crawler.proposals_tracker import my_proposals_tracker
        my_proposals_tracker.sync_and_notify()
        items = my_proposals_tracker.get_tracked_proposals()
        if not items:
            return (
                "📈 <b>Nenhuma proposta encontrada em /my-proposals no 99Freelas.</b>",
                self.main_menu_keyboard(),
            )
        lines = [f"📈 <b>MINHAS PROPOSTAS NO 99FREELAS</b> <i>({len(items)} enviadas)</i>\n"]
        kb_rows: List[List[Dict[str, Any]]] = []
        for idx, it in enumerate(items[:6], 1):
            st = it.get("status_label", "?")
            low = st.lower()
            ic = "🎉" if any(k in low for k in ("aceit", "andamento")) else ("❌" if any(k in low for k in ("rejeit", "recus", "cancel")) else "⏳")
            title = (it.get("project_title") or "")[:44]
            url = it.get("project_url") or "https://www.99freelas.com.br/my-proposals"
            lines.append(
                f"{idx}. {ic} <a href=\"{_esc(url)}\"><b>{_esc(title)}</b></a>\n"
                f"   <b>{_esc(st)}</b> | 💰 R$ {float(it.get('offer_value') or 0):.2f} | 📅 {_esc(it.get('sent_date') or '-')}"
            )
        kb_rows.append([
            {"text": "🔄 Atualizar", "callback_data": "cmd:propostas"},
            {"text": "🔗 Ver Todas no 99F", "url": "https://www.99freelas.com.br/my-proposals"},
            {"text": "🏠 Menu", "callback_data": "cmd:menu"},
        ])
        return "\n".join(lines), {"inline_keyboard": kb_rows}

    def _build_filtros_response(self) -> tuple[str, Dict[str, Any]]:
        """Exibe e permite calibrar filtros de busca direto pelo Telegram (Card 10.5)."""
        cfg = db.get_search_config()
        cats = ", ".join(cfg.get("categories", [])) or "-"
        qs = ", ".join(cfg.get("search_queries", [])) or "-"
        bl = ", ".join(cfg.get("blacklist_keywords", [])[:8]) or "-"
        text = (
            "🎯 <b>FILTROS DE BUSCA ATIVOS</b>\n\n"
            f"• Concorrência máx.: <b>{cfg.get('max_proposals', 15)} propostas</b>\n"
            f"• Orçamento mínimo: <b>R$ {float(cfg.get('min_budget', 100)):.0f}</b>\n"
            f"• Ordenação: <code>{_esc(cfg.get('sort_order', 'mais-recentes'))}</code> ({cfg.get('pages_to_scan', 2)} pág.)\n"
            f"• Categorias: <code>{_esc(cats)}</code>\n"
            f"• Buscas (?q=): <code>{_esc(qs)}</code>\n"
            f"• Blacklist: <code>{_esc(bl)}</code>\n\n"
            "💡 Comandos rápidos:\n"
            "<code>/blacklist add wordpress</code>\n"
            "<code>/busca add n8n</code>"
        )
        kb = {
            "inline_keyboard": [
                [
                    {"text": "👥 Máx -5", "callback_data": "flt:max:-5"},
                    {"text": "👥 Máx +5", "callback_data": "flt:max:+5"},
                ],
                [
                    {"text": "💰 Mín -50", "callback_data": "flt:min:-50"},
                    {"text": "💰 Mín +50", "callback_data": "flt:min:+50"},
                ],
                [
                    {"text": "🔄 Reavaliar Feed", "callback_data": "flt:reeval"},
                    {"text": "🏠 Menu", "callback_data": "cmd:menu"},
                ],
            ]
        }
        return text, kb

    def _build_estrategia_response(self) -> tuple[str, Dict[str, Any]]:
        """Exibe e permite alternar a estratégia de precificação (Card 12.1)."""
        cur = str(db.get_search_config().get("pricing_strategy", "conquista")).lower()
        labels = {
            "conquista": "🎯 Conquista (Conta Nova • -30%)",
            "equilibrado": "⚖️ Equilibrado (-15%)",
            "premium": "💎 Margem Cheia (Premium • 0%)",
        }
        text = (
            "💰 <b>ESTRATÉGIA DE PRECIFICAÇÃO IA</b>\n\n"
            f"• Modo ativo: <b>{labels.get(cur, cur)}</b>\n\n"
            "• <b>🎯 Conquista:</b> preços de entrada e prazos ágeis para fechar as primeiras 5⭐.\n"
            "• <b>⚖️ Equilibrado:</b> competitividade + boa margem.\n"
            "• <b>💎 Premium:</b> valor cheio de mercado para maior ticket."
        )
        kb = {
            "inline_keyboard": [
                [{"text": ("✅ 🎯 Conquista (-30%)" if cur == "conquista" else "🎯 Conquista (-30%)"), "callback_data": "strat:conquista"}],
                [{"text": ("✅ ⚖️ Equilibrado (-15%)" if cur == "equilibrado" else "⚖️ Equilibrado (-15%)"), "callback_data": "strat:equilibrado"}],
                [{"text": ("✅ 💎 Margem Cheia" if cur == "premium" else "💎 Margem Cheia"), "callback_data": "strat:premium"}],
                [{"text": "🏠 Menu", "callback_data": "cmd:menu"}],
            ]
        }
        return text, kb

    def _build_followup_response(self, index: int = 0) -> tuple[str, Dict[str, Any]]:
        """Lista conversas paradas há >= 24h uma por vez para envio de follow-up com 1 toque (Card 12.2)."""
        from bot_99freelas.chat.monitor import chat_monitor
        items = chat_monitor.get_stale_followups()
        hours_cfg = db.get_search_config().get("followup_hours", 24)
        if not items:
            return (
                f"🔁 <b>Radar de Follow-up limpo!</b>\nNenhuma conversa parada há ≥ {hours_cfg}h aguardando retorno no momento.",
                {
                    "inline_keyboard": [[
                        {"text": "💬 Conversas 99F", "callback_data": "cmd:chat"},
                        {"text": "🏠 Menu", "callback_data": "cmd:menu"},
                    ]]
                },
            )
        total = len(items)
        idx = max(0, min(index, total - 1))
        it = items[idx]
        cid = it["conversation_id"]
        draft = (it.get("followup_draft") or "").strip()
        prio_ic = "🔥" if it.get("priority") == "alta" else "🕒"
        text = (
            f"🔁 <b>RADAR DE FOLLOW-UP</b> <i>({idx + 1}/{total})</i>\n\n"
            f"👤 <b>{_esc(it['sender_name'])}</b> | {prio_ic} parado há <b>{it['hours_silent']:.0f}h</b>\n"
            f"📌 {_esc(it['project_title'])}\n"
            + (f"💰 Oferta: R$ {it['price']:.2f}\n" if it.get("price") else "")
            + f"💬 Última: <i>{_esc((it.get('last_text') or '')[:180])}</i>\n"
            + (f"\n💡 <b>Follow-up pronto:</b>\n<pre>{_esc(draft[:700])}</pre>" if draft else "\n<i>Toque em ✨ Gerar Follow-up IA para preparar uma mensagem curta.</i>")
        )
        kb_rows: List[List[Dict[str, Any]]] = []
        if draft:
            kb_rows.append([
                {"text": "📤 Enviar Follow-up", "callback_data": f"fu:send:{cid}"},
                {"text": "✨ Reescrever", "callback_data": f"fu:gen:{cid}:{idx}"},
            ])
        else:
            kb_rows.append([
                {"text": "✨ Gerar Follow-up IA", "callback_data": f"fu:gen:{cid}:{idx}"},
                {"text": "📤 Gerar & Enviar", "callback_data": f"fu:send:{cid}"},
            ])
        kb_rows.append([
            {"text": "🔕 Ignorar", "callback_data": f"fu:dismiss:{cid}:{idx}"},
            {"text": "💬 Abrir Conversa", "callback_data": f"chatview:{cid}:0"},
        ])
        if total > 1:
            prev_i = (idx - 1) % total
            next_i = (idx + 1) % total
            kb_rows.append([
                {"text": "◀ Anterior", "callback_data": f"fu:view:{prev_i}"},
                {"text": f"{idx + 1}/{total}", "callback_data": "noop"},
                {"text": "Próxima ▶", "callback_data": f"fu:view:{next_i}"},
            ])
        kb_rows.append([{"text": "🏠 Menu", "callback_data": "cmd:menu"}])
        return text, {"inline_keyboard": kb_rows}

    def _build_conversao_response(self, with_diagnosis: bool = False) -> tuple[str, Dict[str, Any]]:
        """Exibe funil real de conversão e diagnóstico IA no Telegram (Card 12.4)."""
        from bot_99freelas.dashboard.analytics import analytics_service
        if with_diagnosis:
            diag_res = analytics_service.generate_diagnosis()
            rep = diag_res["report"]
            diag_txt = diag_res["diagnosis"]
        else:
            rep = analytics_service.build_report()
            diag_txt = ""
        f = rep["funnel"]
        b = rep["breakdowns"]
        lines = [
            "📊 <b>ANALYTICS DE CONVERSÃO (FUNIL REAL)</b>\n",
            f"• Projetos vistos: <b>{f['projects_seen']}</b> ({f['approval_rate']}% aprovados)",
            f"• Propostas enviadas: <b>{f['proposals_sent']}</b> (ticket médio R$ {f['avg_ticket_sent']:.0f})",
            f"• Respostas no chat: <b>{f['proposals_replied']}</b> (<b>{f['reply_rate']}%</b>)",
            f"• Contratos fechados: <b>{f['proposals_accepted']}</b> (<b>{f['win_rate']}%</b> | R$ {f['total_revenue']:.2f})\n",
        ]
        if b["by_competition"]:
            top_c = b["by_competition"][0]
            lines.append(f"🏆 Melhor concorrência: <b>{_esc(top_c['label'])}</b> ({top_c['reply_rate']}% resp.)")
        if b["by_style"]:
            top_s = b["by_style"][0]
            lines.append(f"✍️ Melhor estilo: <b>{_esc(top_s['label'])}</b> ({top_s['reply_rate']}% resp.)")
        if diag_txt:
            lines.append(f"\n🤖 <b>Diagnóstico IA:</b>\n{_esc(diag_txt[:1100])}")
        else:
            for ins in rep["insights"][:3]:
                lines.append(f"• {_esc(ins)}")
        kb = {
            "inline_keyboard": [
                [
                    {"text": "🤖 Diagnóstico IA", "callback_data": "conv:diag"},
                    {"text": "🔄 Atualizar", "callback_data": "cmd:conversao"},
                ],
                [
                    {"text": "💰 Estratégia", "callback_data": "cmd:estrategia"},
                    {"text": "🏠 Menu", "callback_data": "cmd:menu"},
                ],
            ]
        }
        return "\n".join(lines), kb

    def _build_modo_response(self) -> tuple[str, Dict[str, Any]]:
        is_dry = settings.PROPOSAL_DRY_RUN
        auto_cfg = db.get_auto_submit_config()
        auto_on = bool(auto_cfg["enabled"])
        auto_min = float(auto_cfg["min_score"])
        text = (
            "⚙️ <b>MODO DE ENVIO &amp; AUTO-ENVIO</b>\n\n"
            f"• Envio: {'🧪 <b>DRY-RUN (Simulação)</b>' if is_dry else '🚀 <b>LIVE (Envio Real no 99Freelas)</b>'}\n"
            f"• Auto-Envio (≥ {auto_min:.0f}%): {'⚡ <b>ATIVO</b> (envia direto e manda só confirmação)' if auto_on else '✋ <b>DESATIVADO</b> (pede aprovação em tudo)'}\n\n"
            "<i>Trava de segurança: o auto-envio só dispara quando o Gemini IA valida a oportunidade com nota ≥ "
            f"{auto_min:.0f}/100 e dentro do limite diário ({db.get_today_connections_used()}/{db.get_max_connections_per_day()}).</i>"
        )
        kb = {
            "inline_keyboard": [
                [
                    {"text": "🚀 Ativar LIVE (Real)", "callback_data": "mode:live"},
                    {"text": "🧪 Ativar DRY-RUN", "callback_data": "mode:dry"},
                ],
                [
                    {"text": f"⚡ Auto ≥{auto_min:.0f}% ON", "callback_data": "auto:on"},
                    {"text": "✋ Auto OFF", "callback_data": "auto:off"},
                ],
                [{"text": "🏠 Menu", "callback_data": "cmd:menu"}],
            ]
        }
        return text, kb

    def _build_fila_response(self, index: int = 0) -> tuple[str, Dict[str, Any]]:
        """Constrói 1 proposta por vez com navegação ◀ Anterior / Próxima ▶ (sem flood no Telegram)."""
        pending = db.get_pending_proposals()
        if not pending:
            return (
                "📋 <b>Fila de Aprovação vazia!</b>\nNenhuma proposta aguardando revisão agora. Você pode abrir o <b>📡 Feed</b> e gerar uma proposta com IA.",
                {
                    "inline_keyboard": [[
                        {"text": "📡 Ver Feed", "callback_data": "cmd:feed"},
                        {"text": "⚡ Buscar Agora", "callback_data": "cmd:buscar"},
                        {"text": "🏠 Menu", "callback_data": "cmd:menu"},
                    ]]
                },
            )
        total = len(pending)
        idx = max(0, min(index, total - 1))
        p = pending[idx]
        msg = self.format_proposal_message(
            title=p.get("project_title", "Projeto 99Freelas"),
            client_name=p.get("client_name", "Cliente"),
            budget_min=p.get("budget_min"),
            budget_max=p.get("budget_max"),
            proposals_count=int(p.get("proposals_count", 0)),
            price=float(p.get("price", 0.0)),
            delivery_days=int(p.get("delivery_days", 2)),
            proposal_text=p.get("proposal_text", ""),
            prop_id=p.get("id"),
            score=float(p.get("score", 0.0)),
            project_url=p.get("project_url", ""),
            page_label=f"{idx + 1}/{total}" if total > 1 else "",
            client_quality=p.get("client_quality"),
        )
        kb = self.proposal_keyboard(
            p.get("id"),
            p.get("project_url", ""),
            fila_index=idx,
            fila_total=total,
        )
        return msg, kb

    def _send_fila(self, target_chat: str, index: int = 0, msg_id: Optional[int] = None) -> None:
        text, kb = self._build_fila_response(index=index)
        if msg_id:
            self.edit_message_text(target_chat, msg_id, text, reply_markup=kb)
        else:
            self.send_message_sync(text, chat_id=target_chat, reply_markup=kb, force=True)

    # --- Processador Principal do Webhook (/api/webhook/telegram) ---

    def _is_authorized_chat(self, incoming_chat_id: str, auto_pair_command: bool = False) -> tuple[bool, bool]:
        """Valida se o chat_id pertence ao dono; se ainda não houver chat_id salvo, faz pareamento automático."""
        saved_chat = self.chat_id
        if not saved_chat:
            if auto_pair_command and incoming_chat_id:
                self.save_config({"chat_id": str(incoming_chat_id), "enabled": True})
                logger.info(f"Telegram pareado automaticamente com chat_id={incoming_chat_id}")
                return True, True
            return False, False
        return str(incoming_chat_id) == str(saved_chat), False

    def handle_webhook_update(self, update: Dict[str, Any]) -> Dict[str, Any]:
        """Processa updates oficiais do Telegram (comandos de texto e cliques em botões inline)."""
        if not isinstance(update, dict):
            return {"ok": False, "ignored": True}

        # 1. Clique em botão inline (callback_query)
        if "callback_query" in update:
            cq = update["callback_query"] or {}
            cq_id = cq.get("id", "")
            data = str(cq.get("data", "") or "")
            msg_obj = cq.get("message") or {}
            chat_id = str((msg_obj.get("chat") or {}).get("id", ""))
            msg_id = msg_obj.get("message_id")

            authorized, _ = self._is_authorized_chat(chat_id, auto_pair_command=False)
            if not authorized:
                if cq_id:
                    self.answer_callback_query(cq_id, "⛔ Chat não autorizado.", show_alert=True)
                return {"ok": True, "unauthorized": True}

            return self._handle_callback(cq_id, chat_id, msg_id, data)

        # 2. Mensagem / Comando de texto
        msg = update.get("message") or update.get("edited_message")
        if not msg:
            return {"ok": True, "ignored": True}

        chat_id = str((msg.get("chat") or {}).get("id", ""))
        text = str(msg.get("text") or "").strip()
        if not chat_id or not text:
            return {"ok": True, "ignored": True}

        cmd_word = text.split()[0].lower().split("@")[0]
        is_start = cmd_word in ("/start", "/menu", "oi", "ola", "olá", "menu")
        authorized, just_paired = self._is_authorized_chat(chat_id, auto_pair_command=is_start)
        if not authorized:
            return {"ok": True, "unauthorized": True}

        if just_paired:
            self.send_message_sync(
                f"✅ <b>Telegram conectado com sucesso!</b>\n"
                f"Seu Chat ID pareado: <code>{_esc(chat_id)}</code>\n"
                f"Agora você receberá alertas em tempo real e pode aprovar propostas direto por aqui.",
                chat_id=chat_id,
                force=True,
            )

        return self._handle_command(chat_id, text)

    def _handle_command(self, chat_id: str, raw_text: str) -> Dict[str, Any]:
        parts = raw_text.strip().split()
        cmd = parts[0].lower().split("@")[0]

        if cmd in ("/start", "/menu", "menu", "oi", "ola", "olá"):
            text, kb = self._build_menu_response()
            self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "command": "menu"}

        if cmd in ("/status", "status"):
            text, kb = self._build_status_response()
            self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "command": "status"}

        if cmd in ("/fila", "fila"):
            self._send_fila(chat_id)
            return {"ok": True, "command": "fila"}

        if cmd in ("/feed", "feed"):
            text, kb = self._build_feed_response()
            self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "command": "feed"}

        if cmd in ("/chat", "chat", "/conversas"):
            text, kb = self._build_chat_response()
            self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "command": "chat"}

        if cmd in ("/propostas", "propostas"):
            text, kb = self._build_propostas_response()
            self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "command": "propostas"}

        if cmd in ("/filtros", "filtros"):
            text, kb = self._build_filtros_response()
            self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "command": "filtros"}

        if cmd in ("/estrategia", "/estratégia", "estrategia"):
            text, kb = self._build_estrategia_response()
            self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "command": "estrategia"}

        if cmd in ("/followup", "/followups", "followup"):
            text, kb = self._build_followup_response()
            self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "command": "followup"}

        if cmd in ("/conversao", "/conversão", "/analytics", "conversao"):
            text, kb = self._build_conversao_response()
            self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "command": "conversao"}

        if cmd in ("/preco", "/preço"):
            if len(parts) < 3 or not parts[1].isdigit():
                self.send_message_sync("⚠️ Use: <code>/preco &lt;id_proposta&gt; &lt;valor&gt;</code> (ex.: <code>/preco 2 250</code>)", chat_id=chat_id, force=True)
                return {"ok": False, "command": "preco"}
            prop_id = int(parts[1])
            val_str = parts[2].replace("R$", "").replace(".", "").replace(",", ".").strip()
            try:
                new_val = float(val_str)
            except ValueError:
                self.send_message_sync("⚠️ Valor inválido. Exemplo: <code>/preco 2 250</code>", chat_id=chat_id, force=True)
                return {"ok": False, "command": "preco"}
            ok, msg, updated_price = db.update_proposal_price(prop_id, new_val)
            self.send_message_sync(f"{'💰' if ok else '❌'} {_esc(msg)}", chat_id=chat_id, force=True)
            return {"ok": ok, "command": "preco", "price": updated_price}

        if cmd in ("/prazo", "prazo"):
            if len(parts) < 3 or not parts[1].isdigit() or not parts[2].isdigit():
                self.send_message_sync("⚠️ Use: <code>/prazo &lt;id_proposta&gt; &lt;dias&gt;</code> (ex.: <code>/prazo 2 5</code>)", chat_id=chat_id, force=True)
                return {"ok": False, "command": "prazo"}
            prop_id = int(parts[1])
            new_days = int(parts[2])
            ok, msg, updated_days = db.update_proposal_delivery_days(prop_id, new_days)
            self.send_message_sync(f"{'⏱️' if ok else '❌'} {_esc(msg)}", chat_id=chat_id, force=True)
            return {"ok": ok, "command": "prazo", "delivery_days": updated_days}

        # Importar projeto direto por URL do 99Freelas (colando o link ou usando /importar <url>) — Card 11.2
        url_match = re.search(r"https?://(?:www\.)?99freelas\.com\.br/project(?:/bid)?/[^\s]+", raw_text, re.I)
        if cmd in ("/importar", "/link") or url_match:
            target_url = url_match.group(0) if url_match else (parts[1] if len(parts) >= 2 else "")
            if not target_url:
                self.send_message_sync(
                    "⚠️ Cole o link de um projeto do 99Freelas!\nExemplo: <code>https://www.99freelas.com.br/project/meu-projeto-123456</code>",
                    chat_id=chat_id,
                    force=True,
                )
                return {"ok": False, "command": "importar"}
            self.send_message_sync("🔗 Lendo página do projeto no 99Freelas e preparando proposta com Gemini...", chat_id=chat_id, force=True)
            from bot_99freelas.crawler.parser import FreelasParser
            from bot_99freelas.crawler.session import session_manager
            from bot_99freelas.filters.relevance import ProjectFilter
            from bot_99freelas.pricing.calculator import PricingCalculator
            from bot_99freelas.proposals.generator import ProposalGenerator

            proj_obj, details = FreelasParser.fetch_project_from_url(
                target_url, cookie_header=session_manager.get_cookie_header() or ""
            )
            if not proj_obj:
                self.send_message_sync(f"❌ {_esc(details.get('error') or 'Não foi possível ler este link.')}", chat_id=chat_id, force=True)
                return {"ok": False, "command": "importar"}

            ev = ProjectFilter().evaluate(proj_obj, force_ai=True)
            db.record_project(
                project_id=proj_obj.id,
                url=proj_obj.url,
                title=proj_obj.title,
                budget_min=proj_obj.budget_min,
                budget_max=proj_obj.budget_max,
                proposals_count=proj_obj.proposals_count,
                client_name=proj_obj.client.name,
                score=ev.score,
                status="approved",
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
            existing_pend = db.find_pending_proposal_for_project(proj_obj.id)
            if existing_pend:
                prop_id = existing_pend["id"]
                p_price = float(existing_pend.get("price") or 0.0)
                p_days = int(existing_pend.get("delivery_days") or 2)
                p_text = existing_pend.get("proposal_text") or ""
                used_gem = False
            else:
                pricing = PricingCalculator().calculate(proj_obj, ai_analysis=ev.ai_analysis)
                tech_angle = (ev.ai_analysis or {}).get("technical_angle", "")
                proposal = ProposalGenerator(use_ai=True).generate(
                    proj_obj, pricing=pricing, use_ai=True, technical_angle=tech_angle
                )
                prop_id = db.record_proposal(
                    project_id=proj_obj.id,
                    price=proposal.price,
                    delivery_days=proposal.delivery_days,
                    proposal_text=proposal.text,
                    status="pending_approval",
                    style="equilibrada",
                    pricing_strategy=pricing.strategy,
                    pricing_rationale=pricing.pricing_rationale,
                )
                p_price, p_days, p_text, used_gem = proposal.price, proposal.delivery_days, proposal.text, proposal.used_gemini

            msg_prop = self.format_proposal_message(
                title=proj_obj.title,
                client_name=proj_obj.client.name,
                budget_min=proj_obj.budget_min,
                budget_max=proj_obj.budget_max,
                proposals_count=proj_obj.proposals_count,
                price=p_price,
                delivery_days=p_days,
                proposal_text=p_text,
                prop_id=prop_id,
                score=ev.score,
                project_url=proj_obj.url,
                used_gemini=used_gem,
                client_quality=proj_obj.client.quality_badge,
            )
            self.send_message_sync(
                msg_prop,
                chat_id=chat_id,
                reply_markup=self.proposal_keyboard(prop_id, proj_obj.url),
                force=True,
            )
            return {"ok": True, "command": "importar", "project_id": proj_obj.id, "proposal_id": prop_id}

        if cmd in ("/blacklist", "/busca") and len(parts) >= 3:
            action = parts[1].lower()
            term = " ".join(parts[2:]).strip().lower()
            cfg = db.get_search_config()
            field = "blacklist_keywords" if cmd == "/blacklist" else "search_queries"
            items = list(cfg.get(field, []))
            if action in ("add", "+", "adicionar"):
                if term and term not in [x.lower() for x in items]:
                    items.append(term)
                    db.save_search_config({field: items})
                self.send_message_sync(f"✅ Termo <code>{_esc(term)}</code> adicionado em <b>{field}</b>.", chat_id=chat_id, force=True)
            elif action in ("del", "rem", "-", "remover"):
                items = [x for x in items if x.lower() != term]
                db.save_search_config({field: items})
                self.send_message_sync(f"🗑️ Termo <code>{_esc(term)}</code> removido de <b>{field}</b>.", chat_id=chat_id, force=True)
            text, kb = self._build_filtros_response()
            self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "command": cmd.lstrip("/")}

        if cmd in ("/r", "/responder"):
            from bot_99freelas.chat.monitor import chat_monitor
            if len(parts) < 3:
                self.send_message_sync(
                    "⚠️ Use: <code>/r &lt;id_conversa&gt; sua mensagem</code>\nVeja os IDs em /chat.",
                    chat_id=chat_id,
                    force=True,
                )
                return {"ok": False, "command": "responder"}
            conv_id = parts[1].strip()
            reply_body = raw_text.strip().split(None, 2)[2].strip()
            ok, msg = chat_monitor.send_reply_to_freelas(reply_body, conversation_id=conv_id)
            self.send_message_sync(f"{'📤' if ok else '❌'} {_esc(msg)}", chat_id=chat_id, force=True)
            return {"ok": True, "command": "responder", "sent": ok}

        if cmd in ("/logs", "logs"):
            text, kb = self._build_logs_response()
            self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "command": "logs"}

        if cmd in ("/resumo", "resumo"):
            text, kb = self._build_resumo_response()
            self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "command": "resumo"}

        if cmd in ("/modo", "modo"):
            text, kb = self._build_modo_response()
            self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "command": "modo"}

        if cmd in ("/buscar", "buscar"):
            from bot_99freelas.crawler.controller import monitor_controller
            if len(parts) >= 2:
                term = " ".join(parts[1:]).strip()
                self.send_message_sync(f"🔎 Buscando <b>{_esc(term)}</b> direto no 99Freelas...", chat_id=chat_id, force=True)
                res = monitor_controller.trigger_quick_search(term, max_pages=1)
                found_projs = res.get("projects") or []
                lines = [
                    f"{'✅' if res.get('success') else '⚠️'} <b>{_esc(res.get('message', 'Busca concluída'))}</b>\n"
                ]
                kb_rows: List[List[Dict[str, Any]]] = []
                for idx, p in enumerate(found_projs[:5], 1):
                    pid = str(p.get("id", ""))
                    st_ic = "✅" if p.get("status") in ("approved", "proposal_sent") else "❌"
                    short_t = (p.get("title") or "Projeto")[:44]
                    lines.append(
                        f"{idx}. {st_ic} <b>{_esc(short_t)}</b>\n"
                        f"   👥 {p.get('proposals_count', 0)} prop. | ⭐ {float(p.get('score') or 0):.0f}/100"
                    )
                    kb_rows.append([
                        {"text": f"{idx}. {st_ic} {short_t[:36]}", "callback_data": f"projview:{pid}:0"}
                    ])
                kb_rows.append([
                    {"text": "📡 Ver Feed", "callback_data": "cmd:feed"},
                    {"text": "📋 Ver Fila", "callback_data": "cmd:fila"},
                    {"text": "🏠 Menu", "callback_data": "cmd:menu"},
                ])
                self.send_message_sync("\n".join(lines), chat_id=chat_id, reply_markup={"inline_keyboard": kb_rows}, force=True)
                return {"ok": True, "command": "buscar", "query": term}

            self.send_message_sync("⚡ Varrendo oportunidades agora no 99Freelas...", chat_id=chat_id, force=True)
            res = monitor_controller.trigger_scan_now()
            msg = f"{'✅' if res.get('success') else '⚠️'} <b>{_esc(res.get('message', 'Concluído'))}</b>"
            self.send_message_sync(
                msg,
                chat_id=chat_id,
                reply_markup={
                    "inline_keyboard": [[
                        {"text": "📡 Ver Feed", "callback_data": "cmd:feed"},
                        {"text": "📋 Ver Fila", "callback_data": "cmd:fila"},
                        {"text": "🏠 Menu", "callback_data": "cmd:menu"},
                    ]]
                },
                force=True,
            )
            return {"ok": True, "command": "buscar"}

        if cmd in ("/aprovar", "sim") and len(parts) >= 2 and parts[1].isdigit():
            prop_id = int(parts[1])
            ok, msg = db.approve_proposal(prop_id)
            self.send_message_sync(f"{'🚀' if ok else '❌'} {_esc(msg)}", chat_id=chat_id, force=True)
            return {"ok": True, "command": "aprovar", "approved": ok}

        if cmd in ("/descartar", "nao", "não") and len(parts) >= 2 and parts[1].isdigit():
            prop_id = int(parts[1])
            custom_reason = " ".join(parts[2:]).strip() if len(parts) > 2 else ""
            ok, msg = db.reject_proposal(prop_id, reason=custom_reason or "Descartado via Telegram")
            self.send_message_sync(f"{'🗑️' if ok else '❌'} {_esc(msg)}", chat_id=chat_id, force=True)
            return {"ok": True, "command": "descartar", "rejected": ok}

        help_text = (
            "🤖 <b>Comandos do Bot 99Freelas:</b>\n\n"
            "• /menu — Painel de botões rápidos\n"
            "• /buscar ou <code>/buscar n8n</code> — Varredura completa ou busca por termo\n"
            "• <b>Cole qualquer link do 99Freelas</b> — Importa e gera proposta na hora!\n"
            "• /feed — Últimos projetos (com filtros rápidos)\n"
            "• /fila — Propostas aguardando aprovação\n"
            "• /preco &lt;id&gt; &lt;valor&gt; ou /prazo &lt;id&gt; &lt;dias&gt;\n"
            "• /propostas — Acompanhar propostas enviadas\n"
            "• /chat, /followup — Conversas e follow-ups 24h/48h\n"
            "• /conversao, /estrategia — Funil real e modo de preço\n"
            "• /filtros, /status, /logs, /resumo, /modo"
        )
        self.send_message_sync(help_text, chat_id=chat_id, reply_markup=self.main_menu_keyboard(), force=True)
        return {"ok": True, "command": "ajuda"}

    def _handle_callback(self, cq_id: str, chat_id: str, msg_id: Optional[int], data: str) -> Dict[str, Any]:
        # Indicador de página sem ação
        if data == "noop":
            if cq_id:
                self.answer_callback_query(cq_id, "")
            return {"ok": True, "callback": "noop"}

        # Paginação in-place da Fila de Propostas (fila:<idx>)
        if data.startswith("fila:"):
            try:
                idx = int(data.split(":", 1)[1])
            except ValueError:
                idx = 0
            if cq_id:
                self.answer_callback_query(cq_id, f"Proposta {idx + 1}")
            self._send_fila(chat_id, index=idx, msg_id=msg_id)
            return {"ok": True, "callback": data, "index": idx}

        # Paginação in-place das Conversas (chatpage:<page>)
        if data.startswith("chatpage:"):
            try:
                page = int(data.split(":", 1)[1])
            except ValueError:
                page = 0
            if cq_id:
                self.answer_callback_query(cq_id, f"Página {page + 1}")
            text, kb = self._build_chat_response(page=page)
            if msg_id:
                self.edit_message_text(chat_id, msg_id, text, reply_markup=kb)
            else:
                self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "callback": data, "page": page}

        # Visualizar 1 conversa específica no mesmo card (chatview:<conv_id>[:<page>])
        if data.startswith("chatview:"):
            parts_cv = data.split(":")
            conv_id = parts_cv[1].strip()
            back_page = int(parts_cv[2]) if len(parts_cv) > 2 and parts_cv[2].isdigit() else 0
            if cq_id:
                self.answer_callback_query(cq_id, f"Abrindo conversa #{conv_id}...")
            text, kb = self._build_chat_detail_response(conv_id, back_page=back_page)
            if msg_id:
                self.edit_message_text(chat_id, msg_id, text, reply_markup=kb)
            else:
                self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "callback": data, "conversation_id": conv_id}

        # Paginação e filtros in-place do Feed (feedpage:<page>[:<mode>])
        if data.startswith("feedpage:"):
            parts_fp = data.split(":")
            try:
                page = int(parts_fp[1])
            except (IndexError, ValueError):
                page = 0
            f_mode = parts_fp[2] if len(parts_fp) > 2 else "all"
            if cq_id:
                self.answer_callback_query(cq_id, f"Feed pág. {page + 1}")
            text, kb = self._build_feed_response(page=page, filter_mode=f_mode)
            if msg_id:
                self.edit_message_text(chat_id, msg_id, text, reply_markup=kb)
            else:
                self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "callback": data, "page": page, "filter_mode": f_mode}

        # Visualizar 1 projeto específico no mesmo card (projview:<proj_id>[:<page>])
        if data.startswith("projview:"):
            parts_pv = data.split(":")
            proj_id = parts_pv[1].strip()
            back_page = int(parts_pv[2]) if len(parts_pv) > 2 and parts_pv[2].isdigit() else 0
            if cq_id:
                self.answer_callback_query(cq_id, "Abrindo projeto...")
            text, kb = self._build_project_detail_response(proj_id, back_page=back_page)
            if msg_id:
                self.edit_message_text(chat_id, msg_id, text, reply_markup=kb)
            else:
                self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "callback": data, "project_id": proj_id}

        # Navegação rápida cmd:*
        if data.startswith("cmd:"):
            sub = data.split(":", 1)[1]
            if cq_id:
                self.answer_callback_query(cq_id, f"Carregando {sub}...")
            if sub == "fila":
                self._send_fila(chat_id, index=0, msg_id=msg_id)
            elif sub == "buscar":
                if msg_id:
                    self.edit_message_text(chat_id, msg_id, "⚡ <b>Varrendo oportunidades no 99Freelas...</b>")
                    from bot_99freelas.crawler.controller import monitor_controller
                    res = monitor_controller.trigger_scan_now()
                    done_msg = f"{'✅' if res.get('success') else '⚠️'} <b>{_esc(res.get('message', 'Concluído'))}</b>"
                    self.edit_message_text(
                        chat_id,
                        msg_id,
                        done_msg,
                        reply_markup={
                            "inline_keyboard": [[
                                {"text": "📡 Ver Feed", "callback_data": "cmd:feed"},
                                {"text": "📋 Ver Fila", "callback_data": "cmd:fila"},
                                {"text": "🏠 Menu", "callback_data": "cmd:menu"},
                            ]]
                        },
                    )
                    return {"ok": True, "callback": data}
                return self._handle_command(chat_id, "/buscar")
            else:
                builders = {
                    "menu": self._build_menu_response,
                    "status": self._build_status_response,
                    "feed": self._build_feed_response,
                    "chat": self._build_chat_response,
                    "propostas": self._build_propostas_response,
                    "filtros": self._build_filtros_response,
                    "estrategia": self._build_estrategia_response,
                    "followup": self._build_followup_response,
                    "conversao": self._build_conversao_response,
                    "logs": self._build_logs_response,
                    "resumo": self._build_resumo_response,
                    "modo": self._build_modo_response,
                }
                builder = builders.get(sub, self._build_menu_response)
                text, kb = builder()
                if msg_id:
                    self.edit_message_text(chat_id, msg_id, text, reply_markup=kb)
                else:
                    self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "callback": data}

        # Alternar Auto-Envio >= 90%
        if data in ("auto:on", "auto:off"):
            enable = (data == "auto:on")
            db.save_search_config({"auto_submit_enabled": enable})
            auto_min = db.get_auto_submit_config()["min_score"]
            label = f"⚡ Auto-Envio ≥{auto_min:.0f}% ATIVADO!" if enable else "✋ Auto-Envio DESATIVADO"
            if cq_id:
                self.answer_callback_query(cq_id, label)
            text, kb = self._build_modo_response()
            if msg_id:
                self.edit_message_text(chat_id, msg_id, text, reply_markup=kb)
            else:
                self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "auto_submit_enabled": enable}

        # Alternar modo LIVE / DRY-RUN (persistido no DB - Card 16.2)
        if data in ("mode:live", "mode:dry"):
            is_dry = (data == "mode:dry")
            db.set_proposal_dry_run(is_dry)
            label = "🧪 DRY-RUN ativado" if settings.PROPOSAL_DRY_RUN else "🚀 LIVE (Envio Real) ativado!"
            if cq_id:
                self.answer_callback_query(cq_id, label)
            text, kb = self._build_modo_response()
            if msg_id:
                self.edit_message_text(chat_id, msg_id, text, reply_markup=kb)
            else:
                self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "mode": "DRY-RUN" if settings.PROPOSAL_DRY_RUN else "LIVE"}

        # Aprovar proposta com 1 toque
        if data.startswith("approve:"):
            prop_id = int(data.split(":", 1)[1])
            ok, msg = db.approve_proposal(prop_id)
            if cq_id:
                self.answer_callback_query(cq_id, "Enviada!" if ok else "Falha no envio", show_alert=not ok)
            rem = len(db.get_pending_proposals())
            result_text = f"{'🚀' if ok else '❌'} <b>Proposta #{prop_id}</b>\n{_esc(msg)}"
            next_kb = {
                "inline_keyboard": [[
                    {"text": f"📋 Próxima da Fila ({rem})", "callback_data": "fila:0"},
                    {"text": "🏠 Menu", "callback_data": "cmd:menu"},
                ]]
            } if rem > 0 else self.main_menu_keyboard()
            if msg_id and ok:
                self.edit_message_text(chat_id, msg_id, result_text, reply_markup=next_kb)
            else:
                self.send_message_sync(result_text, chat_id=chat_id, force=True)
            return {"ok": True, "action": "approve", "approved": ok}

        # Descartar proposta com opção rápida de motivo para aprendizado IA (Card 14.3)
        if data.startswith("reject:"):
            prop_id = int(data.split(":", 1)[1])
            ok, msg = db.reject_proposal(prop_id, reason="Descartado via botão Telegram")
            if cq_id:
                self.answer_callback_query(cq_id, "Descartada sem gastar conexão.")
            rem = len(db.get_pending_proposals())
            result_text = (
                f"🗑️ <b>Proposta #{prop_id}</b>\n{_esc(msg)}\n\n"
                f"<i>🧠 Opcional — informe o motivo para calibrar a IA Gemini:</i>"
            )
            reason_row = [
                {"text": "🎯 Fora da área", "callback_data": f"reject_reason:{prop_id}:fora_area"},
                {"text": "💸 Orçamento baixo", "callback_data": f"reject_reason:{prop_id}:orcamento_baixo"},
                {"text": "🚩 Cliente ruim", "callback_data": f"reject_reason:{prop_id}:cliente_ruim"},
            ]
            nav_row = [
                {"text": f"📋 Próxima da Fila ({rem})", "callback_data": "fila:0"},
                {"text": "🏠 Menu", "callback_data": "cmd:menu"},
            ] if rem > 0 else [
                {"text": "📡 Feed Recente", "callback_data": "cmd:feed"},
                {"text": "🏠 Menu", "callback_data": "cmd:menu"},
            ]
            next_kb = {"inline_keyboard": [reason_row, nav_row]}
            if msg_id and ok:
                self.edit_message_text(chat_id, msg_id, result_text, reply_markup=next_kb)
            else:
                self.send_message_sync(result_text, chat_id=chat_id, reply_markup=next_kb, force=True)
            return {"ok": True, "action": "reject", "rejected": ok}

        # Registrar motivo rápido de descarte para aprendizado few-shot do Gemini (Card 14.3)
        if data.startswith("reject_reason:"):
            parts_rr = data.split(":", 2)
            if len(parts_rr) >= 3 and parts_rr[1].isdigit():
                prop_id = int(parts_rr[1])
                reason_key = parts_rr[2].strip().lower()
                reason_label = self.REJECT_REASON_OPTIONS.get(reason_key, reason_key.replace("_", " ").capitalize())
                ok, msg = db.update_proposal_rejection_reason(prop_id, reason_label)
                if cq_id:
                    self.answer_callback_query(cq_id, f"Motivo salvo p/ IA: {reason_label}" if ok else msg)
                rem = len(db.get_pending_proposals())
                result_text = (
                    f"🗑️ <b>Proposta #{prop_id} descartada</b>\n"
                    f"🧠 <b>Motivo salvo para aprendizado IA:</b> {_esc(reason_label)}"
                )
                next_kb = {
                    "inline_keyboard": [[
                        {"text": f"📋 Próxima da Fila ({rem})", "callback_data": "fila:0"},
                        {"text": "🏠 Menu", "callback_data": "cmd:menu"},
                    ]]
                } if rem > 0 else self.main_menu_keyboard()
                if msg_id and ok:
                    self.edit_message_text(chat_id, msg_id, result_text, reply_markup=next_kb)
                else:
                    self.send_message_sync(result_text, chat_id=chat_id, reply_markup=next_kb, force=True)
                return {"ok": ok, "action": "reject_reason", "proposal_id": prop_id, "reason": reason_label}
            return {"ok": False, "action": "reject_reason"}

        # Refinar proposta com Gemini direto no Telegram
        if data.startswith("regen:"):
            _, prop_id_str, style = data.split(":", 2)
            prop_id = int(prop_id_str)
            if cq_id:
                self.answer_callback_query(cq_id, f"✨ Gemini reescrevendo ({style})...")
            target = next((p for p in db._data.get("proposals", []) if p.get("id") == prop_id), None)
            if not target:
                self.send_message_sync(f"❌ Proposta #{prop_id} não encontrada.", chat_id=chat_id, force=True)
                return {"ok": False}
            proj_id = str(target.get("project_id", ""))
            pinfo = db.get_project(proj_id) or {}
            proj_obj = db.build_project_from_dict(pinfo, project_id=proj_id or f"prop-{prop_id}")
            from bot_99freelas.pricing.calculator import PricingEstimate
            from bot_99freelas.proposals.generator import ProposalGenerator
            cur_price = float(target.get("price") or 200.0)
            cur_days = int(target.get("delivery_days") or 2)
            est = PricingEstimate(
                suggested_price=cur_price,
                standard_price=round(cur_price * 1.2, 2),
                discount_applied_percent=20.0,
                estimated_hours=max(2.0, float(cur_days * 4)),
                effective_hourly_rate=round(cur_price / max(2.0, float(cur_days * 4)), 2),
                delivery_days=cur_days,
                pricing_rationale="Refino via Telegram",
            )
            tech_angle = (pinfo.get("ai_analysis") or {}).get("technical_angle", "")
            regen = ProposalGenerator(use_ai=True).generate(
                proj_obj, pricing=est, use_ai=True, style=style, technical_angle=tech_angle
            )
            db.update_proposal_text(prop_id, regen.text, price=cur_price, delivery_days=cur_days, style=style)
            pending = db.get_pending_proposals()
            fila_idx = next((i for i, x in enumerate(pending) if x.get("id") == prop_id), None)
            new_msg = self.format_proposal_message(
                title=proj_obj.title,
                client_name=proj_obj.client.name,
                budget_min=proj_obj.budget_min,
                budget_max=proj_obj.budget_max,
                proposals_count=proj_obj.proposals_count,
                price=cur_price,
                delivery_days=cur_days,
                proposal_text=regen.text,
                prop_id=prop_id,
                score=float(pinfo.get("score") or 0.0),
                project_url=proj_obj.url,
                used_gemini=regen.used_gemini,
                page_label=f"{fila_idx + 1}/{len(pending)}" if (fila_idx is not None and len(pending) > 1) else "",
                client_quality=pinfo.get("client_quality") or proj_obj.client.quality_badge,
            )
            kb = self.proposal_keyboard(prop_id, proj_obj.url, fila_index=fila_idx, fila_total=len(pending))
            if msg_id:
                self.edit_message_text(chat_id, msg_id, new_msg, reply_markup=kb)
            else:
                self.send_message_sync(new_msg, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "action": "regen", "style": style}

        # Analisar projeto do feed com Gemini (edita in-place para evitar spam)
        if data.startswith("analyze:"):
            proj_id = data.split(":", 1)[1]
            if cq_id:
                self.answer_callback_query(cq_id, "🤖 Analisando com Gemini...")
            pinfo = db.get_project(proj_id)
            if not pinfo:
                self.send_message_sync("❌ Projeto não encontrado.", chat_id=chat_id, force=True)
                return {"ok": False}
            from bot_99freelas.filters.relevance import ProjectFilter
            proj_obj = db.build_project_from_dict(pinfo, project_id=proj_id)
            if not pinfo.get("enriched"):
                try:
                    from bot_99freelas.crawler.parser import FreelasParser
                    from bot_99freelas.crawler.session import session_manager
                    proj_obj, extra_details = FreelasParser.fetch_and_enrich_project(
                        proj_obj, cookie_header=session_manager.get_cookie_header() or ""
                    )
                    if extra_details:
                        db.update_project(proj_id, {
                            "description": proj_obj.description,
                            "skills_required": proj_obj.skills_required,
                            "proposals_count": proj_obj.proposals_count,
                            "client_last_seen": extra_details.get("client_last_seen", "") or (proj_obj.client.last_seen or ""),
                            "client_projects_published": proj_obj.client.projects_published,
                            "client_projects_awarded": proj_obj.client.projects_awarded,
                            "client_rating": proj_obj.client.rating,
                            "client_reviews_count": proj_obj.client.reviews_count,
                            "enriched": True,
                        })
                except Exception:
                    pass
            ev = ProjectFilter().evaluate(proj_obj, force_ai=True)
            db.update_project(proj_id, {
                "score": ev.score,
                "status": "approved" if ev.accepted else pinfo.get("status", "rejected"),
                "reasons": "; ".join(ev.reasons),
                "matched_tags": ev.matched_tags,
                "ai_analysis": ev.ai_analysis,
            })
            ai = ev.ai_analysis or {}
            msg = (
                f"🤖 <b>ANÁLISE GEMINI — {_esc(proj_obj.title)}</b>\n\n"
                f"• Score final: <b>{ev.score:.0f}/100</b> ({'✅ Recomenda' if ev.accepted else '⚠️ Cautela'})\n"
                f"• Motivo IA: {_esc(ai.get('reason') or '; '.join(ev.reasons))}\n"
                + (f"• 💡 Gancho técnico: {_esc(ai.get('technical_angle'))}\n" if ai.get("technical_angle") else "")
                + (f"• ⚠️ Riscos: {_esc(', '.join(ai.get('risks') or []))}\n" if ai.get("risks") else "")
            )
            kb = {
                "inline_keyboard": [
                    [
                        {"text": "✍️ Gerar Proposta IA", "callback_data": f"propose:{proj_id}"},
                        {"text": "🔗 Abrir 99F", "url": proj_obj.url},
                    ],
                    [
                        {"text": "◀ Voltar ao Feed", "callback_data": "feedpage:0"},
                        {"text": "🏠 Menu", "callback_data": "cmd:menu"},
                    ],
                ]
            }
            if msg_id:
                self.edit_message_text(chat_id, msg_id, msg, reply_markup=kb)
            else:
                self.send_message_sync(msg, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "action": "analyze"}

        # Gerar proposta com Gemini direto de um projeto do feed (edita in-place)
        if data.startswith("propose:"):
            proj_id = data.split(":", 1)[1]
            if cq_id:
                self.answer_callback_query(cq_id, "✍️ Gemini redigindo proposta...")
            pinfo = db.get_project(proj_id)
            if not pinfo:
                self.send_message_sync("❌ Projeto não encontrado.", chat_id=chat_id, force=True)
                return {"ok": False}
            existing_pend = db.find_pending_proposal_for_project(proj_id)
            proj_obj = db.build_project_from_dict(pinfo, project_id=proj_id)
            if existing_pend:
                prop_id = existing_pend["id"]
                p_price = float(existing_pend.get("price") or 0.0)
                p_days = int(existing_pend.get("delivery_days") or 2)
                p_text = existing_pend.get("proposal_text") or ""
                used_gem = False
            else:
                if not pinfo.get("enriched"):
                    try:
                        from bot_99freelas.crawler.parser import FreelasParser
                        from bot_99freelas.crawler.session import session_manager
                        proj_obj, extra_details = FreelasParser.fetch_and_enrich_project(
                            proj_obj, cookie_header=session_manager.get_cookie_header() or ""
                        )
                        if extra_details:
                            db.update_project(proj_id, {
                                "description": proj_obj.description,
                                "skills_required": proj_obj.skills_required,
                                "proposals_count": proj_obj.proposals_count,
                                "budget_min": proj_obj.budget_min,
                                "budget_max": proj_obj.budget_max,
                                "client_last_seen": extra_details.get("client_last_seen", "") or (proj_obj.client.last_seen or ""),
                                "client_projects_published": proj_obj.client.projects_published,
                                "client_projects_awarded": proj_obj.client.projects_awarded,
                                "client_rating": proj_obj.client.rating,
                                "client_reviews_count": proj_obj.client.reviews_count,
                                "enriched": True,
                            })
                    except Exception:
                        pass
                from bot_99freelas.pricing.calculator import PricingCalculator
                from bot_99freelas.proposals.generator import ProposalGenerator
                pricing = PricingCalculator().calculate(proj_obj, ai_analysis=pinfo.get("ai_analysis"))
                tech_angle = (pinfo.get("ai_analysis") or {}).get("technical_angle", "")
                proposal = ProposalGenerator(use_ai=True).generate(
                    proj_obj, pricing=pricing, use_ai=True, technical_angle=tech_angle
                )
                prop_id = db.record_proposal(
                    project_id=proj_id,
                    price=proposal.price,
                    delivery_days=proposal.delivery_days,
                    proposal_text=proposal.text,
                    status="pending_approval",
                    style="equilibrada",
                    pricing_strategy=pricing.strategy,
                    pricing_rationale=pricing.pricing_rationale,
                )
                p_price, p_days, p_text, used_gem = proposal.price, proposal.delivery_days, proposal.text, proposal.used_gemini
            msg = self.format_proposal_message(
                title=proj_obj.title,
                client_name=proj_obj.client.name,
                budget_min=proj_obj.budget_min,
                budget_max=proj_obj.budget_max,
                proposals_count=proj_obj.proposals_count,
                price=p_price,
                delivery_days=p_days,
                proposal_text=p_text,
                prop_id=prop_id,
                score=float(pinfo.get("score") or 0.0),
                project_url=proj_obj.url,
                used_gemini=used_gem,
                client_quality=proj_obj.client.quality_badge,
            )
            kb = self.proposal_keyboard(prop_id, proj_obj.url)
            if msg_id:
                self.edit_message_text(chat_id, msg_id, msg, reply_markup=kb)
            else:
                self.send_message_sync(msg, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "action": "propose", "proposal_id": prop_id}

        # Ajuste rápido de preço (-15% / +15%) direto no card da proposta no Telegram (Card 10.4)
        if data.startswith("price:"):
            _, prop_id_str, direction = data.split(":", 2)
            prop_id = int(prop_id_str)
            target = next((p for p in db._data.get("proposals", []) if p.get("id") == prop_id), None)
            if not target:
                if cq_id:
                    self.answer_callback_query(cq_id, "Proposta não encontrada.", show_alert=True)
                return {"ok": False}
            cur_price = float(target.get("price") or 100.0)
            factor = 0.85 if direction == "down" else 1.15
            ok, msg, new_price = db.update_proposal_price(prop_id, cur_price * factor)
            if cq_id:
                self.answer_callback_query(cq_id, f"Novo valor: R$ {new_price:.2f}" if ok else msg)
            if ok and msg_id:
                proj_id = str(target.get("project_id", ""))
                pinfo = db.get_project(proj_id) or {}
                pending = db.get_pending_proposals()
                fila_idx = next((i for i, x in enumerate(pending) if x.get("id") == prop_id), None)
                updated_text = self.format_proposal_message(
                    title=pinfo.get("title") or "Projeto 99Freelas",
                    client_name=pinfo.get("client_name") or "Cliente",
                    budget_min=pinfo.get("budget_min"),
                    budget_max=pinfo.get("budget_max"),
                    proposals_count=int(pinfo.get("proposals_count", 0)),
                    price=float(new_price),
                    delivery_days=int(target.get("delivery_days") or 2),
                    proposal_text=target.get("proposal_text") or "",
                    prop_id=prop_id,
                    score=float(pinfo.get("score") or 0.0),
                    project_url=pinfo.get("url") or "",
                    page_label=f"{fila_idx + 1}/{len(pending)}" if (fila_idx is not None and len(pending) > 1) else "",
                    client_quality=pinfo.get("client_quality"),
                )
                self.edit_message_text(
                    chat_id,
                    msg_id,
                    updated_text,
                    reply_markup=self.proposal_keyboard(
                        prop_id,
                        pinfo.get("url") or "",
                        fila_index=fila_idx,
                        fila_total=len(pending),
                    ),
                )
            return {"ok": ok, "action": "price", "price": new_price}

        # Calibragem rápida de filtros pelo Telegram (Card 10.5)
        if data.startswith("flt:"):
            parts_f = data.split(":")
            cfg = db.get_search_config()
            if parts_f[1] == "max":
                delta = int(parts_f[2])
                new_max = max(5, min(200, int(cfg.get("max_proposals", 15)) + delta))
                db.save_search_config({"max_proposals": new_max})
                if cq_id:
                    self.answer_callback_query(cq_id, f"Concorrência máx: {new_max}")
            elif parts_f[1] == "min":
                delta = int(parts_f[2])
                new_min = max(50.0, float(cfg.get("min_budget", 100.0)) + delta)
                db.save_search_config({"min_budget": new_min})
                if cq_id:
                    self.answer_callback_query(cq_id, f"Orçamento mín: R$ {new_min:.0f}")
            elif parts_f[1] == "reeval":
                from bot_99freelas.filters.relevance import ProjectFilter
                pf = ProjectFilter()
                app_cnt = 0
                batch_updates: Dict[str, Dict[str, Any]] = {}
                for pid, pinfo in list(db._data.get("projects", {}).items()):
                    if pinfo.get("status") == "proposal_sent":
                        continue
                    proj_obj = db.build_project_from_dict(pinfo, project_id=str(pid))
                    ev = pf.evaluate(proj_obj, force_ai=False, use_ai=False)
                    if ev.accepted:
                        app_cnt += 1
                    batch_updates[str(pid)] = {
                        "score": ev.score,
                        "status": "approved" if ev.accepted else "rejected",
                        "reasons": "; ".join(ev.reasons),
                        "matched_tags": ev.matched_tags,
                        "warnings": ev.warnings,
                    }
                if batch_updates:
                    db.update_projects_batch(batch_updates)
                if cq_id:
                    self.answer_callback_query(cq_id, f"Feed reavaliado! {app_cnt} aprovados.")
            text, kb = self._build_filtros_response()
            if msg_id:
                self.edit_message_text(chat_id, msg_id, text, reply_markup=kb)
            else:
                self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "action": "filtros"}

        # Enviar resposta IA sugerida no chat do 99Freelas (Card 10.1)
        if data.startswith("chat_send:"):
            conv_id = data.split(":", 1)[1].strip()
            from bot_99freelas.chat.monitor import chat_monitor
            conv = db._data.get("chat_conversations", {}).get(conv_id, {})
            suggested = (conv.get("suggested_reply") or "").strip()
            if not suggested:
                if cq_id:
                    self.answer_callback_query(cq_id, "Nenhuma resposta sugerida salva. Toque em Reescrever.", show_alert=True)
                return {"ok": False, "action": "chat_send"}
            ok, msg = chat_monitor.send_reply_to_freelas(suggested, conversation_id=conv_id)
            if cq_id:
                self.answer_callback_query(cq_id, "Enviada no 99Freelas!" if ok else "Falha ao enviar", show_alert=not ok)
            res_text = f"{'📤' if ok else '❌'} <b>Conversa #{_esc(conv_id)}</b>\n{_esc(msg)}"
            after_kb = {
                "inline_keyboard": [[
                    {"text": "💬 Ver Conversa", "callback_data": f"chatview:{conv_id}:0"},
                    {"text": "◀ Conversas", "callback_data": "chatpage:0"},
                    {"text": "🏠 Menu", "callback_data": "cmd:menu"},
                ]]
            }
            if msg_id and ok:
                self.edit_message_text(chat_id, msg_id, res_text, reply_markup=after_kb)
            else:
                self.send_message_sync(res_text, chat_id=chat_id, reply_markup=after_kb, force=True)
            return {"ok": True, "action": "chat_send", "sent": ok}

        # Alternar estratégia de precificação (Card 12.1)
        if data.startswith("strat:"):
            strat = data.split(":", 1)[1].strip().lower()
            if strat in ("conquista", "equilibrado", "premium"):
                db.save_search_config({"pricing_strategy": strat})
                if cq_id:
                    self.answer_callback_query(cq_id, f"Estratégia alterada para {strat}!")
                text, kb = self._build_estrategia_response()
                if msg_id:
                    self.edit_message_text(chat_id, msg_id, text, reply_markup=kb)
                else:
                    self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
                return {"ok": True, "action": "strategy", "pricing_strategy": strat}

        # Diagnóstico IA de conversão (Card 12.4)
        if data == "conv:diag":
            if cq_id:
                self.answer_callback_query(cq_id, "🤖 Gerando diagnóstico de conversão...")
            text, kb = self._build_conversao_response(with_diagnosis=True)
            if msg_id:
                self.edit_message_text(chat_id, msg_id, text, reply_markup=kb)
            else:
                self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "action": "conv_diag"}

        # Radar de Follow-up 24h/48h (Card 12.2)
        if data.startswith("fu:"):
            parts_fu = data.split(":")
            act = parts_fu[1] if len(parts_fu) > 1 else ""
            from bot_99freelas.chat.monitor import chat_monitor
            if act == "view":
                idx = int(parts_fu[2]) if len(parts_fu) > 2 and parts_fu[2].isdigit() else 0
                if cq_id:
                    self.answer_callback_query(cq_id, f"Follow-up {idx + 1}")
                text, kb = self._build_followup_response(index=idx)
                if msg_id:
                    self.edit_message_text(chat_id, msg_id, text, reply_markup=kb)
                else:
                    self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
                return {"ok": True, "action": "fu_view", "index": idx}
            if act == "gen" and len(parts_fu) >= 3:
                cid = parts_fu[2]
                idx = int(parts_fu[3]) if len(parts_fu) > 3 and parts_fu[3].isdigit() else 0
                if cq_id:
                    self.answer_callback_query(cq_id, "✨ Gerando follow-up humano...")
                chat_monitor.generate_followup_for_conversation(cid)
                # Localiza o índice exato da conversa `cid` na lista de follow-ups (Card 16.4)
                stale_items = chat_monitor.get_stale_followups()
                matched_idx = next(
                    (i for i, item in enumerate(stale_items) if str(item.get("conversation_id")) == str(cid)),
                    idx,
                )
                text, kb = self._build_followup_response(index=matched_idx)
                if msg_id:
                    self.edit_message_text(chat_id, msg_id, text, reply_markup=kb)
                else:
                    self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
                return {"ok": True, "action": "fu_gen", "conversation_id": cid}
            if act == "send" and len(parts_fu) >= 3:
                cid = parts_fu[2]
                ok, msg = chat_monitor.send_followup(cid)
                if cq_id:
                    self.answer_callback_query(cq_id, "Follow-up enviado!" if ok else "Falha ao enviar", show_alert=not ok)
                res_txt = f"{'📤' if ok else '❌'} <b>Follow-up #{_esc(cid)}</b>\n{_esc(msg)}"
                kb = {"inline_keyboard": [[{"text": "🔁 Próximo Follow-up", "callback_data": "cmd:followup"}, {"text": "🏠 Menu", "callback_data": "cmd:menu"}]]}
                if msg_id and ok:
                    self.edit_message_text(chat_id, msg_id, res_txt, reply_markup=kb)
                else:
                    self.send_message_sync(res_txt, chat_id=chat_id, reply_markup=kb, force=True)
                return {"ok": True, "action": "fu_send", "sent": ok}
            if act == "dismiss" and len(parts_fu) >= 3:
                cid = parts_fu[2]
                chat_monitor.dismiss_followup(cid)
                if cq_id:
                    self.answer_callback_query(cq_id, "🔕 Follow-up dispensado.")
                text, kb = self._build_followup_response(index=0)
                if msg_id:
                    self.edit_message_text(chat_id, msg_id, text, reply_markup=kb)
                else:
                    self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
                return {"ok": True, "action": "fu_dismiss", "conversation_id": cid}

        # Assistente de Fechamento no Chat: Mini-Escopo / Orçar Extra (Card 12.3)
        if data.startswith("chat_close:"):
            parts_cc = data.split(":")
            conv_id = parts_cc[1].strip()
            mode = parts_cc[2].strip() if len(parts_cc) > 2 else "mini_scope"
            back_page = int(parts_cc[3]) if len(parts_cc) > 3 and parts_cc[3].isdigit() else 0
            if cq_id:
                self.answer_callback_query(cq_id, "📋 Preparando Mini-Escopo..." if mode == "mini_scope" else "🛡️ Preparando Orçamento Extra...")
            from bot_99freelas.chat.monitor import chat_monitor
            ok, reply, used_gemini = chat_monitor.suggest_closing_helper(conv_id, mode=mode)
            if not ok:
                self.send_message_sync(f"❌ {_esc(reply)}", chat_id=chat_id, force=True)
                return {"ok": False, "action": "chat_close"}
            text, kb = self._build_chat_detail_response(conv_id, back_page=back_page)
            if msg_id:
                self.edit_message_text(chat_id, msg_id, text, reply_markup=kb)
            else:
                self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "action": "chat_close", "mode": mode, "used_gemini": used_gemini}

        # Gerar / reescrever sugestão de resposta com Gemini para conversa (edita in-place)
        if data.startswith("chat_regen:"):
            parts_cr = data.split(":")
            conv_id = parts_cr[1].strip()
            back_page = int(parts_cr[2]) if len(parts_cr) > 2 and parts_cr[2].isdigit() else 0
            if cq_id:
                self.answer_callback_query(cq_id, "✨ Gemini preparando resposta...")
            from bot_99freelas.chat.monitor import chat_monitor
            ok, reply, used_gemini = chat_monitor.suggest_reply_for_conversation(conv_id)
            if not ok:
                self.send_message_sync(f"❌ {_esc(reply)}", chat_id=chat_id, force=True)
                return {"ok": False, "action": "chat_regen"}
            text, kb = self._build_chat_detail_response(conv_id, back_page=back_page)
            if msg_id:
                self.edit_message_text(chat_id, msg_id, text, reply_markup=kb)
            else:
                self.send_message_sync(text, chat_id=chat_id, reply_markup=kb, force=True)
            return {"ok": True, "action": "chat_regen", "used_gemini": used_gemini}

        if cq_id:
            self.answer_callback_query(cq_id, "Ação concluída.")
        return {"ok": True, "callback": data}


telegram_notifier = TelegramNotifier()
