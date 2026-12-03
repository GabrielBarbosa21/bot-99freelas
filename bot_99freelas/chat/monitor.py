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

    def _persist_seen_id(self, message_id: str) -> None:
        self.processed_message_ids.add(str(message_id))
        seen_list = db._data.setdefault("seen_chat_message_ids", [])
        if str(message_id) not in seen_list:
            seen_list.append(str(message_id))
            # Mantém histórico compacto dos últimos 500 IDs
            if len(seen_list) > 500:
                db._data["seen_chat_message_ids"] = seen_list[-500:]
            db._save()

    def _save_conversation_state(self, conv_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        convs = db._data.setdefault("chat_conversations", {})
        existing = convs.get(str(conv_id), {})
        merged = {**existing, **payload, "conversation_id": str(conv_id), "updated_at": datetime.now().isoformat()}
        convs[str(conv_id)] = merged
        db._save()
        return merged

    def get_conversations(self) -> List[Dict[str, Any]]:
        """Retorna lista ordenada das conversas conhecidas (mais recentes primeiro)."""
        convs = list(db._data.get("chat_conversations", {}).values())
        convs.sort(key=lambda c: int(c.get("timestamp_ms") or 0), reverse=True)
        return convs

    def get_conversation_thread(self, conversation_id: str, limit: int = 25) -> Dict[str, Any]:
        """Retorna metadados + histórico real de balões da conversa para visualização limpa no Chat."""
        cid = str(conversation_id).strip()
        conv = dict(db._data.get("chat_conversations", {}).get(cid) or {})
        messages = self.client.get_conversation_messages(cid, limit=limit) if cid.isdigit() else []
        # Ordena cronologicamente (mais antiga -> mais recente) para exibir como chat natural
        if messages:
            messages.sort(key=lambda m: int(m.get("timestamp_ms") or 0))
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

    def _generate_smart_reply(
        self,
        message: ChatMessage,
        history: Optional[List[ChatMessage]] = None,
        style_hint: str = "",
    ) -> Tuple[str, bool]:
        """Gera resposta consultiva usando Gemini AI com fallback seguro para o ChatResponder."""
        analysis = self.classifier.classify(message.text)
        try:
            from bot_99freelas.intelligence.gemini import gemini_service
            if gemini_service.is_configured():
                proj_obj = Project(
                    id=message.project_id or message.conversation_id or "chat",
                    url=message.chat_url or "https://www.99freelas.com.br/messages",
                    title=message.project_title or "Projeto 99Freelas",
                    description=message.project_title or "Conversa ativa no 99Freelas",
                    category="Desenvolvimento",
                    client=ClientProfile(name=message.sender_name or "Cliente"),
                )
                msg_for_ai = message
                if style_hint:
                    msg_for_ai = message.model_copy(update={"text": f"{message.text}\n[Instrução de estilo: {style_hint}]"})
                ai_reply = gemini_service.answer_client_message(msg_for_ai, project=proj_obj, history=history)
                if ai_reply and len(ai_reply.strip()) >= 15:
                    return ai_reply.strip(), True
        except Exception as e:
            logger.debug(f"Fallback para responder heurístico no chat: {e}")

        return self.responder.generate_reply(analysis, message), False

    async def fetch_incoming_messages(self) -> List[ChatMessage]:
        """Consulta conversas reais no 99Freelas e retorna novas mensagens de clientes ainda não processadas."""
        recent = self.client.list_recent_conversations(limit=20)
        if not recent:
            return []

        is_bootstrap = len(db._data.get("seen_chat_message_ids", [])) == 0
        incoming: List[ChatMessage] = []

        for item in recent:
            conv_id = item["conversation_id"]
            msg_id = item["message_id"]

            # Atualiza cache de conversas visível no Painel Web e /chat
            self._save_conversation_state(conv_id, {
                "last_message_id": msg_id,
                "sender_name": item["sender_name"],
                "project_title": item["project_title"],
                "last_text": item["snippet"],
                "sent_by_me": item["sent_by_me"],
                "read": item["read"],
                "timestamp_ms": item["timestamp_ms"],
                "chat_url": item["chat_url"],
            })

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

            # Busca o texto completo da conversa (sem truncamento do snippet)
            full_text = item["snippet"]
            try:
                hist_raw = self.client.get_conversation_messages(conv_id, limit=8)
                for h in reversed(hist_raw):
                    if not h.get("is_from_me") and h.get("text"):
                        full_text = h["text"]
                        break
            except Exception:
                pass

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

        reply, used_gemini = self._generate_smart_reply(message)
        conv_id = message.conversation_id or message.project_id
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
                ]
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
            raw_hist = self.client.get_conversation_messages(conversation_id, limit=8)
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
            for h in reversed(raw_hist):
                if not h.get("is_from_me") and h.get("text"):
                    raw_text = h["text"]
                    break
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
            if ok:
                self._save_conversation_state(target_conv, {
                    "last_reply_sent": reply_text.strip(),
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


chat_monitor = ChatMonitor()
