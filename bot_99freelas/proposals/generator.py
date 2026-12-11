"""Gerador de propostas persuasivas, contextualizadas e humanizadas (sales-automator)."""

import re
from typing import Optional
from pydantic import BaseModel, Field

from bot_99freelas.models.project import Project
from bot_99freelas.pricing.calculator import PricingEstimate, PricingCalculator
from bot_99freelas.intelligence.context import ContextAnalyzer, ProjectContext


def strip_markdown_for_99freelas(text: str) -> str:
    """Remove marcações Markdown (**, ###, __, ```) pois o 99Freelas exibe texto puro."""
    if not text:
        return ""
    clean = text.replace("\r\n", "\n")
    # Remove cercas de código ```
    clean = re.sub(r"```[a-zA-Z0-9_-]*\n?", "", clean)
    clean = clean.replace("```", "")
    # Remove cabeçalhos ### Título -> Título
    clean = re.sub(r"(?m)^\s{0,3}#{1,6}\s+", "", clean)
    # Remove **negrito** e __negrito__
    clean = re.sub(r"\*\*(.+?)\*\*", r"\1", clean)
    clean = re.sub(r"__(.+?)__", r"\1", clean)
    # Converte bullets '* item' no início da linha para '- item'
    clean = re.sub(r"(?m)^\s*\*\s+", "- ", clean)
    # Remove crases simples `codigo`
    clean = re.sub(r"`([^`]+)`", r"\1", clean)
    # Normaliza excesso de linhas em branco
    clean = re.sub(r"\n{3,}", "\n\n", clean)
    return clean.strip()


def is_proposal_text_complete(text: str, min_chars: int = 120) -> bool:
    """Valida se a proposta está íntegra (sem truncamento no meio da frase/palavra nem placeholders)."""
    clean = (text or "").strip()
    if len(clean) < min_chars:
        return False
    # Rejeita placeholders óbvios deixados por IA
    if re.search(r"\[(?:seu nome|nome|link|valor|prazo|portfolio|portfólio)\]", clean, re.I):
        return False
    # Verifica terminação limpa (pontuação final ou emoji/símbolo válido — nunca palavra cortada)
    last_char = clean[-1]
    if last_char in ".!?)\"'”»":
        return True
    if ord(last_char) > 127 and not last_char.isalpha():
        return True
    return False


def check_proposal_consistency(text: str, delivery_days: int) -> tuple[bool, str]:
    """Verifica se o texto da proposta contradiz o prazo oficial do formulário ou repete valor em R$."""
    clean = (text or "").strip()
    if not clean:
        return False, "texto vazio"

    # 1. Detecta divergência no prazo de entrega (ignorando menções a suporte/garantia de 7 dias)
    delivery_pattern = re.compile(
        r"(?:entreg(?:a|o|ar)|conclu(?:o|ir)|finaliz(?:o|ar)|pronto|prazo(?:\s+de)?)"
        r"[^.\n]{0,35}?\b(?:em\s+at[ée]\s+|em\s+|de\s+)(\d{1,3})\s*dia(?:s)?(?:\s+[úu]tei(?:s)?)?",
        re.IGNORECASE,
    )
    for m in delivery_pattern.finditer(clean):
        snippet = m.group(0).lower()
        if "suporte" in snippet or "garantia" in snippet:
            continue
        mentioned_days = int(m.group(1))
        if mentioned_days != int(delivery_days):
            return (
                False,
                f"prazo divergente no texto ({mentioned_days} dias) vs formulário ({delivery_days} dias)",
            )

    # 2. Detecta menção explícita a valor em R$ no corpo (que diverge da taxa do 99Freelas no cabeçalho)
    if re.search(r"R\$\s*\d", clean, re.IGNORECASE):
        return False, "texto menciona valor em R$ (diverge do valor bruto exibido no cabeçalho do 99Freelas)"

    return True, ""


class GeneratedProposal(BaseModel):
    """Proposta gerada pronta para revisão e envio."""
    text: str = Field(description="Texto completo formatado da proposta")
    price: float = Field(description="Valor proposto em BRL")
    delivery_days: int = Field(description="Prazo de entrega em dias úteis")
    summary_hook: str = Field(description="Gancho inicial de captura de atenção")
    scope_protection_clause: str = Field(description="Delimitação de escopo inclusa")
    context: Optional[ProjectContext] = Field(default=None, description="Contexto semântico diagnosticado")
    used_gemini: bool = Field(default=False, description="Indica se o texto foi redigido pelo Google Gemini")


class ProposalGenerator:
    """Gera propostas altamente personalizadas baseadas no diagnóstico de contexto real e IA Gemini."""

    def __init__(
        self,
        pricing_calc: Optional[PricingCalculator] = None,
        context_analyzer: Optional[ContextAnalyzer] = None,
        use_ai: bool = False,
    ):
        self.pricing_calc = pricing_calc or PricingCalculator()
        self.context_analyzer = context_analyzer or ContextAnalyzer()
        self.use_ai = use_ai

    def generate(
        self,
        project: Project,
        pricing: Optional[PricingEstimate] = None,
        context: Optional[ProjectContext] = None,
        use_ai: Optional[bool] = None,
        style: str = "equilibrada",
        technical_angle: str = "",
        custom_instruction: str = "",
    ) -> GeneratedProposal:
        estimate = pricing or self.pricing_calc.calculate(project)
        ctx = context or self.context_analyzer.analyze(project)
        should_use_ai = self.use_ai if use_ai is None else use_ai

        # 1. Saudação e Gancho contextualizado na dor do cliente
        client_name = project.client.name if project.client.name and project.client.name != "Cliente" else ""
        greeting = f"Olá, {client_name}!" if client_name else "Olá!"
        hook = ctx.hook_sentence

        # 3. Delimitação de Escopo (no-free-work)
        scope_clause = (
            "O valor proposto contempla todas as necessidades descritas no anúncio. "
            "Se você tiver demandas adicionais no futuro, combinamos facilmente à parte."
        )

        # Tenta geração personalizada via Google Gemini quando habilitado (Card 8.3)
        if should_use_ai:
            try:
                from bot_99freelas.intelligence.gemini import gemini_service
                if gemini_service.is_configured():
                    effective_instruction = custom_instruction
                    for attempt in range(2):
                        ai_text = gemini_service.generate_proposal(
                            project=project,
                            price=estimate.suggested_price,
                            delivery_days=estimate.delivery_days,
                            style=style,
                            technical_angle=technical_angle,
                            custom_instruction=effective_instruction,
                        )
                        if not ai_text or len(ai_text.strip()) < 60:
                            break
                        cleaned_ai = strip_markdown_for_99freelas(ai_text)
                        if not is_proposal_text_complete(cleaned_ai, min_chars=60):
                            break
                        consistent, issue = check_proposal_consistency(cleaned_ai, estimate.delivery_days)
                        if consistent:
                            return GeneratedProposal(
                                text=cleaned_ai,
                                price=estimate.suggested_price,
                                delivery_days=estimate.delivery_days,
                                summary_hook=hook,
                                scope_protection_clause=scope_clause,
                                context=ctx,
                                used_gemini=True,
                            )
                        if attempt == 1:
                            # Mesmo após retry continuou inconsistente (prazo divergente ou R$ no corpo) -> cai no fallback consistente
                            break
                        # Tenta 1 correção rápida instruindo explicitamente a remover divergência
                        correction = (
                            f"CORREÇÃO OBRIGATÓRIA ({issue}): "
                            f"NÃO escreva nenhum valor em R$ no texto e, se citar prazo de entrega, "
                            f"use EXATAMENTE {estimate.delivery_days} dia(s) úteis."
                        )
                        effective_instruction = (
                            f"{custom_instruction}\n{correction}".strip()
                            if custom_instruction
                            else correction
                        )
            except Exception:
                pass

        # Fallback seguro: texto natural, curto e conversacional (sem cara de template corporativo)
        tech_str = f" com {', '.join(ctx.detected_technologies)}" if ctx.detected_technologies else ""

        approach = (
            f"Pelo que você descreveu em \"{project.title}\", consigo estruturar isso de forma prática{tech_str}: "
            f"{ctx.suggested_approach.rstrip('.')}. Já trabalho com projetos parecidos e te passo tudo testado e pronto pra usar."
        )

        # 4. Chamada para Ação natural puxando resposta no chat
        cta = (
            "Se fizer sentido pra você, me chama aqui pelo chat do 99Freelas — você já tem os acessos/ambiente prontos ou prefere que a gente alinhe isso rapidinho antes de começar?"
        )

        # Montagem do texto final (curto, humano, em texto puro e sem R$ no corpo para alinhar ao cabeçalho do 99Freelas)
        body = (
            f"{greeting} Tudo bem?\n\n"
            f"{approach}\n\n"
            f"Investimento conforme proposta acima, com entrega em até {estimate.delivery_days} dia(s) úteis. "
            f"Garantia de 7 dias de suporte pós-entrega pra qualquer ajuste no que foi combinado (se depois surgir alguma função extra, a gente combina à parte sem problema).\n\n"
            f"{cta}\n\n"
            f"Abraço!"
        )

        return GeneratedProposal(
            text=strip_markdown_for_99freelas(body),
            price=estimate.suggested_price,
            delivery_days=estimate.delivery_days,
            summary_hook=hook,
            scope_protection_clause=scope_clause,
            context=ctx,
            used_gemini=False,
        )
