"""Monitor assíncrono contínuo de novos projetos com resiliência 24h e integração Web (Cards 5.1 & 5.3)."""

import asyncio
import time
import logging
from logging.handlers import RotatingFileHandler
import urllib.request
import urllib.error
import urllib.parse
from typing import List, Optional, Callable, Dict, Any, Tuple
from datetime import datetime
from pathlib import Path

from bot_99freelas.models.project import Project
from bot_99freelas.storage.db import db
from bot_99freelas.filters.relevance import ProjectFilter, FilterResult
from bot_99freelas.pricing.calculator import PricingCalculator
from bot_99freelas.proposals.generator import ProposalGenerator
from bot_99freelas.crawler.session import session_manager
from bot_99freelas.crawler.parser import FreelasParser
from bot_99freelas.notifier.telegram import telegram_notifier
from bot_99freelas.crawler.submitter import proposal_submitter
from bot_99freelas.config import BASE_DIR, settings

# Configuração de rotação segura de logs em arquivo (Card 5.3)
LOGS_DIR = BASE_DIR / "logs"
try:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
except Exception:
    pass

LOG_FILE = LOGS_DIR / "bot_99freelas.log"

logger = logging.getLogger("FreelasMonitor")
logger.setLevel(logging.INFO)
logger.propagate = False

# Evita adicionar múltiplos handlers em reloads
if not logger.handlers:
    try:
        file_handler = RotatingFileHandler(
            LOG_FILE,
            maxBytes=5 * 1024 * 1024,  # 5 MB por arquivo
            backupCount=3,
            encoding="utf-8"
        )
        file_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        logger.addHandler(file_handler)
    except Exception:
        pass

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(console_handler)


class FreelasMonitor:
    """Serviço contínuo para monitoramento resiliente de projetos no 99Freelas."""

    FEED_URLS = [
        "https://www.99freelas.com.br/projects?categoria=web-mobile-e-software&order=mais-recentes",
        "https://www.99freelas.com.br/projects?order=mais-recentes",
    ]

    def __init__(
        self,
        check_interval_seconds: int = 60,
        auto_send_threshold_score: float = 80.0,
        log_callback: Optional[Callable[[str], None]] = None,
        chat_interval_seconds: Optional[int] = None,
    ):
        self.check_interval_seconds = check_interval_seconds
        self.chat_interval_seconds = max(
            10,
            int(chat_interval_seconds if chat_interval_seconds is not None else settings.CHAT_POLL_INTERVAL_SECONDS),
        )
        self.auto_send_threshold_score = auto_send_threshold_score
        self.log_callback = log_callback
        self.stop_requested = False

        self.project_filter = ProjectFilter()
        self.pricing_calc = PricingCalculator()
        self.proposal_gen = ProposalGenerator(pricing_calc=self.pricing_calc, use_ai=True)
        self.last_hourly_report = time.time()
        self.last_followup_check = time.time() - 6900.0
        self._last_session_alert_ts = 0.0
        self._waf_block_streak = 0
        self._scan_waf_hits = 0
        self.last_scan_summary: Dict[str, Any] = {}

    def build_target_urls(self, cfg: Optional[Dict[str, Any]] = None) -> List[Tuple[str, str]]:
        """Constrói lista de (rótulo, URL) com ordenação por mais recentes, paginação e buscas por termo (Card 8.1)."""
        cfg = cfg if cfg is not None else (db.get_search_config() if db else {})
        categories = cfg.get("categories") or ["web-mobile-e-software"]
        search_queries = cfg.get("search_queries") or []
        sort_order = str(cfg.get("sort_order", "mais-recentes") or "mais-recentes").strip()
        try:
            pages_to_scan = max(1, min(5, int(cfg.get("pages_to_scan", 2))))
        except (ValueError, TypeError):
            pages_to_scan = 2

        targets: List[Tuple[str, str]] = []
        seen_urls = set()

        def _add(label: str, url: str) -> None:
            if url not in seen_urls:
                seen_urls.add(url)
                targets.append((label, url))

        # 1. Categorias configuradas x páginas
        for cat in categories:
            cat = str(cat).strip()
            if not cat:
                continue
            if cat.startswith("http"):
                _add(cat, cat)
            else:
                for page in range(1, pages_to_scan + 1):
                    params = {"categoria": cat, "order": sort_order}
                    if page > 1:
                        params["page"] = str(page)
                    url = f"https://www.99freelas.com.br/projects?{urllib.parse.urlencode(params)}"
                    label = f"categoria:{cat}" + (f" (pág {page})" if page > 1 else "")
                    _add(label, url)

        # 2. Buscas diretas por palavra-chave no 99Freelas (?q=...)
        # Quando há uma categoria única configurada (ex.: web-mobile-e-software), aplica-a também nas buscas ?q=
        # para evitar trazer vagas de vídeo/design/marketing/direito em termos amplos como 'ia' ou 'api'.
        slug_cats = [str(c).strip() for c in categories if str(c).strip() and not str(c).strip().startswith("http")]
        primary_cat = slug_cats[0] if len(slug_cats) == 1 else ""
        for q in search_queries:
            q = str(q).strip()
            if not q:
                continue
            params = {"q": q, "order": sort_order}
            if primary_cat:
                params["categoria"] = primary_cat
            url = f"https://www.99freelas.com.br/projects?{urllib.parse.urlencode(params)}"
            _add(f"busca:'{q}'", url)

        if not targets:
            for u in self.FEED_URLS:
                _add(u, u)

        return targets

    def log(self, message: str, level: str = "info") -> None:
        """Emite mensagem de log para console, arquivo rotativo e callback web."""
        print(message)
        if level == "warning":
            logger.warning(message)
        elif level == "error":
            logger.error(message)
        else:
            logger.info(message)

        if self.log_callback:
            try:
                self.log_callback(message)
            except Exception:
                pass

    def stop(self) -> None:
        """Sinaliza parada imediata para o ciclo contínuo."""
        self.stop_requested = True

    async def _fetch_url_with_retry(self, url: str, headers: dict, max_retries: int = 3) -> Optional[str]:
        """Executa requisição HTTP resiliente com retentativas, backoff e circuit breaker contra 403/429 (Card 5.3)."""
        loop = asyncio.get_event_loop()
        for attempt in range(1, max_retries + 1):
            if self.stop_requested:
                return None
            try:
                req = urllib.request.Request(url, headers=headers)
                html = await loop.run_in_executor(
                    None,
                    lambda: urllib.request.urlopen(req, timeout=12).read().decode("utf-8", errors="ignore")
                )
                return html
            except urllib.error.HTTPError as e:
                if e.code in (403, 429):
                    self._scan_waf_hits += 1
                    self.log(
                        f"🛡️ Bloqueio temporário (HTTP {e.code}) ao consultar '{url}' — pausando retentativas para não agravar o WAF.",
                        level="warning",
                    )
                    return None
                backoff = 2 ** attempt
                if attempt < max_retries:
                    self.log(f"⚠️ [Tentativa {attempt}/{max_retries}] Falha na rede ao consultar '{url}': {e}. Reconectando em {backoff}s...", level="warning")
                    await asyncio.sleep(backoff)
                else:
                    self.log(f"❌ Erro definitivo ao consultar '{url}' após {max_retries} tentativas: {e}", level="error")
            except Exception as e:
                backoff = 2 ** attempt
                if attempt < max_retries:
                    self.log(f"⚠️ [Tentativa {attempt}/{max_retries}] Falha na rede ao consultar '{url}': {e}. Reconectando em {backoff}s...", level="warning")
                    await asyncio.sleep(backoff)
                else:
                    self.log(f"❌ Erro definitivo ao consultar '{url}' após {max_retries} tentativas: {e}", level="error")
        return None

    async def fetch_latest_projects(self, targets_override: Optional[List[Tuple[str, str]]] = None) -> List[Project]:
        """Busca projetos em paralelo controlado (Semaphore=2 + pausa leve) com circuit breaker anti-WAF."""
        cookie_header = session_manager.get_cookie_header()
        headers = {
            **session_manager.DEFAULT_HEADERS,
            "Cookie": cookie_header or "",
            "Referer": "https://www.99freelas.com.br/projects",
        }

        cfg = db.get_search_config() if db else {}
        targets = targets_override if targets_override is not None else self.build_target_urls(cfg)

        self._scan_waf_hits = 0
        sem = asyncio.Semaphore(2)

        async def _scan_one(label: str, url: str) -> Tuple[str, str, List[Project]]:
            if self.stop_requested or self._scan_waf_hits >= 2:
                return label, url, []
            async with sem:
                if self.stop_requested or self._scan_waf_hits >= 2:
                    return label, url, []
                html = await self._fetch_url_with_retry(url, headers=headers)
                if not html:
                    return label, url, []
                if len(targets) > 3:
                    await asyncio.sleep(0.4)
                return label, url, FreelasParser.parse_projects_page(html)

        results = await asyncio.gather(*(_scan_one(label, url) for label, url in targets))

        unique: Dict[str, Project] = {}
        sources_report: List[Dict[str, Any]] = []
        for label, url, projects in results:
            found_count = len(projects)
            for p in projects:
                if p.id not in unique:
                    unique[p.id] = p
            sources_report.append({"label": label, "url": url, "found": found_count})
            self.log(f"   🌐 [{label}] → {found_count} projetos lidos")

        if targets_override is None:
            self.last_scan_summary = {
                "sources": sources_report,
                "urls_scanned": len(sources_report),
                "total_found": len(unique),
                "waf_blocked": self._scan_waf_hits >= 2,
                "sort_order": cfg.get("sort_order", "mais-recentes"),
                "categories": cfg.get("categories", []),
                "search_queries": cfg.get("search_queries", []),
                "timestamp": datetime.now().strftime("%d/%m %H:%M:%S"),
            }
        return list(unique.values())

    def _refresh_seen_project(self, project: Project) -> bool:
        """Atualiza concorrência/orçamento de um projeto já salvo sem reprocessar triagem (Card 11.1)."""
        existing = db.get_project(project.id)
        if not existing:
            return False
        updates: Dict[str, Any] = {}
        old_count = int(existing.get("proposals_count") or 0)
        if project.proposals_count != old_count and project.proposals_count >= old_count:
            updates["proposals_count"] = project.proposals_count
        if project.budget_min is not None and existing.get("budget_min") is None:
            updates["budget_min"] = project.budget_min
        if project.budget_max is not None and existing.get("budget_max") is None:
            updates["budget_max"] = project.budget_max
        if project.published_at and not existing.get("published_at"):
            updates["published_at"] = project.published_at.isoformat()
        if project.is_exclusive and not existing.get("is_exclusive"):
            updates["is_exclusive"] = True
        if updates:
            db.update_project(project.id, updates)
            return True
        return False

    async def quick_search(self, query: str, max_pages: int = 1) -> Dict[str, Any]:
        """Executa busca instantânea sob demanda no 99Freelas por termo sem alterar filtros fixos (Card 11.2)."""
        clean_q = (query or "").strip()
        if not clean_q:
            return {"success": False, "error": "Informe um termo de busca.", "projects": []}

        cfg = db.get_search_config() if db else {}
        sort_order = str(cfg.get("sort_order", "mais-recentes") or "mais-recentes").strip()
        pages = max(1, min(3, int(max_pages)))
        targets: List[Tuple[str, str]] = []
        for page in range(1, pages + 1):
            params = {"q": clean_q, "order": sort_order}
            if page > 1:
                params["page"] = str(page)
            url = f"https://www.99freelas.com.br/projects?{urllib.parse.urlencode(params)}"
            targets.append((f"busca-rapida:'{clean_q}'" + (f" (pág {page})" if page > 1 else ""), url))

        self.log(f"🔎 [Busca Rápida] Pesquisando '{clean_q}' direto no 99Freelas...")
        projects = await self.fetch_latest_projects(targets_override=targets)

        new_count = 0
        approved_count = 0
        updated_count = 0
        matched_ids: List[str] = []
        for project in projects:
            matched_ids.append(project.id)
            if not db.is_project_seen(project.id):
                new_count += 1
                outcome = await self.process_project(project)
                if outcome == "approved":
                    approved_count += 1
            else:
                if self._refresh_seen_project(project):
                    updated_count += 1

        stored = [db.get_project(pid) for pid in matched_ids]
        stored_clean = [p for p in stored if p]
        self.log(
            f"✅ [Busca Rápida '{clean_q}'] {len(stored_clean)} encontrados "
            f"({new_count} novos, {approved_count} aprovados, {updated_count} atualizados)."
        )
        return {
            "success": True,
            "query": clean_q,
            "total_found": len(stored_clean),
            "new_found": new_count,
            "approved_count": approved_count,
            "updated_count": updated_count,
            "projects": stored_clean,
            "message": f"Busca '{clean_q}': {len(stored_clean)} projetos ({new_count} novos, {approved_count} aprovados).",
        }

    async def evaluate_and_record_project(
        self,
        project: Project,
        force_reprocess: bool = False,
    ) -> Tuple[str, Project, Optional[FilterResult]]:
        """Executa pré-triagem gratuita, enriquecimento pré-Gemini (Card 15.1), avaliação completa e persistência."""
        if not force_reprocess and db.is_project_seen(project.id):
            return "skipped", project, None

        self.log(f"🔎 Novo Projeto Detectado: '{project.title}' (ID: {project.id})")
        self.log(f"   👥 Concorrência: {project.proposals_count} propostas | 👤 Cliente: {project.client.name} (⭐ {project.client.rating or 'Novo'})")

        extra_details: Dict[str, Any] = {}
        enriched_ok = False

        # 0. Pré-triagem gratuita ANTES de baixar página de detalhes ou consultar Gemini (Card 15.1)
        early_reject = self.project_filter.pre_screen(project)
        if early_reject is not None:
            eval_result = early_reject
        else:
            # 0.5 Enriquecimento da página completa ANTES da avaliação Gemini (não bloqueia event loop - Card 16.5)
            try:
                cookie_hdr = session_manager.get_cookie_header() or ""
                enriched_proj, extra_details = await asyncio.to_thread(
                    FreelasParser.fetch_and_enrich_project, project, cookie_hdr
                )
                if extra_details:
                    project = enriched_proj
                    enriched_ok = True
            except Exception:
                extra_details = {}

            # 1. Filtro Sniper completo (+ Gemini com descrição e metadados completos)
            eval_result = await asyncio.to_thread(self.project_filter.evaluate, project)
            if eval_result.ai_error:
                self.log(f"   ⚠️ Aviso Gemini IA: {eval_result.ai_error}", level="warning")

        # 2. Persistência rica do status de triagem
        status = "approved" if eval_result.accepted else "rejected"
        reasons_text = "; ".join(eval_result.reasons)
        db.record_project(
            project_id=project.id,
            url=project.url,
            title=project.title,
            budget_min=project.budget_min,
            budget_max=project.budget_max,
            proposals_count=project.proposals_count,
            client_name=project.client.name,
            score=eval_result.score,
            status=status,
            reasons=reasons_text,
            description=project.description,
            category=project.category,
            matched_tags=eval_result.matched_tags,
            warnings=eval_result.warnings,
            ai_analysis=eval_result.ai_analysis,
            skills_required=project.skills_required,
            subcategory=extra_details.get("subcategory", ""),
            experience_level=extra_details.get("experience_level", ""),
            client_last_seen=extra_details.get("client_last_seen", "") or (project.client.last_seen or ""),
            client_projects_published=project.client.projects_published,
            client_projects_awarded=project.client.projects_awarded,
            client_rating=project.client.rating,
            client_reviews_count=project.client.reviews_count,
            enriched=enriched_ok,
            published_at=project.published_at.isoformat() if project.published_at else None,
            is_exclusive=project.is_exclusive,
        )

        if not eval_result.accepted:
            self.log(f"   ❌ Descartado (Score: {eval_result.score:.1f}/100): {reasons_text}")
            return "rejected", project, eval_result

        self.log(f"   ✅ APROVADO! Score Sniper: {eval_result.score:.1f}/100")
        for r in eval_result.reasons:
            self.log(f"      • {r}")
        return "approved", project, eval_result

    async def prepare_and_dispatch_proposal(self, project: Project, eval_result: FilterResult) -> str:
        """Gera proposta com precificação IA + estilo A/B e despacha (Auto-Envio ou Fila Humana)."""
        # 3. Proteção contra duplicidade + Validação de Conexões Diárias
        if db.has_sent_proposal_for_project(project.id):
            self.log("   ℹ️ Já existe proposta enviada para este projeto. Ignorando duplicidade.")
            return "approved"

        if db.find_pending_proposal_for_project(project.id):
            self.log("   ℹ️ Já existe proposta pendente na fila para este projeto. Ignorando duplicidade.")
            return "approved"

        quota_available = db.can_send_proposal_today()
        if not quota_available:
            self.log(
                "   ⚠️ Limite diário de conexões atingido! Gerando rascunho na Fila de Aprovação para enviar amanhã (auto-envio pausado hoje)."
            )

        # 4. Precificação Inteligente (IA + Estratégia) e Estilo A/B (Card 15.6)
        pricing = self.pricing_calc.calculate(project, ai_analysis=eval_result.ai_analysis)
        tech_angle = (eval_result.ai_analysis or {}).get("technical_angle", "")
        chosen_style = "equilibrada"
        try:
            from bot_99freelas.dashboard.analytics import analytics_service
            chosen_style = analytics_service.recommend_proposal_style()
        except Exception:
            chosen_style = "equilibrada"

        proposal = await asyncio.to_thread(
            self.proposal_gen.generate,
            project,
            pricing,
            None,
            None,
            chosen_style,
            tech_angle,
        )

        prop_id = db.record_proposal(
            project_id=project.id,
            price=proposal.price,
            delivery_days=proposal.delivery_days,
            proposal_text=proposal.text,
            status="pending_approval",
            style=chosen_style,
            pricing_strategy=pricing.strategy,
            pricing_rationale=pricing.pricing_rationale,
        )

        self.log(
            f"   💰 Preço Estratégico: R$ {proposal.price:.2f} "
            f"(Prazo: {proposal.delivery_days} dias | Estilo: {chosen_style})"
        )

        # 5. Despacho 100% Autônomo se Auto-Envio estiver ativo, cota disponível, Score >= mínimo E Trava de Qualidade IA OK (Card 13.1 & 16.5)
        from bot_99freelas.proposals.generator import is_proposal_text_complete
        auto_cfg = db.get_auto_submit_config()
        auto_enabled = bool(auto_cfg["enabled"])
        auto_min_score = float(auto_cfg["min_score"])
        auto_quality_ok = (
            bool(proposal.used_gemini)
            and bool(eval_result.ai_analysis)
            and is_proposal_text_complete(proposal.text, min_chars=120)
        )
        if auto_enabled and eval_result.score >= auto_min_score and not quota_available:
            self.log(
                f"   ⏸️ [COTA DIÁRIA] Proposta #{prop_id} mantida na fila de aprovação até a virada de cota.",
                level="warning",
            )
        elif auto_enabled and eval_result.score >= auto_min_score and not auto_quality_ok:
            self.log(
                f"   🛡️ [TRAVA DE QUALIDADE] Auto-envio bloqueado para proposta #{prop_id} "
                f"(used_gemini={proposal.used_gemini}, texto_completo={is_proposal_text_complete(proposal.text, min_chars=120)}) "
                f"— enviada para revisão manual no Telegram.",
                level="warning",
            )
        elif auto_enabled and eval_result.score >= auto_min_score and auto_quality_ok:
            self.log(
                f"   ⚡ [AUTO-ENVIO ≥ {auto_min_score:.0f}%] Score {eval_result.score:.1f}/100 — "
                f"Enviando proposta #{prop_id} diretamente no 99Freelas..."
            )
            ok_auto, auto_msg = await asyncio.to_thread(
                db.approve_proposal, prop_id, None, None, True, True
            )
            if ok_auto:
                self.log(f"   🚀 SUCESSO! {auto_msg}")
                try:
                    await telegram_notifier.send_auto_submitted_confirmation(
                        project,
                        proposal,
                        prop_id=prop_id,
                        score=eval_result.score,
                        simulated=settings.PROPOSAL_DRY_RUN,
                        min_score=auto_min_score,
                    )
                except Exception as e:
                    self.log(f"   ⚠️ Aviso confirmação Telegram: {e}", level="warning")
                return "approved"
            else:
                self.log(
                    f"   ⚠️ Auto-envio falhou ({auto_msg}). Mantida na fila para revisão manual.",
                    level="warning",
                )

        # 6. Notificação Interativa via Telegram com Botões Inline (Score < mínimo ou fallback)
        try:
            await telegram_notifier.send_proposal_alert(
                project,
                proposal,
                prop_id=prop_id,
                score=eval_result.score,
            )
        except Exception as e:
            self.log(f"   ⚠️ Aviso Telegram: {e}", level="warning")

        # 7. Notificação via WhatsApp Copilot para Aprovação Humana (Card 6.4)
        try:
            from bot_99freelas.notifier.whatsapp import whatsapp_service
            whatsapp_service.send_proposal_alert(project, proposal, prop_id, score=eval_result.score)
        except Exception as e:
            self.log(f"   ⚠️ Aviso WhatsApp: {e}", level="warning")

        return "approved"

    async def process_project(self, project: Project, force_reprocess: bool = False) -> str:
        """Executa a triagem completa, precificação e envio/notificação. Retorna status ('approved'|'rejected'|'skipped')."""
        outcome, enriched_project, eval_result = await self.evaluate_and_record_project(
            project,
            force_reprocess=force_reprocess,
        )
        if outcome != "approved" or eval_result is None:
            return outcome
        return await self.prepare_and_dispatch_proposal(enriched_project, eval_result)

    async def run_single_scan(self, cycle_label: str = "Manual", from_loop: bool = False) -> Dict[str, Any]:
        """Executa uma varredura completa priorizando projetos de maior score antes de consumir cota (Card 15.5 & 16.5)."""
        self.log(f"📡 [{cycle_label}] Varrendo oportunidades no 99Freelas...")
        projects = await self.fetch_latest_projects()
        self.log(f"📋 {len(projects)} projetos únicos encontrados nesta varredura.")

        new_count = 0
        approved_count = 0
        rejected_count = 0
        refreshed_count = 0
        approved_candidates: List[Tuple[Project, FilterResult]] = []

        # Fase A: Avalia e persiste todos os projetos novos antes de alocar conexões
        for project in projects:
            if self.stop_requested:
                break
            if not db.is_project_seen(project.id):
                new_count += 1
                outcome, enriched_proj, eval_result = await self.evaluate_and_record_project(project)
                if outcome == "approved" and eval_result is not None:
                    approved_count += 1
                    approved_candidates.append((enriched_proj, eval_result))
                elif outcome == "rejected":
                    rejected_count += 1
            else:
                if self._refresh_seen_project(project):
                    refreshed_count += 1

        # Fase B: Ordena aprovados por maior score (e menor concorrência) antes de gerar/despachar propostas (Card 15.5)
        if len(approved_candidates) > 1:
            approved_candidates.sort(
                key=lambda item: (
                    float(item[1].score),
                    1 if self.project_filter._is_client_recently_online(item[0].client.last_seen) else 0,
                    -int(item[0].proposals_count or 0),
                ),
                reverse=True,
            )
            top_score = approved_candidates[0][1].score
            self.log(
                f"🏆 Priorizando {len(approved_candidates)} projeto(s) aprovado(s) por score "
                f"(topo: {top_score:.1f}/100) antes de alocar cota diária."
            )

        for enriched_proj, eval_result in approved_candidates:
            if self.stop_requested:
                break
            await self.prepare_and_dispatch_proposal(enriched_proj, eval_result)

        if new_count == 0:
            if refreshed_count > 0:
                self.log(f"🔄 Nenhum projeto novo; concorrência atualizada em {refreshed_count} projeto(s) do feed.")
            else:
                self.log("😴 Nenhum projeto novo desde a última checagem.")
        else:
            self.log(f"📊 Resumo [{cycle_label}]: {new_count} novos ({approved_count} aprovados, {rejected_count} descartados).")

        summary = {
            **self.last_scan_summary,
            "cycle_label": cycle_label,
            "total_found": len(projects),
            "new_found": new_count,
            "approved_count": approved_count,
            "rejected_count": rejected_count,
            "timestamp": datetime.now().strftime("%d/%m %H:%M:%S"),
        }
        self.last_scan_summary = summary

        try:
            from bot_99freelas.crawler.controller import monitor_controller
            monitor_controller.record_scan_event(summary=summary, from_loop=from_loop)
        except Exception:
            pass

        if new_count > 0:
            try:
                telegram_notifier.send_scan_activity_alert(summary)
            except Exception as e:
                self.log(f"⚠️ Aviso alerta Telegram: {e}", level="warning")

        # Sincronização contínua da caixa de mensagens real do 99Freelas (Card 10.1)
        if not summary.get("waf_blocked"):
            try:
                from bot_99freelas.chat.monitor import chat_monitor
                from bot_99freelas.crawler.controller import monitor_controller
                chat_res = await chat_monitor.sync_and_notify()
                monitor_controller.record_chat_sync_event()
                new_msgs = chat_res.get("new_client_messages", 0)
                if new_msgs > 0:
                    self.log(f"💬 {new_msgs} nova(s) mensagem(ns) de cliente detectada(s) no chat do 99Freelas!")
            except Exception as e:
                self.log(f"⚠️ Aviso monitoramento de chat: {e}", level="warning")

        return summary

    async def run_loop(self, single_run: bool = False) -> None:
        """Inicia o ciclo contínuo de monitoramento resiliente 24h."""
        self.log("=" * 65)
        self.log(" 🤖 MONITOR 24H RESILIENTE DO 99FREELAS EM EXECUÇÃO")
        self.log(f" ⏱️ Varredura de Projetos: a cada {self.check_interval_seconds}s | 💬 Chat ao Vivo: a cada {self.chat_interval_seconds}s")
        self.log(f" 🔌 Conexões Usadas Hoje: {db.get_today_connections_used()} / {db.get_max_connections_per_day()}")
        self.log("=" * 65)

        cycle = 1
        while not self.stop_requested:
            try:
                # Validação periódica real de saúde da sessão (Card 5.3 & Card 7.3)
                if cycle % 5 == 1:
                    health = session_manager.verify_session_health(
                        live_check=settings.SESSION_LIVE_CHECK_ENABLED
                    )
                    if health.get("waf_blocked"):
                        self.log(f"🛡️ Aviso de WAF/Cloudflare: {health['message']}", level="warning")
                    elif not health["valid"]:
                        self.log(f"⚠️ Alerta de Sessão: {health['message']}", level="warning")
                        now_alert = time.time()
                        if now_alert - self._last_session_alert_ts >= 1800:
                            self._last_session_alert_ts = now_alert
                            from bot_99freelas.notifier.telegram import _esc
                            tg_alert_html = (
                                "⚠️ <b>ALERTA DE SESSÃO — BOT 99FREELAS</b>\n\n"
                                f"{_esc(health['message'])}\n\n"
                                "👉 Acesse o Painel Web para renovar os cookies do 99Freelas."
                            )
                            wa_alert_md = (
                                "⚠️ *ALERTA DE SESSÃO — BOT 99FREELAS*\n\n"
                                f"{health['message']}\n\n"
                                "👉 Acesse o Painel Web para renovar os cookies do 99Freelas."
                            )
                            try:
                                await telegram_notifier.send_message(tg_alert_html)
                            except Exception:
                                pass
                            try:
                                from bot_99freelas.notifier.whatsapp import whatsapp_service
                                whatsapp_service.send_message(wa_alert_md)
                            except Exception:
                                pass

                try:
                    from bot_99freelas.crawler.controller import monitor_controller
                    scan_lock = monitor_controller._scan_lock
                except Exception:
                    scan_lock = None

                if scan_lock is not None:
                    acquired = await asyncio.to_thread(scan_lock.acquire, True, 30)
                    if acquired:
                        try:
                            scan_summary = await self.run_single_scan(cycle_label=f"Ciclo #{cycle}", from_loop=True)
                        finally:
                            scan_lock.release()
                    else:
                        self.log("⏳ Varredura manual já em andamento; aguardando próximo ciclo.", level="info")
                        scan_summary = {}
                else:
                    scan_summary = await self.run_single_scan(cycle_label=f"Ciclo #{cycle}", from_loop=True)

                # Acompanhamento periódico de status das propostas enviadas em /my-proposals (Card 10.4)
                if cycle % 5 == 1 and not scan_summary.get("waf_blocked"):
                    try:
                        from bot_99freelas.crawler.proposals_tracker import my_proposals_tracker
                        tr_res = my_proposals_tracker.sync_and_notify()
                        if tr_res.get("changes"):
                            self.log(f"📈 {len(tr_res['changes'])} atualização(ões) de status detectada(s) em /my-proposals!")
                    except Exception as e:
                        self.log(f"⚠️ Aviso rastreador /my-proposals: {e}", level="warning")

                # Radar proativo de Follow-up 18h-24h no Telegram (Card 13.4)
                now_ts = time.time()
                if not scan_summary.get("waf_blocked") and (now_ts - self.last_followup_check >= 7200):
                    self.last_followup_check = now_ts
                    try:
                        from bot_99freelas.chat.monitor import chat_monitor
                        fu_res = chat_monitor.dispatch_proactive_followup_alerts(max_per_run=1, max_per_day=3)
                        if fu_res.get("sent_count", 0) > 0:
                            self.log(f"🔁 {fu_res['sent_count']} alerta(s) proativo(s) de follow-up enviado(s) no Telegram!")
                    except Exception as e:
                        self.log(f"⚠️ Aviso radar proativo de follow-up: {e}", level="warning")

                # Disparo periódico de relatório de 1 hora no WhatsApp e Telegram (Card 6.6 & Card 9.2)
                if now_ts - self.last_hourly_report >= 3600:
                    self.last_hourly_report = now_ts
                    try:
                        from bot_99freelas.notifier.whatsapp import whatsapp_service
                        self.log("⏱️ Disparando relatório periódico de 1 hora para o WhatsApp...")
                        whatsapp_service.send_hourly_report()
                    except Exception as e:
                        self.log(f"⚠️ Aviso no relatório horário WhatsApp: {e}", level="warning")
                    try:
                        if telegram_notifier.enabled:
                            self.log("⏱️ Disparando relatório periódico de 1 hora para o Telegram...")
                            telegram_notifier.send_hourly_report()
                    except Exception as e:
                        self.log(f"⚠️ Aviso no relatório horário Telegram: {e}", level="warning")

            except Exception as e:
                scan_summary = {}
                self.log(f"❌ Erro recuperável durante ciclo de varredura: {e}", level="error")

            if single_run or self.stop_requested:
                break

            cycle += 1
            if scan_summary.get("waf_blocked"):
                self._waf_block_streak += 1
                wait_seconds = min(900, 300 * self._waf_block_streak)
                self.log(
                    f"🛡️ Cloudflare/WAF (HTTP 403) detectado — entrando em cooldown de {wait_seconds // 60} min para liberar o IP.",
                    level="warning",
                )
            else:
                self._waf_block_streak = 0
                wait_seconds = self.check_interval_seconds
                self.log(
                    f"⏳ Aguardando {wait_seconds}s para a próxima varredura "
                    f"(💬 chat ao vivo checado a cada {self.chat_interval_seconds}s)..."
                )

            # Sono fracionado com polling leve de chat ao vivo entre ciclos de busca
            last_chat_tick = time.time()
            for _ in range(wait_seconds):
                if self.stop_requested:
                    break
                await asyncio.sleep(1)
                if self.stop_requested or scan_summary.get("waf_blocked"):
                    continue
                if (time.time() - last_chat_tick) >= self.chat_interval_seconds:
                    last_chat_tick = time.time()
                    try:
                        from bot_99freelas.chat.monitor import chat_monitor
                        from bot_99freelas.crawler.controller import monitor_controller
                        chat_res = await chat_monitor.sync_and_notify()
                        monitor_controller.record_chat_sync_event()
                        new_msgs = chat_res.get("new_client_messages", 0)
                        if new_msgs > 0:
                            self.log(f"💬 [Chat ao Vivo] {new_msgs} nova(s) mensagem(ns) de cliente detectada(s)!")
                    except Exception as e:
                        self.log(f"⚠️ Aviso chat ao vivo: {e}", level="warning")

        self.log("🛑 Ciclo de monitoramento finalizado.")
