"""Modelos de dados para o 99Freelas."""

import re
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


def is_client_recently_online(last_seen: Optional[str]) -> bool:
    """Detecta se o cliente acessou/visualizou recentemente (agora, minutos, hoje ou até 2h)."""
    text = (last_seen or "").strip().lower()
    if not text:
        return False
    if any(k in text for k in ("agora", "online", "poucos segundos", "instante", "minuto", "hoje")):
        return True
    m_hour = re.search(r"(\d+)\s*hora", text)
    if m_hour:
        try:
            return int(m_hour.group(1)) <= 2
        except ValueError:
            return False
    if "uma hora" in text or "1h" in text or "2h" in text:
        return True
    return False


def compute_client_quality_badge(
    projects_published: int = 0,
    projects_awarded: int = 0,
    rating: Optional[float] = None,
    last_seen: Optional[str] = None,
    reviews_count: int = 0,
) -> Dict[str, Any]:
    """Calcula selo estruturado de qualidade do cliente para Score, Feed Web e alertas Telegram (Card 14.1)."""
    pub = max(0, int(projects_published or 0))
    awarded = max(0, int(projects_awarded or 0))
    hiring_rate = round((awarded / pub) * 100.0, 1) if pub > 0 else 0.0
    online_recent = is_client_recently_online(last_seen)

    if pub >= 3 and hiring_rate < 20.0:
        tier = "risco"
        label = f"⚠️ Baixa contratação ({hiring_rate:.0f}%)"
    elif pub >= 2 and awarded == 0:
        tier = "alerta"
        label = f"🟡 {pub} pub. / 0 pagos"
    elif (pub >= 3 and hiring_rate >= 50.0) or (awarded >= 3 and (rating is None or rating >= 4.5)):
        tier = "ouro"
        label = f"💎 Bom pagador ({hiring_rate:.0f}%)"
    elif awarded >= 1 and hiring_rate >= 20.0:
        tier = "confiavel"
        label = f"✅ Contrata ({hiring_rate:.0f}%)"
    elif online_recent:
        tier = "ativo"
        label = "🟢 Online recente"
    else:
        tier = "novo"
        label = "🆕 Cliente novo"

    meta_parts: List[str] = []
    if pub > 0:
        meta_parts.append(f"{awarded}/{pub} pagos ({hiring_rate:.0f}%)")
    if rating is not None and float(rating) > 0:
        meta_parts.append(f"⭐ {float(rating):.1f}")
    if last_seen and str(last_seen).strip():
        icon = "🟢" if online_recent else "🕒"
        meta_parts.append(f"{icon} {str(last_seen).strip()}")

    summary = f"{label}" + (f" • {' • '.join(meta_parts)}" if meta_parts else "")
    return {
        "tier": tier,
        "label": label,
        "summary": summary,
        "hiring_rate": hiring_rate,
        "projects_published": pub,
        "projects_awarded": awarded,
        "rating": float(rating) if rating is not None else None,
        "reviews_count": max(0, int(reviews_count or 0)),
        "last_seen": str(last_seen or "").strip(),
        "online_recent": online_recent,
    }


class BudgetType(str, Enum):
    FIXED = "fixed"
    HOURLY = "hourly"
    UNDEFINED = "undefined"


class ClientProfile(BaseModel):
    """Informações e histórico do cliente."""
    name: str = "Cliente"
    location: Optional[str] = None
    member_since: Optional[str] = None
    projects_published: int = Field(default=0, ge=0)
    projects_awarded: int = Field(default=0, ge=0)  # Quantos projetos já contratou
    rating: Optional[float] = Field(default=None, ge=0.0, le=5.0)
    reviews_count: int = Field(default=0, ge=0)
    last_seen: Optional[str] = None

    @property
    def hiring_rate(self) -> float:
        """Taxa histórica de contratação (0 a 100%)."""
        if self.projects_published == 0:
            return 0.0
        return round((self.projects_awarded / self.projects_published) * 100, 1)

    @property
    def quality_badge(self) -> Dict[str, Any]:
        """Retorna selo consolidado de qualidade do cliente (Card 14.1)."""
        return compute_client_quality_badge(
            projects_published=self.projects_published,
            projects_awarded=self.projects_awarded,
            rating=self.rating,
            last_seen=self.last_seen,
            reviews_count=self.reviews_count,
        )


class Project(BaseModel):
    """Representação completa de um projeto publicado no 99Freelas."""
    id: str
    url: str
    title: str
    description: str
    category: str
    subcategories: List[str] = Field(default_factory=list)
    budget_type: BudgetType = BudgetType.FIXED
    budget_min: Optional[float] = None
    budget_max: Optional[float] = None
    proposals_count: int = Field(default=0, ge=0)
    published_at: Optional[datetime] = None
    is_exclusive: bool = False
    skills_required: List[str] = Field(default_factory=list)
    client: ClientProfile = Field(default_factory=ClientProfile)

    @property
    def budget_average(self) -> Optional[float]:
        """Calcula o orçamento médio ou retorna o valor disponível."""
        if self.budget_min is not None and self.budget_max is not None:
            return (self.budget_min + self.budget_max) / 2
        return self.budget_min or self.budget_max
