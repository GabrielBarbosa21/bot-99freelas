"""Rastreador real de propostas enviadas em /my-proposals no 99Freelas (Card 10.4)."""

import re
import html
import logging
import urllib.request
from datetime import datetime
from typing import List, Dict, Any

from bot_99freelas.crawler.session import session_manager
from bot_99freelas.storage.db import db

logger = logging.getLogger("MyProposalsTracker")


def _parse_brl_float(val_str: str) -> float:
    m = re.search(r"([\d\.]+,\d{2}|\d+)", val_str or "")
    if not m:
        return 0.0
    clean = m.group(1).replace(".", "").replace(",", ".")
    try:
        return float(clean)
    except ValueError:
        return 0.0


class MyProposalsTracker:
    """Lê /my-proposals no 99Freelas, detecta mudanças de status e atualiza Kanban/KPIs/Telegram."""

    BASE_URL = "https://www.99freelas.com.br"

    def __init__(self):
        self.session = session_manager

    @classmethod
    def parse_my_proposals_html(cls, html_content: str) -> List[Dict[str, Any]]:
        """Extrai todas as propostas reais da página /my-proposals."""
        if not html_content:
            return []
        blocks = re.split(r'<li[^>]*class=["\'][^"\']*box-proposta[^"\']*["\'][^>]*>', html_content, flags=re.I)[1:]
        items: List[Dict[str, Any]] = []
        for b in blocks:
            status_m = re.search(
                r'<span[^>]*class=["\'][^"\']*status(?:\s+status-proposta-(\d+))?[^"\']*["\'][^>]*>(.*?)</span>',
                b,
                re.S | re.I,
            )
            status_code = status_m.group(1) if status_m and status_m.group(1) else ""
            status_label = html.unescape(re.sub(r"<[^>]+>", "", status_m.group(2))).strip() if status_m else "Desconhecido"

            link_m = re.search(r'<a[^>]*href=["\'](/project/[^"\']+)["\'][^>]*>(.*?)</a>', b, re.S | re.I)
            if not link_m:
                continue
            rel_url = link_m.group(1).split("?")[0]
            title = html.unescape(re.sub(r"<[^>]+>", "", link_m.group(2))).strip()
            id_m = re.search(r"-(\d+)$", rel_url)
            project_id = id_m.group(1) if id_m else rel_url.split("/")[-1]
            project_url = f"{cls.BASE_URL}{rel_url}"

            sent_m = re.search(r"Enviada:\s*<b>([^<]+)</b>", b, re.I)
            offer_m = re.search(r"Oferta:\s*<b>([^<]+)</b>", b, re.I)
            final_m = re.search(r"Oferta Final:\s*<b>([^<]+)</b>", b, re.I)
            dur_m = re.search(r"Duração estimada:\s*<b>([^<]+)</b>", b, re.I)
            talk_m = re.search(r'href=["\'](/talk/(\d+))["\'][^>]*>[^<]*\((\d+)\)', b, re.I)

            items.append({
                "project_id": project_id,
                "project_title": title,
                "project_url": project_url,
                "status_code": status_code,
                "status_label": status_label,
                "sent_date": sent_m.group(1).strip() if sent_m else "",
                "offer_value": _parse_brl_float(offer_m.group(1)) if offer_m else 0.0,
                "final_value": _parse_brl_float(final_m.group(1)) if final_m else 0.0,
                "delivery_text": dur_m.group(1).strip() if dur_m else "",
                "conversation_id": talk_m.group(2) if talk_m else "",
                "chat_url": f"{cls.BASE_URL}{talk_m.group(1)}" if talk_m else "",
                "messages_count": int(talk_m.group(3)) if talk_m else 0,
            })
        return items

    def fetch_my_proposals(self, limit: int = 30) -> List[Dict[str, Any]]:
        """Consulta /my-proposals no 99Freelas com a sessão autenticada."""
        cookie_header = self.session.get_cookie_header()
        if not cookie_header:
            return []
        url = f"{self.BASE_URL}/my-proposals?limit={max(5, min(50, int(limit)))}"
        try:
            req = urllib.request.Request(
                url,
                headers={**self.session.DEFAULT_HEADERS, "Cookie": cookie_header},
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw_html = resp.read().decode("utf-8", errors="ignore")
            return self.parse_my_proposals_html(raw_html)
        except Exception as e:
            logger.warning(f"Falha ao consultar /my-proposals no 99Freelas: {e}")
            return []

    def get_tracked_proposals(self) -> List[Dict[str, Any]]:
        """Retorna snapshot salvo das propostas acompanhadas."""
        return list(db._data.get("tracked_my_proposals", {}).values())

    def sync_and_notify(self) -> Dict[str, Any]:
        """Sincroniza /my-proposals, detecta mudanças de status, atualiza Kanban/KPIs e alerta no Telegram."""
        remote_items = self.fetch_my_proposals(limit=30)
        if not remote_items:
            return {"total": len(self.get_tracked_proposals()), "changes": []}

        tracked = db._data.setdefault("tracked_my_proposals", {})
        is_bootstrap = len(tracked) == 0
        changes: List[Dict[str, Any]] = []
        dirty = False
        comparable_keys = (
            "project_id",
            "project_title",
            "project_url",
            "status_code",
            "status_label",
            "sent_date",
            "offer_value",
            "final_value",
            "delivery_text",
            "conversation_id",
            "chat_url",
            "messages_count",
        )

        for item in remote_items:
            pid = item["project_id"]
            prev = tracked.get(pid)
            new_status = item["status_label"]
            prev_status = prev.get("status_label") if prev else None

            item_changed = prev is None or any(prev.get(k) != item.get(k) for k in comparable_keys)
            if item_changed:
                tracked[pid] = {**item, "synced_at": datetime.now().isoformat()}
                dirty = True

            if is_bootstrap or not prev or prev_status == new_status:
                continue

            change_info = {
                "project_id": pid,
                "project_title": item["project_title"],
                "old_status": prev_status,
                "new_status": new_status,
                "offer_value": item["offer_value"],
                "project_url": item["project_url"],
                "chat_url": item["chat_url"],
            }
            changes.append(change_info)

            # Atualiza status interno das propostas separando cancelamento do cliente de rejeição real
            low_st = new_status.lower()
            is_accepted = any(k in low_st for k in ("aceit", "andamento", "contratad", "escolhid"))
            is_canceled = any(k in low_st for k in ("cancel", "encerrad"))
            is_rejected = (not is_canceled) and any(k in low_st for k in ("rejeit", "recus", "outro freelancer"))

            if is_accepted or is_canceled or is_rejected:
                new_local_status = "accepted" if is_accepted else ("canceled" if is_canceled else "rejected")
                for local_p in db._data.get("proposals", []):
                    if str(local_p.get("project_id")) == str(pid):
                        local_p["status"] = new_local_status
                        dirty = True
                        if is_accepted and item["offer_value"] > 0:
                            local_p["price"] = item["offer_value"]

            if is_accepted:
                try:
                    from bot_99freelas.dashboard.kanban import kanban_manager
                    kanban_manager.create_task(
                        project_id=pid,
                        title=f"Entregar: {item['project_title'][:60]}",
                        description=f"Proposta aceita no 99Freelas (R$ {item['offer_value']:.2f} | {item['delivery_text']}).",
                    )
                except Exception as e:
                    logger.warning(f"Erro ao criar tarefa Kanban automática: {e}")

            # Notifica mudança no Telegram
            try:
                from bot_99freelas.notifier.telegram import telegram_notifier, _esc
                if telegram_notifier.enabled:
                    icon = "🎉" if is_accepted else ("🚫" if is_canceled else ("❌" if is_rejected else "👀"))
                    msg = (
                        f"{icon} <b>ATUALIZAÇÃO DE PROPOSTA NO 99FREELAS!</b>\n\n"
                        f"📌 <b>{_esc(item['project_title'])}</b>\n"
                        f"🔄 Status: <i>{_esc(prev_status)}</i> ➔ <b>{_esc(new_status)}</b>\n"
                        f"💰 Oferta: <b>R$ {item['offer_value']:.2f}</b> ({_esc(item['delivery_text'])})"
                        + ("\n✅ Tarefa criada automaticamente no seu Kanban!" if is_accepted else "")
                    )
                    row = [{"text": "🔗 Ver Projeto", "url": item["project_url"]}]
                    if item["chat_url"]:
                        row.append({"text": "💬 Abrir Chat", "url": item["chat_url"]})
                    telegram_notifier.send_message_sync(msg, reply_markup={"inline_keyboard": [row]})
            except Exception as e:
                logger.warning(f"Aviso alerta Telegram /my-proposals: {e}")

        if dirty or changes:
            db._save()
        return {"total": len(remote_items), "changes": changes}


my_proposals_tracker = MyProposalsTracker()
