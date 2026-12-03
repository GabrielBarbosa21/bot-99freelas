"""Módulo de submissão real de propostas autenticadas no 99Freelas (Card 2.4, Card 7.4 & Fix Envio Real)."""

import re
import json
import logging
import urllib.request
import urllib.parse
import urllib.error
from typing import Optional, Dict, Any
from pydantic import BaseModel

from bot_99freelas.config import settings
from bot_99freelas.models.project import Project
from bot_99freelas.proposals.generator import GeneratedProposal
from bot_99freelas.crawler.session import session_manager
from bot_99freelas.storage.db import db

logger = logging.getLogger("ProposalSubmitter")

# Constantes reais de NineNineFreelas.constants.ResultStatus
RESULT_STATUS_SUCESSO = 1
RESULT_STATUS_META_COMPLETADA = 5
RESULT_STATUS_RESULTADO_BOOLEANO = 7
RESULT_STATUS_USUARIO_DESLOGADO = 8
SUCCESS_STATUS_IDS = {
    RESULT_STATUS_SUCESSO,
    RESULT_STATUS_META_COMPLETADA,
    RESULT_STATUS_RESULTADO_BOOLEANO,
}


class SubmissionResult(BaseModel):
    """Resultado da tentativa de envio da proposta."""
    success: bool
    simulated: bool
    message: str
    response_code: Optional[int] = None


class ProposalSubmitter:
    """Responsável pelo despacho real e autenticado da proposta via API oficial do 99Freelas."""

    SUBMIT_ENDPOINT = "https://www.99freelas.com.br/services/project/enviarProposta"
    MAX_PROPOSAL_CHARS = 3000

    def __init__(self, dry_run: Optional[bool] = None):
        # Se dry_run for None, respeita dinamicamente settings.PROPOSAL_DRY_RUN
        self._dry_run_override = dry_run
        self.session = session_manager

    @property
    def dry_run(self) -> bool:
        if self._dry_run_override is not None:
            return self._dry_run_override
        return settings.PROPOSAL_DRY_RUN

    @dry_run.setter
    def dry_run(self, value: Optional[bool]) -> None:
        self._dry_run_override = value

    @staticmethod
    def _extract_numeric_project_id(project: Project) -> Optional[str]:
        """Extrai o ID numérico do projeto exigido por EnviarPropostaVO.idProjeto."""
        if project.id:
            m = re.search(r"(\d+)$", str(project.id).strip())
            if m:
                return m.group(1)
        if project.url:
            m = re.search(r"-(\d+)(?:[/?#]|$)", project.url)
            if m:
                return m.group(1)
            m2 = re.search(r"/(\d+)(?:[/?#]|$)", project.url)
            if m2:
                return m2.group(1)
        return None

    @staticmethod
    def _build_bid_referer(project: Project) -> str:
        """Constrói a URL da página de envio (/project/bid/<slug>) usada como Referer."""
        url = (project.url or "").strip()
        if "/project/bid/" in url:
            return url
        if "/project/" in url:
            return url.replace("/project/", "/project/bid/", 1)
        return url or "https://www.99freelas.com.br/projects"

    @staticmethod
    def _decode_99freelas_response(raw_body: str) -> Optional[Dict[str, Any]]:
        """Decodifica a resposta do ServiceUtils do 99Freelas (JSON puro ou URL-encoded)."""
        text = (raw_body or "").strip()
        if not text:
            return None
        for candidate in (text, urllib.parse.unquote(text), urllib.parse.unquote_plus(text)):
            try:
                parsed = json.loads(candidate)
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                continue
        return None

    @staticmethod
    def _extract_error_message(parsed: Dict[str, Any]) -> str:
        """Extrai mensagens legíveis de falha retornadas pelo backend do 99Freelas."""
        msgs = []
        for key in ("mensagens", "messages", "errors", "erros", "falhas"):
            val = parsed.get(key)
            if isinstance(val, list):
                for item in val:
                    if isinstance(item, dict):
                        txt = item.get("msg") or item.get("message") or item.get("descricao") or item.get("texto")
                        if txt:
                            msgs.append(str(txt))
                    elif item:
                        msgs.append(str(item))
            elif isinstance(val, str) and val.strip():
                msgs.append(val.strip())

        for key in ("message", "mensagem", "msg", "error"):
            val = parsed.get(key)
            if isinstance(val, str) and val.strip():
                msgs.append(val.strip())

        result = parsed.get("result")
        if isinstance(result, dict):
            for key in ("message", "mensagem", "msg", "descricao"):
                val = result.get(key)
                if isinstance(val, str) and val.strip():
                    msgs.append(val.strip())
        elif isinstance(result, str) and result.strip():
            msgs.append(result.strip())

        status_obj = parsed.get("status")
        if isinstance(status_obj, dict):
            desc = status_obj.get("descricao") or status_obj.get("nome") or status_obj.get("message")
            if desc and not msgs:
                msgs.append(str(desc))

        return " | ".join(dict.fromkeys(msgs)) if msgs else "O 99Freelas recusou a proposta sem mensagem detalhada."

    def _build_payload(
        self,
        numeric_id: str,
        proposal: GeneratedProposal,
        confirm_pattern: bool = False,
    ) -> Dict[str, Any]:
        """Monta o objeto JSON compatível com NineNineFreelas.vos.EnviarPropostaVO (texto limpo sem Markdown)."""
        from bot_99freelas.proposals.generator import strip_markdown_for_99freelas
        clean_text = strip_markdown_for_99freelas(proposal.text or "")[: self.MAX_PROPOSAL_CHARS]
        payload: Dict[str, Any] = {
            "idProjeto": numeric_id,
            "isAdmin": False,
            "oferta": f"{float(proposal.price):.2f}",
            "oferta_htmlid": "oferta",
            "duracaoEstimada": max(1, int(proposal.delivery_days)),
            "duracaoEstimada_htmlid": "duracao-estimada",
            "proposta": clean_text,
            "proposta_htmlid": "proposta",
            "promover": False,
            "promover_htmlid": "highlight-bid",
            "confirmarAcao": True,
            "novaProposta": True,
        }
        if confirm_pattern:
            payload["confirmarPadraoDetectado"] = True
        return payload

    def _post_json(self, payload: Dict[str, Any], cookie_header: str, referer_url: str) -> tuple[int, str]:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            self.SUBMIT_ENDPOINT,
            data=data,
            headers={
                **self.session.DEFAULT_HEADERS,
                "Cookie": cookie_header,
                "Origin": "https://www.99freelas.com.br",
                "Referer": referer_url,
                "Content-Type": "application/json; charset=UTF-8",
                "Accept": "text/plain, */*; q=0.01",
                "X-Requested-With": "XMLHttpRequest",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return resp.status, raw

    def submit(
        self,
        project: Project,
        proposal: GeneratedProposal,
        increment_connection: bool = True,
    ) -> SubmissionResult:
        """Envia a proposta para o projeto especificado (respeitando PROPOSAL_DRY_RUN)."""
        is_dry_run = self.dry_run

        # 1. Validação de conexões diárias disponíveis
        if not db.can_send_proposal_today():
            return SubmissionResult(
                success=False,
                simulated=is_dry_run,
                message="Limite diário de conexões esgotado.",
            )

        # 2. Modo Simulação Segura (Dry-Run)
        if is_dry_run:
            logger.info(
                f"[SIMULAÇÃO DRY-RUN] Proposta simulada com sucesso para '{project.title}' | "
                f"Valor: R$ {proposal.price:.2f} | Prazo: {proposal.delivery_days}d"
            )
            if increment_connection:
                db.increment_today_connections()
            return SubmissionResult(
                success=True,
                simulated=True,
                message=f"Proposta simulada com sucesso no modo teste (Dry-run). Conexões usadas hoje: {db.get_today_connections_used()}",
                response_code=200,
            )

        # 3. Modo Live Autenticado (API real /services/project/enviarProposta)
        cookie_header = self.session.get_cookie_header()
        if not cookie_header:
            return SubmissionResult(
                success=False,
                simulated=False,
                message="Nenhuma sessão ativa encontrada. Faça login ou adicione os cookies primeiro.",
            )

        numeric_id = self._extract_numeric_project_id(project)
        if not numeric_id:
            return SubmissionResult(
                success=False,
                simulated=False,
                message=f"Não foi possível extrair o ID numérico do projeto ('{project.id}' / '{project.url}').",
            )

        referer_url = self._build_bid_referer(project)
        payload = self._build_payload(numeric_id, proposal, confirm_pattern=False)

        try:
            status_code, raw_body = self._post_json(payload, cookie_header, referer_url)
            parsed = self._decode_99freelas_response(raw_body)

            if not parsed:
                snippet = raw_body[:160].replace("\n", " ")
                logger.error(f"Resposta não-JSON do 99Freelas (HTTP {status_code}): {snippet}")
                return SubmissionResult(
                    success=False,
                    simulated=False,
                    message=f"Resposta inesperada do 99Freelas (HTTP {status_code}). Possível sessão expirada ou bloqueio.",
                    response_code=status_code,
                )

            status_obj = parsed.get("status") if isinstance(parsed.get("status"), dict) else {}
            status_id = status_obj.get("id")

            # Se o 99Freelas pedir confirmação de padrão suspeito (não bloqueado), reenvia confirmado
            raw_lower = json.dumps(parsed, ensure_ascii=False).lower()
            if (
                status_id not in SUCCESS_STATUS_IDS
                and "padraosuspeito" in raw_lower
                and "bloqueado" not in raw_lower
            ):
                logger.info("99Freelas solicitou confirmação de padrão na proposta; reenviando com confirmarPadraoDetectado=True.")
                payload_confirm = self._build_payload(numeric_id, proposal, confirm_pattern=True)
                status_code, raw_body = self._post_json(payload_confirm, cookie_header, referer_url)
                parsed = self._decode_99freelas_response(raw_body) or {}
                status_obj = parsed.get("status") if isinstance(parsed.get("status"), dict) else {}
                status_id = status_obj.get("id")

            if status_code in (200, 201) and status_id in SUCCESS_STATUS_IDS:
                if increment_connection:
                    db.increment_today_connections()
                logger.info(
                    f"[ENVIO LIVE OK] Proposta enviada no 99Freelas para projeto #{numeric_id} ('{project.title}') "
                    f"| Oferta: R$ {proposal.price:.2f} | Prazo: {proposal.delivery_days}d"
                )
                return SubmissionResult(
                    success=True,
                    simulated=False,
                    message=f"Proposta enviada de verdade no 99Freelas (Projeto #{numeric_id})!",
                    response_code=status_code,
                )

            if status_id == RESULT_STATUS_USUARIO_DESLOGADO:
                return SubmissionResult(
                    success=False,
                    simulated=False,
                    message="Sessão expirada no 99Freelas (usuário deslogado). Renove os cookies em 🔑 Sessão.",
                    response_code=401,
                )

            err_detail = self._extract_error_message(parsed)
            logger.warning(f"99Freelas recusou proposta para #{numeric_id} (status.id={status_id}): {err_detail}")
            return SubmissionResult(
                success=False,
                simulated=False,
                message=f"99Freelas recusou o envio: {err_detail}",
                response_code=status_code,
            )

        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")[:200]
            logger.error(f"Erro HTTP {e.code} ao submeter proposta no 99Freelas: {err_body}")
            return SubmissionResult(
                success=False,
                simulated=False,
                message=f"Erro HTTP {e.code} do 99Freelas ao enviar proposta.",
                response_code=e.code,
            )
        except Exception as e:
            logger.error(f"Erro ao submeter proposta: {e}")
            return SubmissionResult(
                success=False,
                simulated=False,
                message=f"Falha de rede ou sessão expirada: {e}",
            )


proposal_submitter = ProposalSubmitter()
