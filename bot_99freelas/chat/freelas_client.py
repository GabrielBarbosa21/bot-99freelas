"""Cliente HTTP autenticado para leitura e envio real de mensagens no chat do 99Freelas (Card 10.1)."""

import re
import json
import html
import logging
import urllib.request
import urllib.parse
import urllib.error
from typing import List, Dict, Any, Optional, Tuple

from bot_99freelas.config import settings
from bot_99freelas.crawler.session import session_manager
from bot_99freelas.crawler.submitter import (
    SUCCESS_STATUS_IDS,
    RESULT_STATUS_USUARIO_DESLOGADO,
    ProposalSubmitter,
)

logger = logging.getLogger("FreelasChatClient")


def _clean_html_text(raw: Any) -> str:
    """Limpa entidades HTML e tags simples retornadas pela API do 99Freelas."""
    if not raw:
        return ""
    txt = str(raw).replace("<br/>", "\n").replace("<br>", "\n").replace("<br />", "\n")
    txt = re.sub(r"<[^>]+>", "", txt)
    return html.unescape(txt).strip()


class FreelasChatClient:
    """Comunicação real com os endpoints oficiais de conversas do 99Freelas."""

    BASE_URL = "https://www.99freelas.com.br"
    LIST_NEW_URL = f"{BASE_URL}/services/consultas/listarNovasMensagens"
    LIST_MESSAGES_URL = f"{BASE_URL}/services/consultas/listarMensagensConversa"
    SEND_MESSAGE_URL = f"{BASE_URL}/services/user/enviarMensagemConversa"

    def __init__(self):
        self.session = session_manager

    def _headers(self, cookie_header: str, referer: Optional[str] = None) -> Dict[str, str]:
        return {
            **self.session.DEFAULT_HEADERS,
            "Cookie": cookie_header,
            "Origin": self.BASE_URL,
            "Referer": referer or f"{self.BASE_URL}/messages",
            "X-Requested-With": "XMLHttpRequest",
            "Accept": "text/plain, */*; q=0.01",
        }

    def _get_json(self, url: str, cookie_header: str, referer: Optional[str] = None) -> Optional[Dict[str, Any]]:
        req = urllib.request.Request(url, headers=self._headers(cookie_header, referer=referer), method="GET")
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
        return ProposalSubmitter._decode_99freelas_response(raw)

    def _post_unique_param(
        self,
        url: str,
        payload_obj: Dict[str, Any],
        cookie_header: str,
        referer: Optional[str] = None,
    ) -> Tuple[int, str]:
        """Envia POST no formato ServiceUtils uniqueParam=true (form field data=encodeURIComponent(JSON))."""
        encoded_json = urllib.parse.quote(json.dumps(payload_obj, ensure_ascii=False), safe="")
        body = urllib.parse.urlencode({"data": encoded_json}).encode("utf-8")
        headers = {
            **self._headers(cookie_header, referer=referer),
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        }
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")

    def list_recent_conversations(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Lista as conversas/mensagens mais recentes da conta autenticada no 99Freelas."""
        cookie_header = self.session.get_cookie_header()
        if not cookie_header:
            return []

        url = f"{self.LIST_NEW_URL}?dhUltimaMensagem=0&limit={max(1, min(50, int(limit)))}"
        try:
            parsed = self._get_json(url, cookie_header)
            if not parsed:
                return []
            status_id = (parsed.get("status") or {}).get("id")
            if status_id not in SUCCESS_STATUS_IDS:
                logger.warning(f"listarNovasMensagens retornou status.id={status_id}")
                return []

            items = parsed.get("result") or []
            conversations: List[Dict[str, Any]] = []
            for item in items:
                if not isinstance(item, dict):
                    continue
                conv_id = str(item.get("idConversa") or "")
                msg_id = str(item.get("id") or "")
                if not conv_id or not msg_id:
                    continue
                conversations.append({
                    "message_id": msg_id,
                    "conversation_id": conv_id,
                    "sender_name": _clean_html_text(item.get("nomeRemetente") or "Cliente"),
                    "project_title": _clean_html_text(item.get("nomeProjeto") or "Projeto 99Freelas"),
                    "snippet": _clean_html_text(item.get("descricaoCurta") or ""),
                    "sent_by_me": bool(item.get("enviadaPorMim", False)),
                    "read": bool(item.get("visualizada", False)),
                    "timestamp_ms": int(item.get("dhEnvioLong") or 0),
                    "chat_url": f"{self.BASE_URL}/talk/{conv_id}",
                })
            return conversations
        except Exception as e:
            logger.warning(f"Falha ao listar conversas do 99Freelas: {e}")
            return []

    def get_conversation_messages(self, conversation_id: str, limit: int = 15) -> List[Dict[str, Any]]:
        """Busca o histórico completo de mensagens de uma conversa específica (sem marcar como lida)."""
        cookie_header = self.session.get_cookie_header()
        if not cookie_header:
            return []
        try:
            cid_int = int(str(conversation_id).strip())
        except ValueError:
            return []

        q_obj = {
            "idConversa": cid_int,
            "reverse": True,
            "visualizar": False,
            "dhCorte": 0,
            "start": 0,
            "limit": max(1, min(50, int(limit))),
        }
        q_encoded = urllib.parse.quote(json.dumps(q_obj, ensure_ascii=False), safe="")
        url = f"{self.LIST_MESSAGES_URL}?data={q_encoded}"
        try:
            parsed = self._get_json(url, cookie_header, referer=f"{self.BASE_URL}/talk/{cid_int}")
            if not parsed:
                return []
            status_id = (parsed.get("status") or {}).get("id")
            if status_id not in SUCCESS_STATUS_IDS:
                return []

            res = parsed.get("result") or {}
            my_user_id = ((res.get("conversaPessoa") or {}).get("pessoa") or {}).get("id")
            raw_msgs = res.get("mensagensDaConversa") or []
            messages: List[Dict[str, Any]] = []
            for m in raw_msgs:
                if not isinstance(m, dict):
                    continue
                pessoa = m.get("pessoa") or {}
                sender_id = pessoa.get("id")
                sender_name = _clean_html_text(pessoa.get("nomeDecoded") or pessoa.get("nome") or "Participante")
                text = _clean_html_text(m.get("texto") or m.get("descricao") or m.get("mensagem") or "")
                ts_raw = (
                    m.get("dhCriacaoInMillis")
                    or m.get("dhEnvioLong")
                    or m.get("dhEnvio")
                    or 0
                )
                try:
                    ts_ms = int(ts_raw)
                except (TypeError, ValueError):
                    ts_ms = 0
                messages.append({
                    "id": str(m.get("id") or ""),
                    "sender_id": sender_id,
                    "sender_name": sender_name,
                    "text": text,
                    "is_from_me": (my_user_id is not None and sender_id == my_user_id),
                    "timestamp_ms": ts_ms,
                })
            # Garante ordem estritamente cronológica (mais antiga -> mais recente)
            messages.sort(
                key=lambda item: (
                    int(item.get("timestamp_ms") or 0),
                    int(item["id"]) if str(item.get("id") or "").isdigit() else 0,
                )
            )
            return messages
        except Exception as e:
            logger.warning(f"Falha ao ler mensagens da conversa #{conversation_id}: {e}")
            return []

    def send_message(
        self,
        conversation_id: str,
        text: str,
        dry_run: Optional[bool] = None,
    ) -> Tuple[bool, str]:
        """Envia uma mensagem real no chat do 99Freelas via /services/user/enviarMensagemConversa."""
        clean_text = (text or "").strip()
        if not clean_text:
            return False, "O texto da mensagem não pode ser vazio."

        try:
            cid_int = int(str(conversation_id).strip())
        except ValueError:
            return False, f"ID de conversa inválido: '{conversation_id}'."

        is_dry_run = settings.PROPOSAL_DRY_RUN if dry_run is None else dry_run
        if is_dry_run:
            logger.info(f"[DRY-RUN CHAT] Resposta simulada para conversa #{cid_int}: '{clean_text[:80]}'")
            return True, f"[DRY-RUN] Resposta simulada na conversa #{cid_int} (mude para LIVE para enviar de verdade)."

        cookie_header = self.session.get_cookie_header()
        if not cookie_header:
            return False, "Nenhuma sessão ativa do 99Freelas. Conecte os cookies primeiro."

        referer = f"{self.BASE_URL}/talk/{cid_int}"
        payload = {"idConversa": cid_int, "texto": clean_text, "idsArquivos": []}

        try:
            status_code, raw = self._post_unique_param(self.SEND_MESSAGE_URL, payload, cookie_header, referer=referer)
            parsed = ProposalSubmitter._decode_99freelas_response(raw)
            if not parsed:
                return False, f"Resposta inesperada do 99Freelas (HTTP {status_code}). Possível sessão expirada."

            status_id = (parsed.get("status") or {}).get("id")
            raw_lower = json.dumps(parsed, ensure_ascii=False).lower()
            if (
                status_id not in SUCCESS_STATUS_IDS
                and "padraosuspeito" in raw_lower
                and "bloqueado" not in raw_lower
            ):
                payload["confirmarPadraoDetectado"] = True
                status_code, raw = self._post_unique_param(self.SEND_MESSAGE_URL, payload, cookie_header, referer=referer)
                parsed = ProposalSubmitter._decode_99freelas_response(raw) or {}
                status_id = (parsed.get("status") or {}).get("id")

            if status_code in (200, 201) and status_id in SUCCESS_STATUS_IDS:
                logger.info(f"[CHAT LIVE OK] Mensagem enviada na conversa #{cid_int} do 99Freelas!")
                return True, f"Mensagem enviada de verdade no chat do 99Freelas (Conversa #{cid_int})!"

            if status_id == RESULT_STATUS_USUARIO_DESLOGADO:
                return False, "Sessão expirada no 99Freelas (usuário deslogado). Renove os cookies."

            err_msg = ProposalSubmitter._extract_error_message(parsed)
            return False, f"99Freelas recusou a mensagem: {err_msg}"
        except urllib.error.HTTPError as e:
            return False, f"Erro HTTP {e.code} do 99Freelas ao enviar mensagem."
        except Exception as e:
            logger.error(f"Erro ao enviar mensagem no chat #{cid_int}: {e}")
            return False, f"Falha de rede ao enviar mensagem: {e}"


freelas_chat_client = FreelasChatClient()
