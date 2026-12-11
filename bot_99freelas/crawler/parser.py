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
        """Extrai valores numéricos de expressões como 'R$ 200 - R$ 500' ou 'Menos de R$ 500'.
        Retorna (None, None) quando o orçamento não for informado ('A combinar').
        """
        if not budget_str:
            return None, None

        matches = re.findall(r"R\$\s*([\d\.\,]+)", budget_str)
        numbers = []
        for m in matches:
            clean = m.replace(".", "").replace(",", ".")
            try:
                val = float(clean)
                if val > 0:
                    numbers.append(val)
            except ValueError:
                pass

        if len(numbers) >= 2:
            return min(numbers[0], numbers[1]), max(numbers[0], numbers[1])
        elif len(numbers) == 1:
            val = numbers[0]
            if "menos de" in budget_str.lower() or "até" in budget_str.lower():
                return 100.0, val
            return val, val
        return None, None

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

        # Evita capturar valores R$ citados dentro do texto da descrição do projeto
        budget_source = ""
        budget_tag_m = re.search(
            r'class=["\'][^"\']*(?:budget|orcamento|orçamento|valor)[^"\']*["\'][^>]*>(.*?)</(?:span|div|p|td|b)>',
            b,
            re.S | re.I,
        )
        if budget_tag_m:
            budget_source = budget_tag_m.group(1)
        else:
            b_no_desc = re.sub(
                r'<div[^>]*class=["\'][^"\']*description[^"\']*["\'][^>]*>.*?</div>',
                "",
                b,
                flags=re.S | re.I,
            )
            budget_source = b_no_desc

        b_min, b_max = cls.parse_budget_string(budget_source)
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

        # Extrai a categoria real exibida no card quando presente (evita classificar vagas de vídeo/marketing como dev)
        b_meta = re.sub(
            r'<div[^>]*class=["\'][^"\']*description[^"\']*["\'][^>]*>.*?</div>',
            "",
            b,
            flags=re.S | re.I,
        )
        known_categories = [
            "Web, Mobile & Software",
            "Web, Mobile e Software",
            "Design & Criação",
            "Fotografia & Audiovisual",
            "Vendas & Marketing",
            "Administração & Contabilidade",
            "Suporte Administrativo",
            "Advogados & Leis",
            "Engenharia & Arquitetura",
            "Educação & Consultoria",
            "Escrita",
            "Tradução",
        ]
        detected_category = "Web, Mobile e Software"
        b_meta_plain = unescape(re.sub(r"<[^>]+>", " ", b_meta))
        for cat_name in known_categories:
            if re.search(rf"(?<!\w){re.escape(cat_name)}(?!\w)", b_meta_plain, re.I):
                detected_category = cat_name
                break

        return Project(
            id=proj_id,
            url=url,
            title=title,
            description=desc,
            category=detected_category,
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
        """Extrai briefing completo, habilidades, tabela de metadados e atividade do cliente na página do projeto (Card 10.2 & 11.2)."""
        details: Dict[str, Any] = {
            "id": "",
            "title": "",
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
            "client_reviews_count": None,
            "published_at": None,
            "is_exclusive": False,
        }
        if not html_content:
            return details

        # 0. Título e ID do projeto (para importação direta por URL)
        title_m = re.search(r'<h1[^>]*class=["\'][^"\']*(?:title|project-title)[^"\']*["\'][^>]*>(.*?)</h1>', html_content, re.S | re.I)
        if not title_m:
            title_m = re.search(r"<h1[^>]*>(.*?)</h1>", html_content, re.S | re.I)
        if not title_m:
            title_m = re.search(r"<title>(.*?)</title>", html_content, re.S | re.I)
        if title_m:
            raw_t = unescape(re.sub(r"<[^>]+>", "", title_m.group(1))).strip()
            raw_t = re.sub(r"\s*[-|]\s*99Freelas.*$", "", raw_t, flags=re.I).strip()
            details["title"] = raw_t

        id_m = re.search(r'(?:data-project-id|data-id|idProjeto)["\']?\s*[:=]\s*["\']?(\d+)', html_content, re.I)
        if id_m:
            details["id"] = id_m.group(1)

        pub_m = re.search(r'class=["\'][^"\']*\bdatetime\b(?!-restante)[^"\']*["\'][^>]*cp-datetime=["\'](\d{10,14})["\']', html_content, re.I)
        if not pub_m:
            pub_m = re.search(r'Publicado:.*?cp-datetime=["\'](\d{10,14})["\']', html_content, re.S | re.I)
        if pub_m:
            try:
                raw_ts = int(pub_m.group(1))
                ts_sec = raw_ts / 1000.0 if raw_ts > 10_000_000_000 else float(raw_ts)
                details["published_at"] = datetime.fromtimestamp(ts_sec)
            except Exception:
                pass

        details["is_exclusive"] = bool(
            re.search(r"flat_project_exclusive|projeto\s+exclusivo", html_content, re.I)
        )

        # Nome do cliente na página de detalhes
        cname_m = re.search(
            r'class=["\'][^"\']*(?:info-usuario-nome|client-name|nome-cliente|author)[^"\']*["\'][^>]*>(.*?)</(?:a|span|div|p|h\d)>',
            html_content,
            re.S | re.I,
        )
        if cname_m:
            cname = unescape(re.sub(r"<[^>]+>", "", cname_m.group(1))).strip()
            if cname:
                details["client_name"] = cname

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
            elif "projetos conclu" in th or "contratad" in th or "projetos pagos" in th or th == "pagos":
                m_num = re.search(r"(\d+)", td)
                if m_num:
                    details["client_projects_awarded"] = int(m_num.group(1))
            elif "última visualização" in th or "ultima visualizacao" in th or "último acesso" in th or "ultimo acesso" in th:
                if td and not details.get("client_last_seen"):
                    details["client_last_seen"] = td

        # Fallbacks fora de tabela para indicadores de qualidade do cliente (Card 14.1)
        if details["client_projects_published"] is None:
            pub_cnt_m = re.search(r"Projetos\s+publicados\s*:?\s*</(?:b|strong|span|dt|label)>\s*(\d+)", html_content, re.I)
            if not pub_cnt_m:
                pub_cnt_m = re.search(r"Projetos\s+publicados\s*:?\s*(\d+)", unescape(re.sub(r"<[^>]+>", " ", html_content)), re.I)
            if pub_cnt_m:
                details["client_projects_published"] = int(pub_cnt_m.group(1))

        if details["client_projects_awarded"] is None:
            awd_cnt_m = re.search(
                r"Projetos\s+(?:pagos|conclu[íi]dos|contratados)\s*:?\s*</(?:b|strong|span|dt|label)>\s*(\d+)",
                html_content,
                re.I,
            )
            if not awd_cnt_m:
                awd_cnt_m = re.search(
                    r"Projetos\s+(?:pagos|conclu[íi]dos|contratados)\s*:?\s*(\d+)",
                    unescape(re.sub(r"<[^>]+>", " ", html_content)),
                    re.I,
                )
            if awd_cnt_m:
                details["client_projects_awarded"] = int(awd_cnt_m.group(1))

        # 4. Última visualização / último acesso do cliente no projeto
        if not details.get("client_last_seen"):
            last_seen_m = re.search(
                r"(?:Última visualização|Último acesso)\s*:?\s*</(?:b|strong|span)>\s*([^<\n]+)",
                html_content,
                re.I,
            )
            if last_seen_m:
                details["client_last_seen"] = unescape(last_seen_m.group(1)).strip()

        # 5. Nota e avaliações do cliente (se presentes)
        rating_m = re.search(r'data-score=["\']([\d\.]+)["\']', html_content)
        if rating_m:
            try:
                details["client_rating"] = float(rating_m.group(1))
            except ValueError:
                pass
        rev_m = re.search(r"\((\d+)\s+avaliaç", html_content, re.I)
        if rev_m:
            try:
                details["client_reviews_count"] = int(rev_m.group(1))
            except ValueError:
                pass

        return details

    @classmethod
    def fetch_and_enrich_project(cls, project: Project, cookie_header: str = "") -> Tuple[Project, Dict[str, Any]]:
        """Busca a página de detalhes do projeto no 99Freelas e enriquece o objeto Project (Card 10.2 & 16.4)."""
        if not project.url or not project.url.startswith("http"):
            return project, {}
        from bot_99freelas.crawler.session import session_manager
        headers = {
            **session_manager.DEFAULT_HEADERS,
            "Referer": "https://www.99freelas.com.br/projects",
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
            if details.get("published_at") is not None and project.published_at is None:
                updates["published_at"] = details["published_at"]
            if details.get("is_exclusive") and not project.is_exclusive:
                updates["is_exclusive"] = True

            client_updates: Dict[str, Any] = {}
            if details.get("client_name") and (not project.client.name or project.client.name == "Cliente"):
                client_updates["name"] = details["client_name"]
            if details.get("client_projects_published") is not None:
                client_updates["projects_published"] = details["client_projects_published"]
            if details.get("client_projects_awarded") is not None:
                client_updates["projects_awarded"] = details["client_projects_awarded"]
            if details.get("client_rating") is not None:
                client_updates["rating"] = details["client_rating"]
            if details.get("client_reviews_count") is not None:
                client_updates["reviews_count"] = details["client_reviews_count"]
            if details.get("client_last_seen"):
                client_updates["last_seen"] = details["client_last_seen"]
            if client_updates:
                updates["client"] = project.client.model_copy(update=client_updates)

            enriched = project.model_copy(update=updates) if updates else project
            return enriched, details
        except Exception:
            return project, {}

    @classmethod
    def fetch_project_from_url(cls, url: str, cookie_header: str = "") -> Tuple[Optional[Project], Dict[str, Any]]:
        """Importa um projeto diretamente a partir de uma URL do 99Freelas (Card 11.2)."""
        clean_url = (url or "").strip().split("?")[0].split("#")[0]
        if not clean_url.startswith("http") or "99freelas.com.br" not in clean_url.lower():
            return None, {"error": "Informe uma URL válida de projeto do 99Freelas."}
        if "/project/bid/" in clean_url:
            clean_url = clean_url.replace("/project/bid/", "/project/", 1)

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept-Language": "pt-BR,pt;q=0.9",
        }
        if cookie_header:
            headers["Cookie"] = cookie_header
        try:
            req = urllib.request.Request(clean_url, headers=headers)
            with urllib.request.urlopen(req, timeout=15) as resp:
                page_html = resp.read().decode("utf-8", errors="ignore")
        except Exception as e:
            return None, {"error": f"Falha ao acessar URL no 99Freelas: {e}"}

        details = cls.parse_project_detail_page(page_html)
        slug = clean_url.rstrip("/").split("/")[-1]
        id_from_url = re.search(r"-(\d+)$", slug)
        proj_id = details.get("id") or (id_from_url.group(1) if id_from_url else slug)
        title = details.get("title") or slug.replace("-", " ").strip().capitalize()
        description = details.get("description") or title

        if not proj_id or not title:
            return None, {"error": "Não foi possível extrair os dados deste link do 99Freelas."}

        proj = Project(
            id=str(proj_id),
            url=clean_url,
            title=title,
            description=description,
            category=details.get("category") or "Web, Mobile e Software",
            budget_min=details.get("budget_min"),
            budget_max=details.get("budget_max"),
            proposals_count=int(details.get("proposals_count") or 0),
            published_at=details.get("published_at"),
            is_exclusive=bool(details.get("is_exclusive", False)),
            skills_required=details.get("skills_required") or [],
            client=ClientProfile(
                name=details.get("client_name") or "Cliente",
                projects_published=int(details.get("client_projects_published") or 0),
                projects_awarded=int(details.get("client_projects_awarded") or 0),
                rating=details.get("client_rating"),
                reviews_count=int(details.get("client_reviews_count") or 0),
                last_seen=details.get("client_last_seen"),
            ),
        )
        return proj, details
