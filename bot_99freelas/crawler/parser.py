"""Parser de HTML e feeds de projetos do 99Freelas."""

import re
import urllib.request
from datetime import datetime
from html import unescape
from typing import List, Optional, Dict, Any, Tuple
from bot_99freelas.models.project import Project, ClientProfile, BudgetType


class FreelasParser:
    """Extrai projetos reais a partir do HTML do 99Freelas."""

    BASE_URL = "https://www.99freelas.com.br"

    @classmethod
    def parse_budget_string(cls, budget_str: str) -> tuple[Optional[float], Optional[float]]:
        """Extrai valores numéricos de expressões como 'R$ 200 - R$ 500' ou 'Menos de R$ 500'."""
        if not budget_str:
            return 200.0, 500.0

        matches = re.findall(r"R\$\s*([\d\.\,]+)", budget_str)
        numbers = []
        for m in matches:
            clean = m.replace(".", "").replace(",", ".")
            try:
                numbers.append(float(clean))
            except ValueError:
                pass

        if len(numbers) >= 2:
            return min(numbers[0], numbers[1]), max(numbers[0], numbers[1])
        elif len(numbers) == 1:
            val = numbers[0]
            if "menos de" in budget_str.lower() or "até" in budget_str.lower():
                return 100.0, val
            return val, val
        return 200.0, 500.0

    @classmethod
    def parse_project_block(cls, b: str) -> Optional[Project]:
        """Extrai um projeto a partir do bloco HTML do item."""
        id_m = re.search(r'data-id=["\'](\d+)["\']', b)
        link_m = re.search(r'<h[1-4][^>]*class=["\']title["\'][^>]*>\s*<a href=["\']([^"\']+)["\']>([^<]+)</a>', b)
        if not link_m:
            link_m = re.search(r'href=["\'](/project/[^"\']+|/projeto/[^"\']+)["\'][^>]*>([^<]+)</a>', b)

        if not link_m:
            return None

        rel_url = link_m.group(1).split("?")[0]
        title = unescape(link_m.group(2).strip())
        proj_id = id_m.group(1) if id_m else rel_url.split("/")[-1]

        prop_m = re.search(r'Propostas:\s*<b>(\d+)</b>|(\d+)\s+proposta', b, re.IGNORECASE)
        proposals_count = int(prop_m.group(1) or prop_m.group(2)) if prop_m else 0

        desc_m = re.search(
            r'class=["\']item-text description formatted-text["\'][^>]*data-content=["\']([^"\']+)["\']',
            b,
        )
        if desc_m:
            raw_desc = desc_m.group(1).replace("<br/>", "\n").replace("<br>", "\n")
            desc = unescape(re.sub(r"<[^>]+>", "", raw_desc).strip())
        else:
            desc_text_m = re.search(r'class=["\']item-text description formatted-text["\'][^>]*>(.*?)</div>', b, re.DOTALL)
            if not desc_text_m:
                desc_text_m = re.search(r'class=["\']description["\'][^>]*>(.*?)</div>', b, re.DOTALL)
            desc = unescape(re.sub(r"<[^>]+>", "", desc_text_m.group(1)).strip()) if desc_text_m else title

        rating_m = re.search(r'data-score=["\']([\d\.]+)["\']', b)
        rating = float(rating_m.group(1)) if rating_m else None
        reviews_m = re.search(r'\((\d+)\s+avaliaç', b, re.IGNORECASE)
        reviews_count = int(reviews_m.group(1)) if reviews_m else 0

        client_name_m = re.search(r'class=["\'][^"\']*(?:client|cliente|author)[^"\']*["\'][^>]*>(.*?)<', b, re.DOTALL)
        client_name = unescape(client_name_m.group(1)).strip() if client_name_m else "Cliente"

        b_min, b_max = cls.parse_budget_string(b)
        url = f"{cls.BASE_URL}{rel_url}" if not rel_url.startswith("http") else rel_url

        # Extrai timestamp exato de publicação (cp-datetime em ms, ignorando datetime-restante) - Card 10.5
        published_at: Optional[datetime] = None
        pub_m = re.search(r'class=["\'][^"\']*\bdatetime\b(?!-restante)[^"\']*["\'][^>]*cp-datetime=["\'](\d{10,14})["\']', b, re.I)
        if not pub_m:
            pub_m = re.search(r'Publicado:.*?cp-datetime=["\'](\d{10,14})["\']', b, re.S | re.I)
        if pub_m:
            try:
                raw_ts = int(pub_m.group(1))
                ts_sec = raw_ts / 1000.0 if raw_ts > 10_000_000_000 else float(raw_ts)
                published_at = datetime.fromtimestamp(ts_sec)
            except Exception:
                published_at = None

        is_exclusive = bool(
            re.search(r"flat_project_exclusive|projeto\s+exclusivo", b, re.I)
        )

        return Project(
            id=proj_id,
            url=url,
            title=title,
            description=desc,
            category="Web, Mobile e Software",
            budget_min=b_min,
            budget_max=b_max,
            proposals_count=proposals_count,
            published_at=published_at,
            is_exclusive=is_exclusive,
            client=ClientProfile(
                name=client_name,
                rating=rating,
                reviews_count=reviews_count,
            ),
        )

    @classmethod
    def parse_projects_page(cls, html_content: str) -> List[Project]:
        """Varre a listagem HTML do 99Freelas e extrai todos os projetos detalhados."""
        blocks = re.split(r'<li[^>]*class=["\'][^"\']*result-item[^"\']*["\']', html_content)[1:]
        projects: List[Project] = []

        for b in blocks:
            proj = cls.parse_project_block(b)
            if proj:
                projects.append(proj)

        return projects

    @classmethod
    def parse_project_detail_page(cls, html_content: str) -> Dict[str, Any]:
        """Extrai briefing completo, habilidades, tabela de metadados e atividade do cliente na página do projeto (Card 10.2)."""
        details: Dict[str, Any] = {
            "description": "",
            "skills_required": [],
            "category": "",
            "subcategory": "",
            "experience_level": "",
            "client_last_seen": "",
            "proposals_count": None,
            "interested_count": None,
            "budget_min": None,
            "budget_max": None,
            "client_name": "",
            "client_projects_published": None,
            "client_projects_awarded": None,
            "client_rating": None,
        }
        if not html_content:
            return details

        # 1. Descrição completa (sem truncamento do card de listagem)
        desc_m = re.search(
            r'class=["\'][^"\']*(?:formatted-text|item-text\s+description)[^"\']*["\'][^>]*>(.*?)</div>',
            html_content,
            re.S | re.I,
        )
        if desc_m:
            raw_d = desc_m.group(1).replace("<br/>", "\n").replace("<br>", "\n").replace("<br />", "\n")
            raw_d = re.sub(r"</p>\s*<p[^>]*>", "\n\n", raw_d, flags=re.I)
            details["description"] = unescape(re.sub(r"<[^>]+>", "", raw_d)).strip()

        # 2. Habilidades requeridas
        skills_found: List[str] = []
        hab_block = re.search(
            r'<!--\s*Habilidades requeridas\s*-->(.*?)(?:<!--\s*Arquivos|<!--\s*Atividades)',
            html_content,
            re.S | re.I,
        )
        skill_source = hab_block.group(1) if hab_block else html_content
        for sm in re.finditer(r'class=["\'][^"\']*habilidade[^"\']*["\'][^>]*>(.*?)</(?:a|span|li)>', skill_source, re.S | re.I):
            sk = unescape(re.sub(r"<[^>]+>", "", sm.group(1))).strip()
            if sk and sk not in skills_found:
                skills_found.append(sk)
        details["skills_required"] = skills_found

        # 3. Tabela "Informações adicionais"
        info_rows = re.findall(r"<tr[^>]*>\s*<th[^>]*>(.*?)</th>\s*<td[^>]*>(.*?)</td>\s*</tr>", html_content, re.S | re.I)
        for th_raw, td_raw in info_rows:
            th = unescape(re.sub(r"<[^>]+>", "", th_raw)).strip().lower().rstrip(":")
            td = unescape(re.sub(r"<[^>]+>", "", td_raw)).strip()
            if not td:
                continue
            if th == "categoria":
                details["category"] = td
            elif th == "subcategoria":
                details["subcategory"] = td
            elif "experi" in th:
                details["experience_level"] = td
            elif th == "propostas":
                m_num = re.search(r"(\d+)", td)
                if m_num:
                    details["proposals_count"] = int(m_num.group(1))
            elif th == "interessados":
                m_num = re.search(r"(\d+)", td)
                if m_num:
                    details["interested_count"] = int(m_num.group(1))
            elif "orçamento" in th or "orcamento" in th:
                if "r$" in td.lower():
                    bmin, bmax = cls.parse_budget_string(td)
                    details["budget_min"] = bmin
                    details["budget_max"] = bmax
            elif "projetos publicados" in th:
                m_num = re.search(r"(\d+)", td)
                if m_num:
                    details["client_projects_published"] = int(m_num.group(1))
            elif "projetos conclu" in th or "contratad" in th:
                m_num = re.search(r"(\d+)", td)
                if m_num:
                    details["client_projects_awarded"] = int(m_num.group(1))

        # 4. Última visualização do cliente no projeto
        last_seen_m = re.search(r"Última visualização:\s*</b>\s*([^<\n]+)", html_content, re.I)
        if last_seen_m:
            details["client_last_seen"] = unescape(last_seen_m.group(1)).strip()

        # 5. Nota do cliente (se presente)
        rating_m = re.search(r'data-score=["\']([\d\.]+)["\']', html_content)
        if rating_m:
            try:
                details["client_rating"] = float(rating_m.group(1))
            except ValueError:
                pass

        return details

    @classmethod
    def fetch_and_enrich_project(cls, project: Project, cookie_header: str = "") -> Tuple[Project, Dict[str, Any]]:
        """Busca a página de detalhes do projeto no 99Freelas e enriquece o objeto Project (Card 10.2)."""
        if not project.url or not project.url.startswith("http"):
            return project, {}
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept-Language": "pt-BR,pt;q=0.9",
        }
        if cookie_header:
            headers["Cookie"] = cookie_header
        try:
            req = urllib.request.Request(project.url, headers=headers)
            with urllib.request.urlopen(req, timeout=12) as resp:
                page_html = resp.read().decode("utf-8", errors="ignore")
            details = cls.parse_project_detail_page(page_html)
            updates: Dict[str, Any] = {}
            if details.get("description") and len(details["description"]) > len(project.description or ""):
                updates["description"] = details["description"]
            if details.get("skills_required"):
                updates["skills_required"] = details["skills_required"]
            if details.get("category"):
                updates["category"] = details["category"]
            if details.get("proposals_count") is not None:
                updates["proposals_count"] = details["proposals_count"]
            if details.get("budget_min") is not None:
                updates["budget_min"] = details["budget_min"]
            if details.get("budget_max") is not None:
                updates["budget_max"] = details["budget_max"]

            client_updates: Dict[str, Any] = {}
            if details.get("client_projects_published") is not None:
                client_updates["projects_published"] = details["client_projects_published"]
            if details.get("client_projects_awarded") is not None:
                client_updates["projects_awarded"] = details["client_projects_awarded"]
            if details.get("client_rating") is not None:
                client_updates["rating"] = details["client_rating"]
            if client_updates:
                updates["client"] = project.client.model_copy(update=client_updates)

            enriched = project.model_copy(update=updates) if updates else project
            return enriched, details
        except Exception:
            return project, {}
