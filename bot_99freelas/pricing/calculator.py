"""Calculadora de precificação estratégica com penetração de mercado (pricing-strategy)."""

from typing import Optional
from pydantic import BaseModel, Field

from bot_99freelas.models.project import Project
from bot_99freelas.config import settings


class PricingEstimate(BaseModel):
    """Estimativa de precificação estruturada."""
    suggested_price: float = Field(description="Preço final sugerido para a proposta")
    standard_price: float = Field(description="Preço cheio padrão de mercado")
    discount_applied_percent: float = Field(description="Percentual de desconto de penetração")
    estimated_hours: float = Field(description="Horas estimadas de trabalho")
    effective_hourly_rate: float = Field(description="Taxa horária efetiva resultante")
    delivery_days: int = Field(description="Prazo sugerido de entrega em dias úteis")
    pricing_rationale: str = Field(description="Justificativa da estratégia de preço")
    strategy: str = Field(default="equilibrado", description="Estratégia aplicada: conquista, equilibrado ou premium")
    used_ai_estimate: bool = Field(default=False, description="Indica se horas/prazo vieram do diagnóstico Gemini")


class PricingCalculator:
    """Calcula valores estratégicos combinando diagnóstico IA + estratégia (Conquista / Equilibrado / Premium)."""

    STRATEGY_PROFILES = {
        "conquista": {
            "label": "🎯 Conquista (Conta Nova)",
            "hourly_rate": 50.0,
            "discount_percent": 30.0,
            "description": "Preços agressivos de entrada e entrega rápida para conquistar as primeiras avaliações 5⭐.",
        },
        "equilibrado": {
            "label": "⚖️ Equilibrado",
            "hourly_rate": 65.0,
            "discount_percent": 15.0,
            "description": "Equilíbrio entre competitividade e margem justa de mercado.",
        },
        "premium": {
            "label": "💎 Margem Cheia (Premium)",
            "hourly_rate": 90.0,
            "discount_percent": 0.0,
            "description": "Valor cheio de mercado focado em maior ticket médio e projetos complexos.",
        },
    }

    def __init__(
        self,
        base_hourly_rate: Optional[float] = None,
        penetration_discount_percentage: Optional[float] = None,
        min_proposal_value: Optional[float] = None,
        strategy: Optional[str] = None,
    ):
        self._explicit_hourly_rate = base_hourly_rate
        self._explicit_discount = penetration_discount_percentage
        self.base_hourly_rate = base_hourly_rate if base_hourly_rate is not None else 60.0
        self.penetration_discount_percentage = (
            penetration_discount_percentage
            if penetration_discount_percentage is not None
            else settings.MARKET_DISCOUNT_PERCENTAGE
        )
        self.min_proposal_value = (
            min_proposal_value if min_proposal_value is not None else settings.MIN_BUDGET
        )
        self.strategy = strategy

    def _resolve_strategy(self, strategy_override: Optional[str] = None) -> tuple[str, float, float]:
        """Resolve estratégia ativa, valor/hora e desconto respeitando overrides explícitos."""
        chosen = (strategy_override or self.strategy or "").strip().lower()
        if not chosen:
            try:
                from bot_99freelas.storage.db import db
                chosen = str(db.get_search_config().get("pricing_strategy", "conquista") or "conquista").strip().lower()
            except Exception:
                chosen = "equilibrado"
        if chosen not in self.STRATEGY_PROFILES:
            chosen = "equilibrado"

        profile = self.STRATEGY_PROFILES[chosen]
        hourly = self._explicit_hourly_rate if self._explicit_hourly_rate is not None else profile["hourly_rate"]
        discount = self._explicit_discount if self._explicit_discount is not None else profile["discount_percent"]
        return chosen, float(hourly), float(discount)

    def estimate_effort(self, project: Project, ai_analysis: Optional[dict] = None) -> tuple[float, bool]:
        """Estima o esforço em horas priorizando diagnóstico do Gemini com fallback heurístico."""
        if isinstance(ai_analysis, dict):
            raw_h = ai_analysis.get("estimated_hours")
            if raw_h is not None:
                try:
                    ai_h = float(raw_h)
                    if 1.0 <= ai_h <= 200.0:
                        return round(ai_h, 1), True
                except (TypeError, ValueError):
                    pass

        desc = f"{project.title} {project.description}".lower()
        skills = [s.lower() for s in project.skills_required]

        # Base de horas por tamanho de escopo
        hours = 6.0

        if any(w in desc for w in ["simples", "ajuste", "correção", "rápido", "pequeno"]):
            hours = 3.0
        elif any(w in desc for w in ["integração", "api", "dashboard", "painel", "automação", "bot"]):
            hours = 12.0
        elif any(w in desc for w in ["completo", "sistema", "plataforma", "aplicativo", "saas"]):
            hours = 24.0

        # Complexidade adicional por número de requisitos/habilidades
        if len(skills) > 4:
            hours += 4.0

        return hours, False

    def calculate(
        self,
        project: Project,
        ai_analysis: Optional[dict] = None,
        strategy: Optional[str] = None,
    ) -> PricingEstimate:
        strategy_key, hourly_rate, discount_pct = self._resolve_strategy(strategy)
        hours, used_ai_est = self.estimate_effort(project, ai_analysis=ai_analysis)
        standard_price = hours * hourly_rate

        # Se o cliente já especificou um orçamento máximo, ponderamos para não estourar
        client_budget = project.budget_average
        if client_budget is not None and client_budget > 0:
            target_standard = min(standard_price, client_budget)
        else:
            target_standard = standard_price

        # Aplica o desconto da estratégia ativa
        discount_factor = 1.0 - (discount_pct / 100.0)
        suggested_price = target_standard * discount_factor

        # Garante piso mínimo de viabilidade
        if suggested_price < self.min_proposal_value:
            suggested_price = self.min_proposal_value

        suggested_price = round(suggested_price, 2)
        effective_hourly = round(suggested_price / hours, 2) if hours > 0 else 0.0

        # Prazo: prioriza sugestão realista do Gemini quando presente
        delivery_days = None
        if isinstance(ai_analysis, dict) and ai_analysis.get("suggested_delivery_days") is not None:
            try:
                ai_days = int(ai_analysis["suggested_delivery_days"])
                if 1 <= ai_days <= 90:
                    delivery_days = ai_days
            except (TypeError, ValueError):
                delivery_days = None

        if delivery_days is None:
            if hours <= 4:
                delivery_days = 1
            elif hours <= 12:
                delivery_days = 2
            elif hours <= 24:
                delivery_days = 4
            else:
                delivery_days = max(5, int(hours // 6))

        # No modo conquista, encurta levemente prazos médios para aumentar atratividade
        if strategy_key == "conquista" and delivery_days >= 3:
            delivery_days = max(2, delivery_days - 1)

        strat_label = self.STRATEGY_PROFILES[strategy_key]["label"]
        source_note = "estimativa Gemini IA" if used_ai_est else "heurística de escopo"
        rationale = (
            f"Estratégia {strat_label} ({source_note}): base R$ {target_standard:.2f} "
            f"com desconto de {discount_pct:.0f}% ➔ R$ {suggested_price:.2f} "
            f"({hours:.0f}h estimadas, entrega em {delivery_days} dia(s) úteis)."
        )

        return PricingEstimate(
            suggested_price=suggested_price,
            standard_price=round(target_standard, 2),
            discount_applied_percent=discount_pct,
            estimated_hours=hours,
            effective_hourly_rate=effective_hourly,
            delivery_days=delivery_days,
            pricing_rationale=rationale,
            strategy=strategy_key,
            used_ai_estimate=used_ai_est,
        )
