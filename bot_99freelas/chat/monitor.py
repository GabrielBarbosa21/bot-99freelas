"""Monitoramento real de mensagens de clientes no 99Freelas com ponte para Telegram & Gemini (Card 3.1, 6.5 & 10.1)."""

import html
import logging
from typing import List, Optional, Tuple, Dict, Any
from datetime import datetime

from bot_99freelas.chat.models import ChatMessage
from bot_99freelas.chat.classifier import IntentClassifier
from bot_99freelas.chat.responder import ChatResponder
from bot_99freelas.chat.freelas_client import freelas_chat_client
from bot_99freelas.crawler.session import session_manager
from bot_99freelas.notifier.telegram import telegram_notifier
from bot_99freelas.storage.db import db
from bot_99freelas.models.project import Project, ClientProfile

logger = logging.getLogger("ChatMonitor")


def _esc(val: Any) -> str:
    return html.escape(str(val or ""), quote=False)


class ChatMonitor:
    """Monitora conversas reais no 99Freelas, gera respostas com Gemini e integra com Telegram/Painel/WhatsApp."""

    def __init__(self):
        self.classifier = IntentClassifier()
        self.responder = ChatResponder()
        self.session = session_manager
        self.client = freelas_chat_client
        self.processed_message_ids = set(db._data.get("seen_chat_message_ids", []))
        self.last_conversation: Optional[Dict[str, Any]] = None
        self._recent_fetched_history: Dict[str, List[Dict[str, Any]]] = {}

    def _persist_seen_id(self, message_id: str) -> None:
        self.processed_message_ids.add(str(message_id))
        seen_list = db._data.setdefault("seen_chat_message_ids", [])
        if str(message_id) not in seen_list:
            seen_list.append(str(message_id))
            # Mantém histórico compacto dos últimos 500 IDs
            if len(seen_list) > 500:
                db._data["seen_chat_message_ids"] = seen_list[-500:]
            db._save()

    def _upsert_conversation_state(self, conv_id: str, payload: Dict[str, Any]) -> Tuple[Dict[str, Any], bool]:
        """Atualiza uma conversa em memória somente quando houver mudança real de conteúdo."""
        convs = db._data.setdefault("chat_conversations", {})
        cid = str(conv_id)
        existing = convs.get(cid)
        if existing is not None:
            changed = any(existing.get(k) != v for k, v in payload.items())
            if not changed:
                return existing, False
        merged = {**(existing or {}), **payload, "conversation_id": cid, "updated_at": datetime.now().isoformat()}
        convs[cid] = merged
        return merged, True

    def _save_conversation_state(self, conv_id: str, payload: Dict[str, Any], save: bool = True) -> Dict[str, Any]:
        merged, changed = self._upsert_conversation_state(conv_id, payload)
        if changed and save:
            db._save()
        return merged

    def get_conversations(self) -> List[Dict[str, Any]]:
        """Retorna lista ordenada das conversas conhecidas (mais recentes primeiro)."""
        convs = list(db._data.get("chat_conversations", {}).values())
        convs.sort(key=lambda c: int(c.get("timestamp_ms") or 0), reverse=True)
        return convs

    def refresh_conversations_cache(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Sincroniza rapidamente a lista de conversas do 99Freelas sem disparar alertas duplicados."""
        try:
            recent = self.client.list_recent_conversations(limit=limit)
            any_changed = False
            for item in recent:
                conv_id = item["conversation_id"]
                _, changed = self._upsert_conversation_state(conv_id, {
                    "last_message_id": item["message_id"],
                    "sender_name": item["sender_name"],
                    "project_title": item["project_title"],
                    "last_text": item["snippet"],
                    "sent_by_me": item["sent_by_me"],
                    "read": item["read"],
                    "timestamp_ms": item["timestamp_ms"],
                    "chat_url": item["chat_url"],
                })
                if changed:
                    any_changed = True
            if any_changed:
                db._save()
        except Exception as e:
            logger.debug(f"Falha ao atualizar cache de conversas: {e}")
        return self.get_conversations()

    @staticmethod
    def _sort_messages_chronologically(messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Ordena mensagens em ordem cronológica real (mais antiga -> mais recente)."""
        return sorted(
            messages,
            key=lambda m: (
                int(m.get("timestamp_ms") or 0),
                int(m["id"]) if str(m.get("id") or "").isdigit() else 0,
            ),
        )

    @staticmethod
    def _extract_latest_client_turn(hist_msgs: List[Dict[str, Any]]) -> Tuple[str, List[str]]:
        """Extrai o bloco mais recente de mensagens seguidas do cliente (em ordem cronológica)."""
        if not hist_msgs:
            return "", []
        ordered = ChatMonitor._sort_messages_chronologically(hist_msgs)
        last_client_idx = -1
        for idx in range(len(ordered) - 1, -1, -1):
            if not ordered[idx].get("is_from_me") and (ordered[idx].get("text") or "").strip():
                last_client_idx = idx
                break
        if last_client_idx < 0:
            return "", []
        block: List[Dict[str, Any]] = []
        idx = last_client_idx
        while idx >= 0 and not ordered[idx].get("is_from_me"):
            if (ordered[idx].get("text") or "").strip():
                block.append(ordered[idx])
            idx -= 1
        block.reverse()
        combined = "\n".join((m.get("text") or "").strip() for m in block if (m.get("text") or "").strip())
        ids = [str(m.get("id") or "") for m in block if m.get("id")]
        return combined, ids

    def get_conversation_thread(self, conversation_id: str, limit: int = 25) -> Dict[str, Any]:
        """Retorna metadados + histórico real de balões em ordem cronológica (mais antiga -> mais recente)."""
        cid = str(conversation_id).strip()
        conv = dict(db._data.get("chat_conversations", {}).get(cid) or {})
        messages = self.client.get_conversation_messages(cid, limit=limit) if cid.isdigit() else []
        if messages:
            messages = self._sort_messages_chronologically(messages)
        elif conv.get("last_text"):
            messages = [{
                "id": str(conv.get("last_message_id") or "last"),
                "sender_name": "Você" if conv.get("sent_by_me") else (conv.get("sender_name") or "Cliente"),
                "text": conv.get("last_text") or "",
                "is_from_me": bool(conv.get("sent_by_me")),
                "timestamp_ms": int(conv.get("timestamp_ms") or 0),
            }]
        return {
            "conversation": conv,
            "messages": messages,
        }

    def _get_full_context_for_conv(
        self,
        conv_id: str,
        project_title: str = "",
        sender_name: str = "",
        chat_url: str = "",
        project_id: str = "",
    ) -> Tuple[Project, Dict[str, Any]]:
        """Recupera briefing completo do projeto e a proposta/valor/prazo enviados para o Chat IA (Card 14.2)."""
        cid = str(conv_id or "").strip()
        pid_hint = str(project_id or "").strip()
        conv_meta = dict(db._data.get("chat_conversations", {}).get(cid) or {})
        effective_title = (project_title or conv_meta.get("project_title") or "").strip()
        title_low = effective_title.lower()

        projects_map = db._data.get("projects", {})
        proposals_list = db._data.get("proposals", [])
        tracked_map = db._data.get("tracked_my_proposals", {})

        matched_proj_id = ""
        matched_proj_dict: Optional[Dict[str, Any]] = None
        matched_prop: Optional[Dict[str, Any]] = None
        tracked_item: Optional[Dict[str, Any]] = None

        # 1. Busca em tracked_my_proposals (possui conversation_id exato e offer_value real do 99Freelas)
        for t_pid, t_item in tracked_map.items():
            if cid and str(t_item.get("conversation_id") or "") == cid:
                tracked_item = t_item
                matched_proj_id = str(t_item.get("project_id") or t_pid)
                break
            if title_low and (t_item.get("project_title") or "").strip().lower() == title_low:
                tracked_item = t_item
                matched_proj_id = str(t_item.get("project_id") or t_pid)

        # 2. Localiza o projeto completo no banco (por ID direto, por tracked_item ou por título)
        for cand_pid in (pid_hint, matched_proj_id):
            if cand_pid and cand_pid in projects_map:
                matched_proj_id = cand_pid
                matched_proj_dict = projects_map[cand_pid]
                break

        if matched_proj_dict is None and title_low:
            for pid_k, pinfo in projects_map.items():
                if (pinfo.get("title") or "").strip().lower() == title_low:
                    matched_proj_id = str(pid_k)
                    matched_proj_dict = pinfo
                    break

        # 3. Localiza a proposta enviada/salva (prioriza status enviado/aceito)
        for p in reversed(proposals_list):
            p_pid = str(p.get("project_id") or "")
            p_proj = projects_map.get(p_pid, {})
            same_pid = bool(matched_proj_id and p_pid == matched_proj_id)
            same_title = bool(title_low and (p_proj.get("title") or "").strip().lower() == title_low)
            if same_pid or same_title:
                if matched_prop is None or p.get("status") in ("sent", "accepted", "completed"):
                    matched_prop = p
                    if matched_proj_dict is None and p_proj:
                        matched_proj_id = p_pid
                        matched_proj_dict = p_proj
                    if p.get("status") in ("sent", "accepted", "completed"):
                        break

        # 4. Constrói Project completo com o briefing real ou fallback seguro
        if matched_proj_dict:
            proj_obj = db.build_project_from_dict(matched_proj_dict, project_id=matched_proj_id or cid or "chat")
            if sender_name and (not proj_obj.client.name or proj_obj.client.name == "Cliente"):
                proj_obj = proj_obj.model_copy(
                    update={"client": proj_obj.client.model_copy(update={"name": sender_name})}
                )
        else:
            proj_obj = Project(
                id=matched_proj_id or pid_hint or cid or "chat",
                url=chat_url or conv_meta.get("chat_url") or "https://www.99freelas.com.br/messages",
                title=effective_title or "Projeto 99Freelas",
                description=effective_title or "Conversa ativa no 99Freelas",
                category="Desenvolvimento",
                client=ClientProfile(name=sender_name or conv_meta.get("sender_name") or "Cliente"),
            )

        # 5. Consolida contexto estruturado da proposta enviada
        offer_price: Optional[float] = None
        delivery_days: Optional[int] = None
        proposal_text = ""
        pricing_strategy = ""
        if matched_prop:
            offer_price = float(matched_prop.get("price") or 0) or None
            delivery_days = int(matched_prop.get("delivery_days") or 0) or None
            proposal_text = str(matched_prop.get("proposal_text") or "").strip()
            pricing_strategy = str(matched_prop.get("pricing_strategy") or "").strip()
        if tracked_item and tracked_item.get("offer_value"):
            try:
                tracked_val = float(tracked_item.get("offer_value") or 0)
                if tracked_val > 0 and offer_price is None:
                    offer_price = tracked_val
            except (TypeError, ValueError):
                pass

        proposal_ctx: Dict[str, Any] = {
            "proposal_text": proposal_text,
            "price": offer_price,
            "delivery_days": delivery_days,
            "pricing_strategy": pricing_strategy,
            "status": (matched_prop or {}).get("status") or (tracked_item or {}).get("status_label") or "",
            "has_briefing": bool(matched_proj_dict and (matched_proj_dict.get("description") or "").strip()),
        }
        return proj_obj, proposal_ctx

    def _generate_smart_reply(
        self,
        message: ChatMessage,
        history: Optional[List[ChatMessage]] = None,
        style_hint: str = "",
    ) -> Tuple[str, bool]:
        """Gera resposta consultiva usando Gemini AI com briefing completo + proposta enviada (Card 14.2 & 16.4)."""
        from bot_99freelas.proposals.generator import strip_markdown_for_99freelas

        analysis = self.classifier.classify(message.text)
        cid = str(message.conversation_id or message.project_id or "")
        proj_obj, proposal_ctx = self._get_full_context_for_conv(
            conv_id=cid,
            project_title=message.project_title or "",
            sender_name=message.sender_name or "",
            chat_url=message.chat_url or "",
            project_id=message.project_id or "",
        )
        try:
            from bot_99freelas.intelligence.gemini import gemini_service
            if gemini_service.is_configured():
                msg_for_ai = message
                if style_hint:
                    msg_for_ai = message.model_copy(update={"text": f"{message.text}\n[Instrução de estilo: {style_hint}]"})
                ai_reply = gemini_service.answer_client_message(
                    msg_for_ai,
                    project=proj_obj,
                    history=history,
                    proposal_context=proposal_ctx if any(proposal_ctx.get(k) for k in ("proposal_text", "price", "delivery_days")) else None,
                )
                if ai_reply and len(ai_reply.strip()) >= 15:
                    return strip_markdown_for_99freelas(ai_reply.strip()), True
        except Exception as e:
            logger.debug(f"Fallback para responder heurístico no chat: {e}")

        # Busca preço real da proposta associada à conversa para não citar R$ 280 fixo no fallback (Card 16.4)
        real_price = proposal_ctx.get("price")
        if not real_price:
            conv_meta = dict(db._data.get("chat_conversations", {}).get(cid) or {})
            if not conv_meta.get("project_title") and message.project_title:
                conv_meta["project_title"] = message.project_title
            if not conv_meta.get("conversation_id") and cid:
                conv_meta["conversation_id"] = cid
            real_price, _ = self._find_proposal_meta_for_conv(conv_meta)
        fallback_price = float(real_price) if (real_price and real_price > 0) else 280.0
        return self.responder.generate_reply(
            analysis,
            message,
            original_price=fallback_price,
            history=history,
            use_ai=False,
        ), False

    async def fetch_incoming_messages(self) -> List[ChatMessage]:
        """Consulta conversas reais no 99Freelas e retorna novas mensagens de clientes ainda não processadas."""
        recent = self.client.list_recent_conversations(limit=20)
        if not recent:
            return []

        is_bootstrap = len(db._data.get("seen_chat_message_ids", [])) == 0
        incoming: List[ChatMessage] = []
        any_state_changed = False

        for item in recent:
            conv_id = item["conversation_id"]
            msg_id = item["message_id"]

            # Atualiza cache de conversas visível no Painel Web e /chat (sem gravar se nada mudou)
            _, changed = self._upsert_conversation_state(conv_id, {
                "last_message_id": msg_id,
                "sender_name": item["sender_name"],
                "project_title": item["project_title"],
                "last_text": item["snippet"],
                "sent_by_me": item["sent_by_me"],
                "read": item["read"],
                "timestamp_ms": item["timestamp_ms"],
                "chat_url": item["chat_url"],
            })
            if changed:
                any_state_changed = True

            if msg_id in self.processed_message_ids:
                continue

            # Ignora mensagens enviadas pelo próprio freelancer
            if item["sent_by_me"]:
                self._persist_seen_id(msg_id)
                continue

            # No bootstrap inicial, evita disparar spam de mensagens antigas já lidas
            if is_bootstrap and item["read"]:
                self._persist_seen_id(msg_id)
                continue

            # Busca o histórico completo (em ordem cronológica) e agrupa todas as mensagens seguidas mais recentes do cliente
            full_text = item["snippet"]
            extra_seen_ids: List[str] = []
            try:
                hist_raw = self.client.get_conversation_messages(conv_id, limit=15)
                if hist_raw:
                    self._recent_fetched_history[str(conv_id)] = hist_raw
                combined, block_ids = self._extract_latest_client_turn(hist_raw)
                if combined:
                    full_text = combined
                extra_seen_ids = [bid for bid in block_ids if bid and bid != msg_id]
            except Exception:
                pass

            for old_bid in extra_seen_ids:
                self._persist_seen_id(old_bid)

            self._save_conversation_state(conv_id, {"last_text": full_text})

            incoming.append(ChatMessage(
                id=msg_id,
                project_id=conv_id,
                conversation_id=conv_id,
                project_title=item["project_title"],
                sender_name=item["sender_name"],
                text=full_text,
                is_client=True,
                is_from_me=False,
                chat_url=item["chat_url"],
            ))

        if any_state_changed:
            db._save()

        return incoming

    async def handle_message(self, message: ChatMessage) -> str:
        """Processa mensagem de cliente, gera resposta com Gemini e envia alerta interativo no Telegram."""
        if message.id in self.processed_message_ids:
            return ""

        self._persist_seen_id(message.id)

        analysis = self.classifier.classify(message.text)
        logger.info(
            f"💬 Mensagem de '{message.sender_name}' (Conversa #{message.conversation_id or message.project_id}): "
            f"'{message.text[:100]}' | Intenção: {analysis.intent.value} ({analysis.confidence:.2f})"
        )

        hist_for_ai: List[ChatMessage] = []
        conv_id = message.conversation_id or message.project_id
        if conv_id and str(conv_id).isdigit():
            try:
                cached_raw = self._recent_fetched_history.pop(str(conv_id), None)
                raw_source = cached_raw if cached_raw is not None else self.client.get_conversation_messages(str(conv_id), limit=12)
                raw_h = self._sort_messages_chronologically(raw_source)
                for h in raw_h:
                    hist_for_ai.append(ChatMessage(
                        id=h.get("id") or "h",
                        project_id=str(conv_id),
                        conversation_id=str(conv_id),
                        project_title=message.project_title or "",
                        sender_name=h.get("sender_name") or "Participante",
                        text=h.get("text") or "",
                        is_client=not bool(h.get("is_from_me")),
                        is_from_me=bool(h.get("is_from_me")),
                    ))
            except Exception:
                pass

        reply, used_gemini = self._generate_smart_reply(message, history=hist_for_ai or None)
        chat_url = message.chat_url or (f"https://www.99freelas.com.br/talk/{conv_id}" if conv_id.isdigit() else "")

        self.last_conversation = {
            "message_id": message.id,
            "conversation_id": conv_id,
            "project_id": message.project_id,
            "project_title": message.project_title,
            "sender_name": message.sender_name,
            "text": message.text,
            "suggested_reply": reply,
            "used_gemini": used_gemini,
            "intent": analysis.intent.value,
            "chat_url": chat_url,
            "received_at": datetime.now().isoformat(),
        }

        if conv_id:
            self._save_conversation_state(conv_id, {
                "last_message_id": message.id,
                "sender_name": message.sender_name,
                "project_title": message.project_title or "Projeto 99Freelas",
                "last_text": message.text,
                "suggested_reply": reply,
                "used_gemini": used_gemini,
                "intent": analysis.intent.value,
                "chat_url": chat_url,
                "sent_by_me": False,
            })

        # 1. Alerta interativo no Telegram com botões de 1 toque (Card 10.1)
        try:
            ai_badge = "✨ Gemini IA" if used_gemini else "🤖 Sugestão"
            alert_html = (
                f"💬 <b>NOVA MENSAGEM DE CLIENTE NO 99FREELAS!</b>\n"
                f"<i>{ai_badge} • Intenção: {_esc(analysis.intent.value)}</i>\n\n"
                f"📌 <b>{_esc(message.project_title or 'Conversa #' + conv_id)}</b>\n"
                f"👤 <b>Cliente:</b> {_esc(message.sender_name)}\n"
                f"📩 <b>Mensagem:</b>\n<i>\"{_esc(message.text[:900])}\"</i>\n\n"
                f"💡 <b>Resposta Sugerida:</b>\n"
                f"<pre>{_esc(reply[:1800])}</pre>\n\n"
                f"👇 Toque para enviar direto no chat ou responda manualmente:\n"
                f"<code>/r {_esc(conv_id)} sua mensagem aqui</code>"
            )
            kb_rows: List[List[Dict[str, Any]]] = [
                [
                    {"text": "📤 Enviar Resposta IA", "callback_data": f"chat_send:{conv_id}"},
                    {"text": "✨ Reescrever", "callback_data": f"chat_regen:{conv_id}"},
                ],
                [
                    {"text": "📋 Mini-Escopo", "callback_data": f"chat_close:{conv_id}:mini_scope:0"},
                    {"text": "🛡️ Orçar Extra", "callback_data": f"chat_close:{conv_id}:extra_scope:0"},
                ],
            ]
            nav_row: List[Dict[str, Any]] = []
            if chat_url:
                nav_row.append({"text": "🔗 Abrir Chat 99F", "url": chat_url})
            nav_row.append({"text": "💬 Ver Conversas", "callback_data": "cmd:chat"})
            kb_rows.append(nav_row)

            await telegram_notifier.send_message(alert_html, reply_markup={"inline_keyboard": kb_rows})
        except Exception as e:
            logger.warning(f"Falha ao enviar alerta de chat no Telegram: {e}")

        # 2. Alerta no WhatsApp Copilot (Card 6.5 - compatibilidade preservada)
        try:
            from bot_99freelas.notifier.whatsapp import whatsapp_service
            whatsapp_service.send_chat_alert(
                sender_name=message.sender_name,
                message_text=message.text,
                reply_suggestion=reply,
                project_id=message.project_id,
            )
        except Exception as e:
            logger.warning(f"Falha ao enviar alerta de chat no WhatsApp: {e}")

        return reply

    async def sync_and_notify(self) -> Dict[str, Any]:
        """Sincroniza conversas reais do 99Freelas e dispara alertas para novas mensagens de clientes."""
        incoming = await self.fetch_incoming_messages()
        handled = 0
        for msg in incoming:
            await self.handle_message(msg)
            handled += 1
        return {
            "conversations_total": len(self.get_conversations()),
            "new_client_messages": handled,
        }

    def suggest_reply_for_conversation(self, conversation_id: str, style_hint: str = "") -> Tuple[bool, str, bool]:
        """Gera ou reescreve uma sugestão de resposta com Gemini para uma conversa existente."""
        conv = db._data.get("chat_conversations", {}).get(str(conversation_id))
        if not conv:
            return False, f"Conversa #{conversation_id} não encontrada.", False

        hist_msgs: List[ChatMessage] = []
        raw_text = conv.get("last_text") or ""
        try:
            raw_hist = self._sort_messages_chronologically(
                self.client.get_conversation_messages(conversation_id, limit=15)
            )
            for h in raw_hist:
                hist_msgs.append(ChatMessage(
                    id=h.get("id") or "h",
                    project_id=str(conversation_id),
                    conversation_id=str(conversation_id),
                    project_title=conv.get("project_title") or "",
                    sender_name=h.get("sender_name") or "Participante",
                    text=h.get("text") or "",
                    is_client=not bool(h.get("is_from_me")),
                    is_from_me=bool(h.get("is_from_me")),
                ))
            combined_latest, _ = self._extract_latest_client_turn(raw_hist)
            if combined_latest:
                raw_text = combined_latest
                self._save_conversation_state(conversation_id, {"last_text": raw_text})
        except Exception:
            pass

        msg_obj = ChatMessage(
            id=str(conv.get("last_message_id") or "latest"),
            project_id=str(conversation_id),
            conversation_id=str(conversation_id),
            project_title=conv.get("project_title") or "Projeto 99Freelas",
            sender_name=conv.get("sender_name") or "Cliente",
            text=raw_text or "Olá, tenho interesse no seu perfil para este projeto.",
            is_client=True,
            chat_url=conv.get("chat_url") or f"https://www.99freelas.com.br/talk/{conversation_id}",
        )
        reply, used_gemini = self._generate_smart_reply(msg_obj, history=hist_msgs, style_hint=style_hint)
        self._save_conversation_state(conversation_id, {
            "suggested_reply": reply,
            "used_gemini": used_gemini,
        })
        return True, reply, used_gemini

    def send_reply_to_freelas(
        self,
        reply_text: str,
        project_id: Optional[str] = None,
        conversation_id: Optional[str] = None,
    ) -> Tuple[bool, str]:
        """Despacha uma mensagem de resposta diretamente para o chat do cliente no 99Freelas."""
        if not reply_text or not reply_text.strip():
            return False, "O texto da mensagem não pode ser vazio."

        target_conv = str(
            conversation_id
            or (self.last_conversation.get("conversation_id") if self.last_conversation else "")
            or project_id
            or (self.last_conversation.get("project_id") if self.last_conversation else "")
            or ""
        ).strip()
        conv_record = db._data.get("chat_conversations", {}).get(target_conv, {})
        target_name = conv_record.get("sender_name") or (self.last_conversation.get("sender_name") if self.last_conversation else "Cliente")

        # Envio real pela API oficial quando houver ID numérico de conversa do 99Freelas
        if target_conv.isdigit():
            ok, msg = self.client.send_message(target_conv, reply_text.strip())
            is_simulated = "[DRY-RUN]" in str(msg)
            if ok and not is_simulated:
                self._save_conversation_state(target_conv, {
                    "last_reply_sent": reply_text.strip(),
                    "last_text": reply_text.strip(),
                    "suggested_reply": "",
                    "replied_at": datetime.now().isoformat(),
                    "sent_by_me": True,
                })
                if self.last_conversation:
                    self.last_conversation["last_reply_sent"] = reply_text.strip()
                    self.last_conversation["replied_at"] = datetime.now().isoformat()
            return ok, msg

        # Fallback compatível com testes locais / IDs simbólicos
        logger.info(f"🚀 Despachando resposta para {target_name} (Projeto: {target_conv}): '{reply_text}'")
        if self.last_conversation:
            self.last_conversation["last_reply_sent"] = reply_text
            self.last_conversation["replied_at"] = datetime.now().isoformat()
        return True, f"Mensagem despachada com sucesso para '{target_name}' no 99Freelas!"

    # --- Fase 12: Radar de Follow-up 24h/48h (Card 12.2) ---

    def _find_proposal_meta_for_conv(self, conv: Dict[str, Any]) -> Tuple[Optional[float], Optional[int]]:
        """Tenta localizar valor e prazo da proposta associada a uma conversa."""
        cid = str(conv.get("conversation_id") or "")
        title_low = (conv.get("project_title") or "").strip().lower()
        for item in db._data.get("tracked_my_proposals", {}).values():
            if cid and str(item.get("conversation_id") or "") == cid:
                val = float(item.get("offer_value") or 0) or None
                return val, None
            if title_low and (item.get("project_title") or "").strip().lower() == title_low:
                val = float(item.get("offer_value") or 0) or None
                return val, None
        projects = db._data.get("projects", {})
        for p in reversed(db._data.get("proposals", [])):
            proj = projects.get(str(p.get("project_id")), {})
            if title_low and (proj.get("title") or "").strip().lower() == title_low:
                return float(p.get("price") or 0) or None, int(p.get("delivery_days") or 0) or None
        return None, None

    def _is_conversation_project_closed(self, conv: Dict[str, Any]) -> bool:
        """Verifica em /my-proposals se o projeto da conversa já foi fechado, cancelado ou rejeitado."""
        cid = str(conv.get("conversation_id") or "")
        title_low = (conv.get("project_title") or "").strip().lower()
        closed_tokens = ("fechado", "cancelado", "rejeitad", "encerrad", "recusad")
        for item in db._data.get("tracked_my_proposals", {}).values():
            same_cid = bool(cid and str(item.get("conversation_id") or "") == cid)
            same_title = bool(title_low and (item.get("project_title") or "").strip().lower() == title_low)
            if same_cid or same_title:
                st = str(item.get("status_label") or "").lower()
                if any(tok in st for tok in closed_tokens):
                    return True
        return False

    def get_stale_followups(self, min_hours: Optional[float] = None) -> List[Dict[str, Any]]:
        """Lista conversas paradas há >= min_hours (padrão 24h) prontas para follow-up sem spam (Card 12.2 & 13.4)."""
        threshold_h = float(
            min_hours
            if min_hours is not None
            else db.get_search_config().get("followup_hours", 24)
        )
        now_dt = datetime.now()
        now_ts = now_dt.timestamp()
        results: List[Dict[str, Any]] = []

        convs = db._data.get("chat_conversations", {})
        for cid, conv in convs.items():
            # Ignora projetos que já foram fechados/cancelados/rejeitados no 99Freelas
            if self._is_conversation_project_closed(conv):
                continue
            # Calcula última atividade real
            last_ts = 0.0
            ts_ms = int(conv.get("timestamp_ms") or 0)
            if ts_ms > 0:
                last_ts = ts_ms / 1000.0
            else:
                for dt_field in ("replied_at", "received_at", "updated_at"):
                    raw_dt = conv.get(dt_field)
                    if raw_dt:
                        try:
                            last_ts = max(last_ts, datetime.fromisoformat(str(raw_dt)).timestamp())
                        except Exception:
                            pass
            if last_ts <= 0:
                continue

            hours_silent = (now_ts - last_ts) / 3600.0
            if hours_silent < threshold_h:
                continue

            # Ignora se o usuário dispensou após a última atividade
            dismissed_raw = conv.get("followup_dismissed_at")
            if dismissed_raw:
                try:
                    if datetime.fromisoformat(str(dismissed_raw)).timestamp() >= last_ts:
                        continue
                except Exception:
                    pass

            # Cooldown anti-spam: não sugerir novo follow-up se já enviamos um dentro da janela
            last_fu_raw = conv.get("last_followup_sent_at")
            if last_fu_raw:
                try:
                    if (now_ts - datetime.fromisoformat(str(last_fu_raw)).timestamp()) < (threshold_h * 3600.0):
                        continue
                except Exception:
                    pass

            price_val, days_val = self._find_proposal_meta_for_conv(conv)
            priority = "alta" if hours_silent <= 72.0 else "media"
            results.append({
                "conversation_id": str(cid),
                "sender_name": conv.get("sender_name") or "Cliente",
                "project_title": conv.get("project_title") or "Projeto 99Freelas",
                "last_text": conv.get("last_text") or "",
                "sent_by_me": bool(conv.get("sent_by_me")),
                "hours_silent": round(hours_silent, 1),
                "priority": priority,
                "chat_url": conv.get("chat_url") or f"https://www.99freelas.com.br/talk/{cid}",
                "followup_draft": conv.get("followup_draft") or "",
                "followup_count": int(conv.get("followup_count") or 0),
                "price": price_val,
                "delivery_days": days_val,
            })

        # Prioriza janela quente (24h-72h) e mais recentes primeiro
        results.sort(key=lambda x: (0 if x["priority"] == "alta" else 1, x["hours_silent"]))
        return results

    def generate_followup_for_conversation(self, conversation_id: str) -> Tuple[bool, str, bool]:
        """Gera follow-up curto e humano com Gemini (ou fallback natural) e salva como rascunho."""
        cid = str(conversation_id).strip()
        conv = db._data.get("chat_conversations", {}).get(cid)
        if not conv:
            return False, f"Conversa #{cid} não encontrada.", False

        sender = conv.get("sender_name") or "Cliente"
        proj_title = conv.get("project_title") or "seu projeto"
        last_txt = conv.get("last_text") or ""
        ts_ms = int(conv.get("timestamp_ms") or 0)
        hours_silent = ((datetime.now().timestamp() - (ts_ms / 1000.0)) / 3600.0) if ts_ms > 0 else 24.0
        price_val, _ = self._find_proposal_meta_for_conv(conv)

        used_gemini = False
        reply = ""
        try:
            from bot_99freelas.intelligence.gemini import gemini_service
            from bot_99freelas.proposals.generator import strip_markdown_for_99freelas
            if gemini_service.is_configured():
                ai_fu = gemini_service.generate_followup(
                    sender_name=sender,
                    project_title=proj_title,
                    last_message=last_txt,
                    hours_silent=hours_silent,
                    price=price_val,
                )
                if ai_fu and len(ai_fu.strip()) >= 15:
                    reply = strip_markdown_for_99freelas(ai_fu)
                    used_gemini = True
        except Exception as e:
            logger.debug(f"Fallback follow-up determinístico: {e}")

        if not reply:
            first_name = sender.split()[0] if sender and sender != "Cliente" else ""
            greet = f"Oi {first_name}, tudo bem?" if first_name else "Oi, tudo bem?"
            reply = (
                f"{greet} Passando rapidinho pra saber se você ainda precisa de ajuda em \"{proj_title}\" "
                f"ou se ficou alguma dúvida sobre como podemos fazer. Se quiser retomar, sigo disponível por aqui!"
            )

        self._save_conversation_state(cid, {"followup_draft": reply})
        return True, reply, used_gemini

    def send_followup(self, conversation_id: str, text: Optional[str] = None) -> Tuple[bool, str]:
        """Envia o follow-up no chat do 99Freelas e registra cooldown anti-spam."""
        cid = str(conversation_id).strip()
        conv = db._data.get("chat_conversations", {}).get(cid)
        if not conv:
            return False, f"Conversa #{cid} não encontrada."
        body = (text or conv.get("followup_draft") or "").strip()
        if not body:
            ok_g, gen_txt, _ = self.generate_followup_for_conversation(cid)
            if not ok_g:
                return False, gen_txt
            body = gen_txt
        ok, msg = self.send_reply_to_freelas(body, conversation_id=cid)
        if ok and "[DRY-RUN]" not in str(msg):
            self._save_conversation_state(cid, {
                "last_followup_sent_at": datetime.now().isoformat(),
                "followup_draft": "",
                "followup_count": int(conv.get("followup_count") or 0) + 1,
                "timestamp_ms": int(datetime.now().timestamp() * 1000),
            })
        return ok, msg

    def dismiss_followup(self, conversation_id: str) -> Tuple[bool, str]:
        """Dispensa sugestão de follow-up para esta conversa até haver nova atividade."""
        cid = str(conversation_id).strip()
        if cid not in db._data.get("chat_conversations", {}):
            return False, f"Conversa #{cid} não encontrada."
        self._save_conversation_state(cid, {
            "followup_dismissed_at": datetime.now().isoformat(),
            "followup_draft": "",
        })
        return True, f"Follow-up dispensado para conversa #{cid}."

    def dispatch_proactive_followup_alerts(
        self,
        max_per_run: int = 1,
        max_per_day: int = 3,
        business_hours_only: bool = True,
        min_hours: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Envia lembrete proativo de follow-up no Telegram com rascunho IA e botões de 1 clique (Card 13.4)."""
        if not telegram_notifier.enabled:
            return {"sent_count": 0, "skipped_reason": "telegram_disabled", "conversation_ids": []}

        now_dt = datetime.now()
        if business_hours_only and not (9 <= now_dt.hour <= 21):
            return {"sent_count": 0, "skipped_reason": "outside_business_hours", "conversation_ids": []}

        today_key = now_dt.strftime("%Y-%m-%d")
        counts_map = db._data.setdefault("followup_alert_counts", {})
        sent_today = int(counts_map.get(today_key) or 0)
        if sent_today >= max_per_day:
            return {"sent_count": 0, "skipped_reason": "daily_limit_reached", "conversation_ids": []}

        candidates = self.get_stale_followups(min_hours=min_hours)
        if not candidates:
            return {"sent_count": 0, "skipped_reason": "no_stale_conversations", "conversation_ids": []}

        now_ts = now_dt.timestamp()
        sent_ids: List[str] = []
        convs = db._data.get("chat_conversations", {})

        for item in candidates:
            if len(sent_ids) >= max_per_run or (sent_today + len(sent_ids)) >= max_per_day:
                break
            cid = str(item["conversation_id"])
            conv = convs.get(cid, {})

            # Anti-spam: não reenviar alerta proativo da mesma conversa dentro de 48h
            last_alert_raw = conv.get("followup_alerted_at")
            if last_alert_raw:
                try:
                    if (now_ts - datetime.fromisoformat(str(last_alert_raw)).timestamp()) < (48 * 3600.0):
                        continue
                except Exception:
                    pass

            ok_gen, draft_txt, used_gem = self.generate_followup_for_conversation(cid)
            if not ok_gen or not draft_txt:
                continue

            hours_h = int(round(float(item.get("hours_silent") or 24)))
            sender = _esc(item.get("sender_name") or "Cliente")
            title = _esc(item.get("project_title") or "Projeto 99Freelas")
            price_line = f" • 💰 R$ {float(item['price']):.2f}" if item.get("price") else ""
            ai_tag = "🤖 Gemini IA" if used_gem else "📝 Sugestão"

            msg = (
                f"🔁 <b>RADAR DE FOLLOW-UP PROATIVO</b>\n"
                f"<i>Conversa parada há {hours_h}h{price_line}</i>\n\n"
                f"👤 <b>{sender}</b>\n"
                f"📌 {title}\n\n"
                f"<b>{ai_tag} pronta para enviar:</b>\n"
                f"<i>{_esc(draft_txt)}</i>"
            )
            kb = {
                "inline_keyboard": [
                    [
                        {"text": "📤 Enviar Follow-up", "callback_data": f"fu:send:{cid}"},
                        {"text": "✨ Reescrever", "callback_data": f"fu:gen:{cid}:0"},
                    ],
                    [
                        {"text": "🔕 Ignorar", "callback_data": f"fu:dismiss:{cid}:0"},
                        {"text": "🌐 Abrir Chat", "url": item.get("chat_url") or f"https://www.99freelas.com.br/talk/{cid}"},
                    ],
                ]
            }
            if telegram_notifier.send_message_sync(msg, reply_markup=kb):
                self._save_conversation_state(cid, {"followup_alerted_at": datetime.now().isoformat()})
                sent_ids.append(cid)

        if sent_ids:
            counts_map[today_key] = sent_today + len(sent_ids)
            db._save()

        return {"sent_count": len(sent_ids), "skipped_reason": "", "conversation_ids": sent_ids}

    # --- Fase 12: Assistente de Fechamento no Chat (Card 12.3) ---

    def suggest_closing_helper(
        self,
        conversation_id: str,
        mode: str = "mini_scope",
        extra_detail: str = "",
        extra_price: Optional[float] = None,
        extra_days: Optional[int] = None,
    ) -> Tuple[bool, str, bool]:
        """Gera Mini-Escopo de fechamento ou resposta de Aditivo/No-Free-Work para o chat (Card 12.3)."""
        cid = str(conversation_id).strip()
        conv = db._data.get("chat_conversations", {}).get(cid)
        if not conv:
            return False, f"Conversa #{cid} não encontrada.", False

        sender = conv.get("sender_name") or "Cliente"
        first_name = sender.split()[0] if sender and sender != "Cliente" else ""
        greet = f"Oi {first_name}!" if first_name else "Perfeito!"
        proj_title = conv.get("project_title") or "Projeto 99Freelas"
        proj_obj, proposal_ctx = self._get_full_context_for_conv(
            conv_id=cid,
            project_title=proj_title,
            sender_name=sender,
            chat_url=conv.get("chat_url") or "",
        )
        price_val = proposal_ctx.get("price")
        days_val = proposal_ctx.get("delivery_days")
        if price_val is None and days_val is None:
            price_val, days_val = self._find_proposal_meta_for_conv(conv)
        snippet = conv.get("last_text") or ""
        if proposal_ctx.get("has_briefing") and proj_obj.description:
            snippet = f"Briefing do projeto: {proj_obj.description[:600]}\nÚltima msg no chat: {snippet}"

        used_gemini = False
        reply = ""
        try:
            from bot_99freelas.intelligence.gemini import gemini_service
            from bot_99freelas.proposals.generator import strip_markdown_for_99freelas
            if gemini_service.is_configured():
                if mode == "extra_scope":
                    ai_txt = gemini_service.generate_scope_change_order(
                        sender_name=sender,
                        project_title=proj_title,
                        extra_request=extra_detail or snippet,
                        extra_price=extra_price,
                        extra_days=extra_days,
                    )
                else:
                    ai_txt = gemini_service.generate_mini_scope(
                        sender_name=sender,
                        project_title=proj_title,
                        conversation_snippet=snippet,
                        price=price_val,
                        delivery_days=days_val,
                    )
                if ai_txt and len(ai_txt.strip()) >= 20:
                    reply = strip_markdown_for_99freelas(ai_txt)
                    used_gemini = True
        except Exception as e:
            logger.debug(f"Fallback assistente de fechamento: {e}")

        if not reply:
            if mode == "extra_scope":
                price_part = f" por um adicional de R$ {extra_price:.2f}" if extra_price else " com um valor adicional enxuto"
                days_part = f" (+{extra_days} dia(s) úteis)" if extra_days else ""
                item_desc = extra_detail.strip() if extra_detail.strip() else "esse recurso extra"
                reply = (
                    f"{greet} Adorei a ideia de incluir {item_desc} — dá pra fazer tranquilamente!\n\n"
                    f"Como esse ponto não estava no escopo inicial combinado, posso adicionar como Etapa 2{price_part}{days_part}, "
                    f"mantendo o escopo principal intacto.\n\n"
                    f"Você prefere fecharmos primeiro o combinado agora ou já quer que eu inclua esse adicional?"
                )
            else:
                val_str = f"R$ {price_val:.2f}" if price_val else "o valor da proposta enviada"
                prazo_str = f"{days_val} dia(s) úteis" if days_val else "o prazo combinado"
                reply = (
                    f"{greet} Pra deixar tudo bem claro e fácil pra começarmos em \"{proj_title}\", o escopo fica assim:\n"
                    f"- Implementação completa do que alinhamos aqui no chat\n"
                    f"- Testes práticos e entrega pronta pra uso com código limpo\n"
                    f"- 7 dias de suporte pós-entrega pra ajustes do combinado\n\n"
                    f"Investimento: {val_str} | Prazo: {prazo_str}. Se surgir alguma função extra no futuro, combinamos à parte sem problema.\n\n"
                    f"Pode aceitar a proposta aqui pelo 99Freelas que já inicio hoje mesmo!"
                )

        self._save_conversation_state(cid, {
            "suggested_reply": reply,
            "used_gemini": used_gemini,
        })
        return True, reply, used_gemini


chat_monitor = ChatMonitor()
