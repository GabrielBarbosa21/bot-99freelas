"""Filtro de relevância semântica e descarte cirúrgico para preservação de conexões (Filtro Sniper)."""

import re
import logging
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

from bot_99freelas.models.project import Project, is_client_recently_online
from bot_99freelas.config import settings
from bot_99freelas.storage.db import db

logger = logging.getLogger("ProjectFilter")


class FilterResult(BaseModel):
    """Resultado da avaliação de relevância de um projeto."""
    accepted: bool
    score: float = Field(ge=0.0, le=100.0, description="Pontuação de adequação (0-100)")
    reasons: List[str] = Field(default_factory=list, description="Motivos de aprovação ou descarte")
    warnings: List[str] = Field(default_factory=list, description="Pontos de atenção")
    matched_tags: List[str] = Field(default_factory=list, description="Stacks/tags positivas detectadas")
    ai_analysis: Optional[Dict[str, Any]] = Field(default=None, description="Análise estruturada retornada pelo Gemini")
    ai_error: Optional[str] = Field(default=None, description="Erro da IA Gemini caso tenha falhado")


class ProjectFilter:
    """Motor de filtragem, calibração Sniper e ranqueamento de projetos."""

    # Palavras-chave indicativas de spam, golpes ou demandas inviáveis/irregulares
    SPAM_PATTERNS = [
        r"trabalhe em casa digitando",
        r"ganhe dinheiro assistindo",
        r"pirâmide",
        r"deposite para começar",
        r"chamar no whatsapp antes",
        r"contato direto por telegram",
        r"envie comprovante para liberar",
        r"trabalho fácil sem experiência ganhando \d+",
        r"tira(?:r)? conta google",
        r"desbloqueio.{0,20}conta google",
        r"\bfrp\b",
        r"inje[çc][ãa]o na mem[óo]ria",
        r"\b(?:aimbot|wallhack|game cheat)\b",
        r"clonar whatsapp",
        r"invadir conta",
    ]

    # Palavras-chave de escopo abusivo vs orçamento baixo ("clone de uber por 50 reais")
    EXPENSIVE_SCOPE_KEYWORDS = [
        "uber", "ifood", "airbnb", "netflix", "rede social", 
        "marketplace", "shopee", "mercado livre", "clone",
        "aplicativo estilo", "sistema erp", "saas completo"
    ]

    # Categorias explicitamente fora de desenvolvimento de software/automação
    OUT_OF_SCOPE_CATEGORIES = {
        "design & criação",
        "fotografia & audiovisual",
        "vendas & marketing",
        "administração & contabilidade",
        "suporte administrativo",
        "advogados & leis",
        "educação & consultoria",
        "escrita",
        "tradução",
    }

    # Descarte automático e silencioso de categorias fora de escopo (design puro, redação, vídeo, atendimento humano, etc.)
    OUT_OF_SCOPE_PATTERNS = [
        r"\b(?:design de logo|logotipo|identidade visual|flyer|banners? para redes sociais|cart[ãa]o de visita|design de interiores)\b",
        r"\b(?:edi[çc][ãa]o de v[íi]deos?|editor(?:\(a\))? de v[íi]deos?|editor pro|editor de reels|editar \d+ reels|after effects|premiere|capcut)\b",
        r"\b(?:videoclipe|v[íi]deo clipe|v[íi]deos? animados?|depoimento ugc|v[íi]deo ugc|motion design|cria[çc][ãa]o de v[íi]deo)\b",
        r"\b(?:locu[çc][ãa]o|locutor|grava[çc][ãa]o de voz|narra[çc][ãa]o|narrador|dublagem)\b",
        r"\b(?:roteiro (?:para|de) (?:v[íi]deo|anima[çc][ãa]o)|traduzir texto|tradu[çc][ãa]o de ingl[êe]s|reda[çc][ãa]o de artigos|redator de artigos|artigos para blog|reda[çc][ãa]o seo|legendas? para (?:instagram|redes sociais))\b",
        r"\b(?:gest(?:or|[ãa]o) de tr[áa]fego|tr[áa]fego pago|meta ads|google ads|sdr\b|prospec[çc][ãa]o ativa)\b",
        r"\b(?:assistente virtual|atendimento (?:remoto )?ao cliente|atendimento (?:na )?shopee)\b",
        r"\b(?:advogad[oa]|execu[çc][õo]es judiciais|regulariza[çc][ãa]o de cnpj|topografia de terreno|maquiagem|fotografia de produto|manicure|pinturas? em geral)\b",
    ]

    # Indícios técnicos concretos de desenvolvimento/código (exclui menção isolada a 'IA' em vídeos/artes)
    CODE_DEV_PATTERNS = [
        r"\b(?:python|py|automação|automacao|automatizar|automation|bot|bots|chatbot|scraping|scraper|crawler|selenium|playwright)\b",
        r"\b(?:api|apis|rest|fastapi|flask|django|webhook|endpoint|software|sistema web|aplicativo|app mobile|mvp)\b",
        r"\b(?:desenvolvedor|programador|fullstack|full-stack|backend|back-end|frontend|front-end|react|react native|expo|next\.?js|node\.?js|typescript|javascript|java|spring boot|n8n|supabase|postgresql|mysql|banco de dados)\b",
        r"\b(?:qa|quality assurance|pytest|bug report|relat[óo]rio de bugs|testes? de software|testes? automatizados?|testes? funcionais|testes? de qa|homologa[çc][ãa]o de sistema)\b",
    ]

    # Stacks-alvo de altíssima afinidade (Python, Automação, APIs, Web Scraping, IA, Bots, QA/UX, Mobile, Java)
    TARGET_STACK_PATTERNS = [
        (r"\b(?:python|py)\b", "Python"),
        (r"\b(?:automação|automacao|automatizar|automation)\b", "Automação"),
        (r"\b(?:bot|bots|chatbot|telegram bot|whatsapp bot|whatsapp|telegram)\b", "Bots"),
        (r"\b(?:scraping|scraper|crawler|raspar|extrair dados|selenium|playwright)\b", "Web Scraping"),
        (r"\b(?:api|apis|rest|fastapi|flask|django|webhook|endpoint)\b", "APIs & Backend"),
        (r"\b(?:ia|inteligência artificial|inteligencia artificial|llm|chatgpt|openai|gemini|yolo)\b", "Inteligência Artificial"),
        (r"\b(?:script|scripts|planilha|excel|pandas|csv)\b", "Scripts & Dados"),
        (r"\b(?:javascript|typescript|node|react|fullstack)\b", "Desenvolvimento Web"),
        (r"\b(?:qa|quality assurance|testes? de software|testes? automatizados?|testes? funcionais|testes? de qa|usabilidade|bug report|relat[óo]rio de bugs|pytest)\b", "QA & Testes"),
        (r"\b(?:react native|expo|app mobile|aplicativo m[óo]vel|android|ios)\b", "Mobile"),
        (r"\b(?:java|spring boot|spring)\b", "Java"),
    ]

    # Termos indicativos de entrega ágil (1 a 3 dias) para conquista rápida de avaliações 5 estrelas
    FAST_DELIVERY_PATTERNS = [
        r"\b(?:urgente|rápido|rapido|pequeno ajuste|ajuste simples|correção rápida|correcao rapida)\b",
        r"\b(?:script simples|1 dia|2 dias|3 dias|poucas horas|hoje mesmo|pequena alteração)\b",
    ]

    def __init__(
        self,
        min_budget: Optional[float] = None,
        max_proposals: int = 15,
        min_client_hiring_rate: float = 20.0,
    ):
        self.min_budget = min_budget if min_budget is not None else settings.MIN_BUDGET
        self.max_proposals = max_proposals
        self.min_client_hiring_rate = min_client_hiring_rate

    def _detect_matched_tags(self, text_to_check: str, active_targets: List[str]) -> List[str]:
        """Detecta stacks padrão e palavras-chave alvo presentes no projeto."""
        matched_stacks: List[str] = []
        for pat, stack_name in self.TARGET_STACK_PATTERNS:
            if re.search(pat, text_to_check):
                matched_stacks.append(stack_name)

        for custom_kw in active_targets:
            kw_clean = (custom_kw or "").strip().lower()
            if not kw_clean:
                continue
            # Usa fronteira de palavra inteira para evitar falsos positivos (ex: "ia" em "cria"/"memória"/"diário")
            if re.search(rf"(?<!\w){re.escape(kw_clean)}(?!\w)", text_to_check):
                label = kw_clean.capitalize()
                if label not in matched_stacks:
                    matched_stacks.append(label)
        return matched_stacks

    @staticmethod
    def _is_client_recently_online(last_seen: Optional[str]) -> bool:
        """Detecta se o cliente visualizou o projeto recentemente (agora, minutos, hoje ou até 2h)."""
        return is_client_recently_online(last_seen)

    def pre_screen(self, project: Project, force_ai: bool = False) -> Optional[FilterResult]:
        """Pré-triagem rápida e gratuita (sem rede nem Gemini) antes do enriquecimento da página (Card 15.1)."""
        text_to_check = f"{project.title} {project.description}".lower()
        cfg = db.get_search_config() if db else {}
        active_blacklist = cfg.get("blacklist_keywords", [])
        active_targets = cfg.get("target_keywords", [])
        max_prop_limit = cfg.get("max_proposals", self.max_proposals)
        min_budget_limit = cfg.get("min_budget", self.min_budget)
        skip_exclusive = bool(cfg.get("skip_exclusive_projects", False))
        matched_stacks = self._detect_matched_tags(text_to_check, active_targets)

        for bad_kw in active_blacklist:
            if bad_kw and bad_kw.lower() in text_to_check:
                return FilterResult(
                    accepted=False,
                    score=0.0,
                    reasons=[f"Descartado por palavra-chave na blacklist: '{bad_kw}'."],
                    matched_tags=matched_stacks,
                )

        for pattern in self.SPAM_PATTERNS:
            if re.search(pattern, text_to_check):
                return FilterResult(
                    accepted=False,
                    score=0.0,
                    reasons=[f"Descartado por suspeita de spam/golpe: padrão '{pattern}' detectado."],
                    matched_tags=matched_stacks,
                )

        if project.is_exclusive and skip_exclusive and not force_ai:
            return FilterResult(
                accepted=False,
                score=15.0,
                reasons=["Descartado: Projeto exclusivo para assinantes Pro/Plus (skip_exclusive_projects ativo)."],
                warnings=["🔒 Projeto exclusivo Pro/Plus."],
                matched_tags=matched_stacks,
            )

        has_dev_indication = any(re.search(pat, text_to_check) for pat in self.CODE_DEV_PATTERNS)
        cat_low = (project.category or "").strip().lower()
        if not has_dev_indication:
            if cat_low in self.OUT_OF_SCOPE_CATEGORIES:
                return FilterResult(
                    accepted=False,
                    score=0.0,
                    reasons=[f"Descartado: Categoria fora do escopo de desenvolvimento ({project.category})."],
                    matched_tags=matched_stacks,
                )
            for pat in self.OUT_OF_SCOPE_PATTERNS:
                if re.search(pat, text_to_check):
                    return FilterResult(
                        accepted=False,
                        score=0.0,
                        reasons=["Descartado: Demanda fora do escopo de desenvolvimento de software/automação."],
                        matched_tags=matched_stacks,
                    )

        if project.proposals_count > max_prop_limit and not force_ai:
            return FilterResult(
                accepted=False,
                score=10.0,
                reasons=[f"Muitas propostas ({project.proposals_count} > {max_prop_limit}). Desperdício de conexão para perfil inicial."],
                matched_tags=matched_stacks,
            )

        budget = project.budget_average
        if budget is not None and not force_ai:
            if budget < min_budget_limit:
                return FilterResult(
                    accepted=False,
                    score=20.0,
                    reasons=[f"Orçamento médio (R$ {budget:.2f}) abaixo do piso mínimo configurado (R$ {min_budget_limit:.2f})."],
                    matched_tags=matched_stacks,
                )
            for complex_kw in self.EXPENSIVE_SCOPE_KEYWORDS:
                if complex_kw in text_to_check and budget < 400.0:
                    return FilterResult(
                        accepted=False,
                        score=15.0,
                        reasons=[f"Escopo complexo ('{complex_kw}') incompatível com orçamento irrealista de R$ {budget:.2f}."],
                        matched_tags=matched_stacks,
                    )
        return None

    def evaluate(self, project: Project, force_ai: bool = False, use_ai: bool = True) -> FilterResult:
        reasons: List[str] = []
        warnings: List[str] = []
        text_to_check = f"{project.title} {project.description} {' '.join(project.skills_required)}".lower()

        # Configurações dinâmicas de busca (Card 6.3 & Card 15.4)
        cfg = db.get_search_config() if db else {}
        active_targets = cfg.get("target_keywords", [])
        max_prop_limit = cfg.get("max_proposals", self.max_proposals)
        matched_stacks = self._detect_matched_tags(text_to_check, active_targets)

        # 0-4. Pré-triagem rápida (Blacklist, Spam, Exclusivo Pro, Fora de Escopo, Concorrência, Piso Orçamento)
        early_reject = self.pre_screen(project, force_ai=force_ai)
        if early_reject is not None:
            return early_reject

        score = 65.0  # Base inicial equilibrada

        if project.is_exclusive:
            warnings.append("🔒 Projeto exclusivo Pro/Plus (verifique elegibilidade da sua conta).")

        # 3. Concorrência
        if project.proposals_count > max_prop_limit and force_ai:
            warnings.append(f"Concorrência alta ({project.proposals_count} > {max_prop_limit}).")
            score -= 20.0
        elif project.proposals_count <= 5:
            score += 15.0
            reasons.append("Poucas propostas concorrentes (vantagem de primeiro contato).")

        # 4. Análise de Orçamento
        budget = project.budget_average
        if budget is not None:
            if budget >= 500.0:
                score += 10.0
                reasons.append(f"Orçamento atrativo: R$ {budget:.2f}.")
        else:
            warnings.append("Orçamento não especificado ou a combinar.")

        # 5. Histórico e Reputação do Cliente (Card 14.1)
        client = project.client
        if client.projects_published >= 3:
            if client.hiring_rate < self.min_client_hiring_rate:
                if not force_ai:
                    return FilterResult(
                        accepted=False,
                        score=25.0,
                        reasons=[f"Cliente publica muito mas raramente contrata (taxa: {client.hiring_rate}% < {self.min_client_hiring_rate}%)."],
                        warnings=[f"⚠️ Baixa contratação: {client.projects_awarded}/{client.projects_published} projetos pagos ({client.hiring_rate}%)."],
                        matched_tags=matched_stacks,
                    )
                warnings.append(
                    f"⚠️ Cliente publica muito com baixa contratação ({client.projects_awarded}/{client.projects_published} pagos — {client.hiring_rate}%)."
                )
                score -= 20.0
            elif client.hiring_rate >= 60.0:
                score += 15.0
                reasons.append(
                    f"💎 Bom pagador comprovado ({client.projects_awarded}/{client.projects_published} pagos — taxa {client.hiring_rate}%): +15 pts."
                )
            elif client.hiring_rate >= self.min_client_hiring_rate:
                score += 10.0
                reasons.append(f"Cliente confiável com histórico comprovado (taxa contratação: {client.hiring_rate}%).")
        elif client.projects_published == 2 and client.projects_awarded == 0:
            warnings.append("🟡 Cliente publicou 2 projetos e ainda não contratou (0% contratação).")
            score -= 10.0
        elif client.projects_published >= 1 and client.projects_awarded >= 1:
            score += 5.0
            reasons.append(f"✅ Cliente já contratou na plataforma ({client.projects_awarded}/{client.projects_published} pagos).")
        elif client.projects_published == 0 or client.projects_published == 1:
            warnings.append("Cliente novo na plataforma (primeiro ou segundo projeto).")

        if client.rating is not None:
            if client.rating < 3.5 and client.reviews_count >= 2:
                warnings.append(f"Avaliação média do cliente baixa ({client.rating:.1f}/5.0).")
                score -= 15.0
            elif client.rating >= 4.7 and (client.projects_awarded >= 1 or client.reviews_count >= 2):
                score += 5.0
                reasons.append(f"⭐ Cliente bem avaliado ({client.rating:.1f}/5.0): +5 pts.")

        # 5.5 Bônus Sniper para cliente online / ativo recentemente (Card 14.1 & 15.4)
        if self._is_client_recently_online(client.last_seen):
            score += 10.0
            reasons.append(f"🟢 Cliente ativo recentemente ({client.last_seen}): +10 pts de prioridade.")

        # 6. Clareza da Descrição
        if len(project.description.strip()) < 40:
            warnings.append("Descrição muito vaga ou incompleta.")
            score -= 10.0

        # 🎯 7. Bônus Sniper para Stacks-Alvo de Desenvolvimento e Automação
        if matched_stacks:
            # Bônus calibrado: 1 stack = +15, 2+ stacks = +25 pts
            affinity_bonus = 25.0 if len(matched_stacks) >= 2 else 15.0
            score += affinity_bonus
            reasons.append(f"🎯 Stack Sniper ({', '.join(matched_stacks)}): bônus de +{affinity_bonus:.0f} pts.")

        # ⚡ 8. Ponderação de Viabilidade de Entrega Ágil (Quick Win para 5 estrelas)
        for fast_pat in self.FAST_DELIVERY_PATTERNS:
            if re.search(fast_pat, text_to_check):
                score += 10.0
                reasons.append("⚡ Oportunidade de entrega ágil / Quick Win (+10 pts).")
                break

        # 🔥 8.5 Bônus Sniper por Frescor (Recém-publicado no 99Freelas - Card 10.5)
        if project.published_at is not None:
            from datetime import datetime as _dt
            try:
                now_dt = _dt.now(project.published_at.tzinfo) if project.published_at.tzinfo else _dt.now()
                age_min = (now_dt - project.published_at).total_seconds() / 60.0
                if 0 <= age_min <= 30:
                    score += 15.0
                    reasons.append(f"🔥 Recém-publicado (há {int(age_min)} min): bônus Sniper de +15 pts!")
                elif 30 < age_min <= 90:
                    score += 8.0
                    reasons.append(f"⚡ Publicado há pouco (há {int(age_min)} min): bônus de +8 pts.")
            except Exception:
                pass

        # Normalização do Score (0 - 100)
        final_score = max(0.0, min(100.0, score))
        accepted = final_score >= 50.0
        ai_analysis: Optional[Dict[str, Any]] = None
        ai_error: Optional[str] = None

        # 🤖 9. Refinamento e Validação Crítica com IA Gemini (se configurado e habilitado)
        if use_ai:
            try:
                from bot_99freelas.intelligence.gemini import gemini_service
                if gemini_service.is_configured() and (force_ai or final_score >= 35.0):
                    ai_eval = gemini_service.evaluate_project(project)
                    if ai_eval and isinstance(ai_eval, dict):
                        ai_analysis = ai_eval
                        ai_score = float(ai_eval.get("score", final_score))
                        ai_reason = ai_eval.get("reason", "")
                        ai_accepted = bool(ai_eval.get("accepted", accepted))

                        # Calibra com a IA
                        final_score = round((final_score * 0.4) + (ai_score * 0.6), 1)
                        accepted = ai_accepted and (final_score >= 50.0)

                        if ai_reason:
                            if accepted:
                                reasons.append(f"🤖 IA Gemini ({ai_score:.0f} pts): {ai_reason}")
                            else:
                                warnings.append(f"🤖 IA Gemini rejeitou: {ai_reason}")
                                reasons.append(f"🤖 IA Gemini ({ai_score:.0f} pts): {ai_reason}")

                        tech_angle = ai_eval.get("technical_angle")
                        if tech_angle:
                            reasons.append(f"💡 Ângulo IA sugerido: {tech_angle}")
                    elif gemini_service.last_error:
                        ai_error = gemini_service.last_error
                        logger.warning(f"Gemini não retornou avaliação para '{project.title}': {ai_error}")
                        if final_score > 84.0:
                            final_score = 84.0
                        warnings.append("⚠️ IA Gemini indisponível nesta triagem (score limitado a 84 por segurança).")
            except Exception as e:
                ai_error = str(e)
                logger.warning(f"Falha ao avaliar projeto '{project.title}' com Gemini: {e}")
                if final_score > 84.0:
                    final_score = 84.0
                warnings.append("⚠️ Erro ao consultar IA Gemini (score limitado a 84 por segurança).")

        if accepted and final_score >= 90.0:
            reasons.append("🔥 Prioridade Máxima Sniper: Score 90+!")
        elif accepted and not reasons:
            reasons.append("Projeto alinhado com critérios de viabilidade e escopo.")

        return FilterResult(
            accepted=accepted,
            score=final_score,
            reasons=reasons,
            warnings=warnings,
            matched_tags=matched_stacks,
            ai_analysis=ai_analysis,
            ai_error=ai_error,
        )

