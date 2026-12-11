"""Gerenciamento de armazenamento local estruturado para histórico e limites de conexão."""

import os
import json
import shutil
import logging
import threading
from datetime import datetime, date
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple
from bot_99freelas.config import BASE_DIR, settings

logger = logging.getLogger("Database")

LEGACY_STORAGE_FILE = BASE_DIR / "bot_data.json"
STORAGE_FILE = settings.get_data_dir() / "bot_data.json"


class Database:
    """Controlador de persistência local atômica para projetos vistos e cotas diárias."""

    def __init__(self, file_path: Optional[Path] = None, db_path: Optional[Path] = None, enable_cloud_sync: Optional[bool] = None):
        target_path = file_path or db_path or STORAGE_FILE
        self.file_path = Path(target_path)
        self._is_default = (file_path is None and db_path is None)
        self._enable_cloud_sync = self._is_default if enable_cloud_sync is None else bool(enable_cloud_sync)
        self._lock = threading.RLock()
        self._data: Dict[str, Any] = {
            "projects": {},
            "proposals": [],
            "daily_connections": {},
        }
        self._migrate_legacy_if_needed(is_default=self._is_default)
        self._load()
        self._pull_from_cloud_if_needed()
        self._restore_persisted_runtime_mode()

    def _restore_persisted_runtime_mode(self) -> None:
        """Restaura modo LIVE/DRY-RUN salvo no banco entre reinícios (Card 16.2)."""
        if not self._is_default:
            return
        saved = self._data.get("search_config", {})
        if isinstance(saved, dict) and "proposal_dry_run" in saved and saved["proposal_dry_run"] is not None:
            settings.PROPOSAL_DRY_RUN = bool(saved["proposal_dry_run"])

    def _pull_from_cloud_if_needed(self) -> None:
        """Restaura estado persistido na nuvem se o banco local estiver vazio/novo (Card 10.3)."""
        if not self._enable_cloud_sync:
            return
        try:
            from bot_99freelas.storage.cloud_sync import cloud_sync
            if not cloud_sync.is_enabled():
                return
            has_local_data = bool(
                self._data.get("projects")
                or self._data.get("proposals")
                or self._data.get("freelancer_profile")
                or self._data.get("search_config")
            )
            if not has_local_data:
                remote = cloud_sync.pull()
                if isinstance(remote, dict) and remote:
                    self._data.update(remote)
                    self._save(sync_cloud=False)
        except Exception:
            pass

    def _migrate_legacy_if_needed(self, is_default: bool) -> None:
        """Migra automaticamente bot_data.json legado da raiz para data/bot_data.json (Card 7.3)."""
        if not is_default:
            return
        try:
            if not self.file_path.exists() and LEGACY_STORAGE_FILE.exists() and self.file_path.resolve() != LEGACY_STORAGE_FILE.resolve():
                self.file_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(LEGACY_STORAGE_FILE, self.file_path)
        except Exception:
            pass

    def _load(self) -> None:
        with self._lock:
            if self.file_path.exists():
                try:
                    with open(self.file_path, "r", encoding="utf-8") as f:
                        self._data = json.load(f)
                except Exception as e:
                    logger.warning(f"Falha ao carregar banco em {self.file_path}: {e}")

    def _save(self, sync_cloud: bool = True) -> None:
        """Salva o banco de forma atômica (.tmp + os.replace) e agenda sync em nuvem com snapshot seguro."""
        serialized = ""
        with self._lock:
            try:
                serialized = json.dumps(self._data, indent=2, ensure_ascii=False)
                self.file_path.parent.mkdir(parents=True, exist_ok=True)
                tmp_path = self.file_path.with_suffix(self.file_path.suffix + ".tmp")
                with open(tmp_path, "w", encoding="utf-8") as f:
                    f.write(serialized)
                    f.flush()
                    try:
                        os.fsync(f.fileno())
                    except Exception:
                        pass
                os.replace(tmp_path, self.file_path)
            except Exception as e:
                logger.error(f"Falha ao persistir banco em {self.file_path}: {e}")
                return
        if sync_cloud and self._enable_cloud_sync and serialized:
            try:
                from bot_99freelas.storage.cloud_sync import cloud_sync
                if cloud_sync.is_enabled():
                    cloud_sync.schedule_push(json.loads(serialized))
            except Exception as e:
                logger.debug(f"Falha ao agendar CloudSync: {e}")

    def is_project_seen(self, project_id: str) -> bool:
        """Verifica se um projeto já foi visto anteriormente."""
        with self._lock:
            return str(project_id) in self._data.get("projects", {})

    def record_project(
        self,
        project_id: str,
        url: str,
        title: str,
        budget_min: Optional[float],
        budget_max: Optional[float],
        proposals_count: int,
        client_name: str,
        score: float,
        status: str,
        reasons: str,
        description: str = "",
        category: str = "",
        matched_tags: Optional[List[str]] = None,
        warnings: Optional[List[str]] = None,
        ai_analysis: Optional[Dict[str, Any]] = None,
        source_url: str = "",
        skills_required: Optional[List[str]] = None,
        subcategory: str = "",
        experience_level: str = "",
        client_last_seen: str = "",
        enriched: bool = False,
        published_at: Optional[str] = None,
        is_exclusive: bool = False,
        client_projects_published: Optional[int] = None,
        client_projects_awarded: Optional[int] = None,
        client_rating: Optional[float] = None,
        client_reviews_count: Optional[int] = None,
    ) -> None:
        """Salva ou atualiza informações detalhadas do projeto no histórico."""
        from bot_99freelas.models.project import compute_client_quality_badge

        with self._lock:
            projects = self._data.setdefault("projects", {})
            existing = projects.get(project_id, {})
            now_iso = datetime.now().isoformat()
            final_desc = description or existing.get("description", "")
            if status == "rejected" and len(final_desc) > 500:
                final_desc = final_desc[:500].rstrip() + "..."

            c_pub = int(client_projects_published) if client_projects_published is not None else int(existing.get("client_projects_published") or 0)
            c_awd = int(client_projects_awarded) if client_projects_awarded is not None else int(existing.get("client_projects_awarded") or 0)
            c_rating = float(client_rating) if client_rating is not None else existing.get("client_rating")
            c_revs = int(client_reviews_count) if client_reviews_count is not None else int(existing.get("client_reviews_count") or 0)
            c_last_seen = client_last_seen or existing.get("client_last_seen", "")
            c_quality = compute_client_quality_badge(
                projects_published=c_pub,
                projects_awarded=c_awd,
                rating=c_rating,
                last_seen=c_last_seen,
                reviews_count=c_revs,
            )

            projects[project_id] = {
                "id": project_id,
                "url": url,
                "title": title,
                "description": final_desc,
                "category": category or existing.get("category", ""),
                "subcategory": subcategory or existing.get("subcategory", ""),
                "experience_level": experience_level or existing.get("experience_level", ""),
                "client_last_seen": c_last_seen,
                "client_projects_published": c_pub,
                "client_projects_awarded": c_awd,
                "client_hiring_rate": c_quality["hiring_rate"],
                "client_rating": c_rating,
                "client_reviews_count": c_revs,
                "client_quality": c_quality,
                "skills_required": skills_required if skills_required is not None else existing.get("skills_required", []),
                "enriched": bool(enriched or existing.get("enriched", False)),
                "published_at": published_at or existing.get("published_at"),
                "is_exclusive": bool(is_exclusive or existing.get("is_exclusive", False)),
                "budget_min": budget_min,
                "budget_max": budget_max,
                "proposals_count": proposals_count,
                "client_name": client_name,
                "score": score,
                "status": status,
                "reasons": reasons,
                "matched_tags": matched_tags if matched_tags is not None else existing.get("matched_tags", []),
                "warnings": warnings if warnings is not None else existing.get("warnings", []),
                "ai_analysis": ai_analysis if ai_analysis is not None else existing.get("ai_analysis"),
                "source_url": source_url or existing.get("source_url", ""),
                "first_seen_at": existing.get("first_seen_at", now_iso),
                "updated_at": now_iso,
            }
            self._prune_old_rejected_projects(max_total=500, keep_recent=400)
            self._save()

    def _prune_old_rejected_projects(self, max_total: int = 500, keep_recent: int = 400) -> int:
        """Mantém o histórico enxuto removendo apenas projetos rejeitados antigos sem propostas associadas."""
        projects = self._data.get("projects", {})
        if len(projects) <= max_total:
            return 0
        protected_ids = {str(p.get("project_id")) for p in self._data.get("proposals", []) if p.get("project_id")}
        protected_ids.update(str(k) for k in (self._data.get("tracked_my_proposals") or {}).keys())

        removable = [
            (pid, p.get("updated_at") or p.get("first_seen_at") or "")
            for pid, p in projects.items()
            if p.get("status") == "rejected" and str(pid) not in protected_ids
        ]
        removable.sort(key=lambda item: item[1])
        to_remove = max(0, len(projects) - keep_recent)
        removed = 0
        for pid, _ in removable[:to_remove]:
            projects.pop(pid, None)
            removed += 1
        return removed

    def get_project(self, project_id: str) -> Optional[Dict[str, Any]]:
        """Retorna um projeto salvo pelo ID."""
        with self._lock:
            proj = self._data.get("projects", {}).get(str(project_id))
            return dict(proj) if proj else None

    def get_projects_snapshot(self) -> Dict[str, Dict[str, Any]]:
        """Retorna uma cópia segura de todos os projetos para leitura concorrente."""
        with self._lock:
            return {str(k): dict(v) for k, v in self._data.get("projects", {}).items()}

    def update_project(self, project_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Atualiza campos específicos de um projeto já salvo (recalculando selo do cliente se necessário)."""
        from bot_99freelas.models.project import compute_client_quality_badge

        with self._lock:
            projects = self._data.get("projects", {})
            proj = projects.get(str(project_id))
            if not proj:
                return None
            proj.update(updates)
            client_keys = {
                "client_projects_published",
                "client_projects_awarded",
                "client_rating",
                "client_reviews_count",
                "client_last_seen",
            }
            if client_keys.intersection(updates.keys()):
                cq = compute_client_quality_badge(
                    projects_published=int(proj.get("client_projects_published") or 0),
                    projects_awarded=int(proj.get("client_projects_awarded") or 0),
                    rating=proj.get("client_rating"),
                    last_seen=proj.get("client_last_seen"),
                    reviews_count=int(proj.get("client_reviews_count") or 0),
                )
                proj["client_hiring_rate"] = cq["hiring_rate"]
                proj["client_quality"] = cq
            proj["updated_at"] = datetime.now().isoformat()
            self._save()
            return dict(proj)

    def update_projects_batch(self, updates_map: Dict[str, Dict[str, Any]]) -> int:
        """Atualiza vários projetos em lote com apenas uma gravação atômica em disco (Card 16.3)."""
        updated_count = 0
        now_iso = datetime.now().isoformat()
        with self._lock:
            projects = self._data.get("projects", {})
            for pid, updates in updates_map.items():
                proj = projects.get(str(pid))
                if not proj:
                    continue
                proj.update(updates)
                proj["updated_at"] = now_iso
                updated_count += 1
            if updated_count > 0:
                self._save()
        return updated_count

    def build_project_from_dict(self, pinfo: Dict[str, Any], project_id: str = "") -> Any:
        """Reconstrói um objeto Project completo a partir do registro salvo no banco (preservando frescor, skills e last_seen)."""
        from bot_99freelas.models.project import Project, ClientProfile

        pid = str(project_id or pinfo.get("id") or "")
        pub_dt = None
        raw_pub = pinfo.get("published_at")
        if isinstance(raw_pub, datetime):
            pub_dt = raw_pub
        elif isinstance(raw_pub, str) and raw_pub.strip():
            try:
                pub_dt = datetime.fromisoformat(raw_pub.strip())
            except Exception:
                pub_dt = None

        return Project(
            id=pid or "proj",
            url=pinfo.get("url") or f"https://www.99freelas.com.br/project/{pid}",
            title=pinfo.get("title") or "Projeto 99Freelas",
            description=pinfo.get("description") or pinfo.get("title") or "",
            category=pinfo.get("category") or "Web, Mobile e Software",
            budget_min=pinfo.get("budget_min"),
            budget_max=pinfo.get("budget_max"),
            proposals_count=int(pinfo.get("proposals_count") or 0),
            published_at=pub_dt,
            is_exclusive=bool(pinfo.get("is_exclusive", False)),
            skills_required=list(pinfo.get("skills_required") or []),
            client=ClientProfile(
                name=pinfo.get("client_name") or "Cliente",
                projects_published=int(pinfo.get("client_projects_published") or 0),
                projects_awarded=int(pinfo.get("client_projects_awarded") or 0),
                rating=pinfo.get("client_rating"),
                reviews_count=int(pinfo.get("client_reviews_count") or 0),
                last_seen=pinfo.get("client_last_seen") or None,
            ),
        )

    def record_proposal(
        self,
        project_id: str,
        price: float,
        delivery_days: int,
        proposal_text: str,
        status: str = "draft",
        style: str = "equilibrada",
        pricing_strategy: str = "",
        pricing_rationale: str = "",
    ) -> int:
        """Grava uma proposta gerada para o projeto com metadados de estilo e estratégia (Card 12.1 & 12.4)."""
        with self._lock:
            proposals = self._data.setdefault("proposals", [])
            prop_id = max((int(p.get("id") or 0) for p in proposals), default=0) + 1
            proj_info = self._data.get("projects", {}).get(str(project_id), {})
            active_strategy = pricing_strategy or str(self.get_search_config().get("pricing_strategy", "conquista"))
            proposals.append({
                "id": prop_id,
                "project_id": project_id,
                "price": price,
                "delivery_days": max(1, int(delivery_days or 1)),
                "proposal_text": proposal_text,
                "status": status,
                "style": style or "equilibrada",
                "pricing_strategy": active_strategy,
                "pricing_rationale": pricing_rationale or "",
                "initial_proposals_count": int(proj_info.get("proposals_count") or 0),
                "created_at": datetime.now().isoformat(),
            })
            self._save()
            return prop_id

    def get_today_connections_used(self) -> int:
        """Retorna o número de conexões gastas hoje."""
        with self._lock:
            today = date.today().isoformat()
            return self._data.setdefault("daily_connections", {}).get(today, 0)

    def increment_today_connections(self) -> int:
        """Registra o uso de uma conexão hoje."""
        with self._lock:
            today = date.today().isoformat()
            current = self._data.setdefault("daily_connections", {}).get(today, 0)
            self._data["daily_connections"][today] = current + 1
            self._save()
            return current + 1

    def set_proposal_dry_run(self, dry_run: bool) -> bool:
        """Atualiza e persiste o modo DRY-RUN/LIVE no banco para sobreviver a reinícios (Card 16.2)."""
        val = bool(dry_run)
        settings.PROPOSAL_DRY_RUN = val
        with self._lock:
            cfg = self._data.setdefault("search_config", {})
            cfg["proposal_dry_run"] = val
            self._save()
        return val

    def get_max_connections_per_day(self) -> int:
        """Retorna o limite diário configurável de propostas (prioriza painel, fallback .env)."""
        saved = self._data.get("search_config", {})
        val = saved.get("max_connections_per_day")
        if val is not None:
            try:
                return max(1, min(100, int(val)))
            except (TypeError, ValueError):
                pass
        return max(1, int(settings.MAX_CONNECTIONS_PER_DAY))

    def can_send_proposal_today(self) -> bool:
        """Verifica se ainda é permitido enviar proposta hoje conforme limite."""
        return self.get_today_connections_used() < self.get_max_connections_per_day()

    def get_auto_submit_config(self) -> Dict[str, Any]:
        """Retorna configuração dinâmica de Auto-Envio (prioriza painel/DB, fallback .env)."""
        saved = self._data.get("search_config", {})
        enabled = saved.get("auto_submit_enabled")
        if enabled is None:
            enabled = bool(settings.AUTO_SUBMIT_ENABLED)
        min_score = saved.get("auto_submit_min_score")
        if min_score is None:
            min_score = float(settings.AUTO_SUBMIT_MIN_SCORE)
        try:
            min_score = max(70.0, min(100.0, float(min_score)))
        except (TypeError, ValueError):
            min_score = 90.0
        return {
            "enabled": bool(enabled),
            "min_score": min_score,
        }

    def has_sent_proposal_for_project(self, project_id: str) -> bool:
        """Verifica se já existe proposta enviada para este projeto (proteção contra duplicidade)."""
        pid = str(project_id)
        for p in self._data.get("proposals", []):
            if str(p.get("project_id")) == pid and p.get("status") == "sent":
                return True
        proj = self._data.get("projects", {}).get(pid, {})
        return proj.get("status") == "proposal_sent"

    def find_pending_proposal_for_project(self, project_id: str) -> Optional[Dict[str, Any]]:
        """Retorna a proposta pendente existente para o projeto (evita duplicidade na fila)."""
        pid = str(project_id)
        for p in reversed(self._data.get("proposals", [])):
            if str(p.get("project_id")) == pid and p.get("status") == "pending_approval":
                return dict(p)
        return None

    def _enrich_proposal_item(self, prop: Dict[str, Any]) -> Dict[str, Any]:
        """Anexa metadados completos do projeto a um registro de proposta."""
        projects = self._data.get("projects", {})
        item = dict(prop)
        proj = projects.get(str(prop.get("project_id")), {})
        live_count = int(proj.get("proposals_count") or 0)
        init_count = int(prop.get("initial_proposals_count") if prop.get("initial_proposals_count") is not None else live_count)
        item["project_title"] = proj.get("title", "Projeto sem título")
        item["project_url"] = proj.get("url", "")
        item["project_description"] = proj.get("description", "")
        item["project_reasons"] = proj.get("reasons", "")
        item["ai_analysis"] = proj.get("ai_analysis")
        item["matched_tags"] = proj.get("matched_tags", [])
        item["skills_required"] = proj.get("skills_required", [])
        item["subcategory"] = proj.get("subcategory", "")
        item["experience_level"] = proj.get("experience_level", "")
        item["client_last_seen"] = proj.get("client_last_seen", "")
        item["client_projects_published"] = int(proj.get("client_projects_published") or 0)
        item["client_projects_awarded"] = int(proj.get("client_projects_awarded") or 0)
        item["client_hiring_rate"] = float(proj.get("client_hiring_rate") or 0.0)
        item["client_rating"] = proj.get("client_rating")
        item["client_reviews_count"] = int(proj.get("client_reviews_count") or 0)
        if proj.get("client_quality"):
            item["client_quality"] = proj.get("client_quality")
        else:
            from bot_99freelas.models.project import compute_client_quality_badge
            item["client_quality"] = compute_client_quality_badge(
                projects_published=item["client_projects_published"],
                projects_awarded=item["client_projects_awarded"],
                rating=item["client_rating"],
                last_seen=item["client_last_seen"],
                reviews_count=item["client_reviews_count"],
            )
        item["enriched"] = bool(proj.get("enriched", False))
        item["published_at"] = proj.get("published_at")
        item["is_exclusive"] = bool(proj.get("is_exclusive", False))
        item["client_name"] = proj.get("client_name", "Cliente")
        item["score"] = proj.get("score", 0.0)
        item["budget_min"] = proj.get("budget_min")
        item["budget_max"] = proj.get("budget_max")
        item["proposals_count"] = live_count
        item["initial_proposals_count"] = init_count
        item["proposals_delta"] = max(0, live_count - init_count)
        return item

    def get_pending_proposals(self) -> List[Dict[str, Any]]:
        """Retorna todas as propostas que aguardam aprovação humana com dados do projeto."""
        proposals = self._data.get("proposals", [])
        pending = []
        for prop in reversed(proposals):
            if prop.get("status") == "pending_approval":
                pending.append(self._enrich_proposal_item(prop))
        return pending

    def get_proposals_history(self, status_filter: Optional[str] = None) -> List[Dict[str, Any]]:
        """Retorna histórico de propostas enriquecidas filtrado por status (sent/accepted/rejected/all)."""
        proposals = self._data.get("proposals", [])
        results: List[Dict[str, Any]] = []
        for prop in reversed(proposals):
            st = str(prop.get("status") or "")
            if status_filter == "sent" and st not in ("sent", "accepted", "completed", "canceled"):
                continue
            elif status_filter == "rejected" and st != "rejected":
                continue
            elif status_filter == "pending" and st != "pending_approval":
                continue
            results.append(self._enrich_proposal_item(prop))
        return results

    def cleanup_saturated_pending_proposals(self, max_proposals: Optional[int] = None) -> Dict[str, Any]:
        """Descarta propostas pendentes cujos projetos já estouraram o limite de concorrência."""
        with self._lock:
            limit = int(max_proposals) if max_proposals is not None else int(self.get_search_config().get("max_proposals", settings.MAX_PROPOSALS))
            projects = self._data.get("projects", {})
            removed_ids: List[int] = []
            now_iso = datetime.now().isoformat()
            for p in self._data.get("proposals", []):
                if p.get("status") != "pending_approval":
                    continue
                proj = projects.get(str(p.get("project_id")), {})
                if int(proj.get("proposals_count") or 0) > limit:
                    p["status"] = "rejected"
                    p["rejected_at"] = now_iso
                    p["rejection_reason"] = f"Concorrência saturada ({proj.get('proposals_count')} > {limit} propostas)"
                    removed_ids.append(int(p.get("id")))
            if removed_ids:
                self._save()
            return {"removed_count": len(removed_ids), "removed_ids": removed_ids, "max_proposals": limit}

    def update_proposal_text(
        self,
        prop_id: int,
        new_text: str,
        price: Optional[float] = None,
        delivery_days: Optional[int] = None,
        style: Optional[str] = None,
    ) -> Tuple[bool, str]:
        """Atualiza o texto, preço, prazo e/ou estilo de uma proposta pendente (Card 11.3 & 12.4)."""
        with self._lock:
            proposals = self._data.get("proposals", [])
            for p in proposals:
                if p.get("id") == prop_id:
                    p["proposal_text"] = new_text.strip()
                    if price is not None and price > 0:
                        p["price"] = round(float(price), 2)
                    if delivery_days is not None:
                        try:
                            p["delivery_days"] = max(1, min(180, int(delivery_days)))
                        except (TypeError, ValueError):
                            pass
                    if style:
                        p["style"] = str(style).strip().lower()
                    p["updated_at"] = datetime.now().isoformat()
                    self._save()
                    return True, f"Proposta #{prop_id} salva com sucesso."
            return False, f"Proposta #{prop_id} não encontrada."

    def update_proposal_delivery_days(self, prop_id: int, new_days: int) -> Tuple[bool, str, Optional[int]]:
        """Atualiza o prazo em dias úteis de uma proposta pendente (Card 11.3)."""
        try:
            clean_days = max(1, min(180, int(new_days)))
        except (TypeError, ValueError):
            return False, "Prazo inválido informado.", None
        with self._lock:
            for p in self._data.get("proposals", []):
                if p.get("id") == prop_id:
                    if p.get("status") != "pending_approval":
                        return False, f"Proposta #{prop_id} não está pendente (status: {p.get('status')}).", None
                    p["delivery_days"] = clean_days
                    p["updated_at"] = datetime.now().isoformat()
                    self._save()
                    return True, f"Prazo da proposta #{prop_id} ajustado para {clean_days} dia(s) úteis.", clean_days
            return False, f"Proposta #{prop_id} não encontrada.", None

    def update_proposal_price(self, prop_id: int, new_price: float) -> Tuple[bool, str, Optional[float]]:
        """Atualiza o valor de uma proposta pendente respeitando piso mínimo de R$ 50,00 (Card 10.4)."""
        try:
            clean_price = round(float(new_price), 2)
        except (TypeError, ValueError):
            return False, "Valor inválido informado.", None
        if clean_price < 50.0:
            clean_price = 50.0
        with self._lock:
            proposals = self._data.get("proposals", [])
            for p in proposals:
                if p.get("id") == prop_id:
                    if p.get("status") != "pending_approval":
                        return False, f"Proposta #{prop_id} não está pendente (status: {p.get('status')}).", None
                    p["price"] = clean_price
                    p["updated_at"] = datetime.now().isoformat()
                    self._save()
                    return True, f"Valor da proposta #{prop_id} ajustado para R$ {clean_price:.2f}.", clean_price
            return False, f"Proposta #{prop_id} não encontrada.", None

    def approve_proposal(
        self,
        prop_id: int,
        edited_text: Optional[str] = None,
        price: Optional[float] = None,
        dispatch: bool = True,
        auto_submitted: bool = False,
        delivery_days: Optional[int] = None,
    ) -> Tuple[bool, str]:
        """Aprova e despacha a proposta pendente com trava atômica anti-duplicidade (Card 6.2, 7.4, 11.3 & 16.2)."""
        with self._lock:
            max_conns = self.get_max_connections_per_day()
            if not self.can_send_proposal_today():
                return False, f"Limite diário de {max_conns} conexões atingido."

            proposals = self._data.get("proposals", [])
            target = None
            for p in proposals:
                if p.get("id") == prop_id:
                    target = p
                    break

            if not target:
                return False, f"Proposta #{prop_id} não encontrada."

            if target.get("status") != "pending_approval":
                return False, f"Proposta #{prop_id} não está pendente de aprovação (status atual: {target.get('status')})."

            final_text = edited_text.strip() if edited_text else target.get("proposal_text", "")
            final_price = float(price) if (price is not None and price > 0) else float(target.get("price", 0.0))
            if delivery_days is not None:
                try:
                    final_days = max(1, min(180, int(delivery_days)))
                except (TypeError, ValueError):
                    final_days = int(target.get("delivery_days", 2))
            else:
                final_days = max(1, int(target.get("delivery_days", 2)))

            proj_id = str(target.get("project_id", ""))
            proj_info = dict(self._data.get("projects", {}).get(proj_id, {}))

            # Marca como 'submitting' sob lock para bloquear envios concorrentes/duplo clique
            target["status"] = "submitting"

        simulated = settings.PROPOSAL_DRY_RUN
        submission_msg = "Aprovada localmente."

        if dispatch:
            try:
                from bot_99freelas.proposals.generator import GeneratedProposal
                from bot_99freelas.crawler.submitter import proposal_submitter

                proj_obj = self.build_project_from_dict(proj_info, project_id=proj_id or f"prop-{prop_id}")
                prop_obj = GeneratedProposal(
                    text=final_text,
                    price=final_price,
                    delivery_days=final_days,
                    summary_hook="Aprovação humana",
                    scope_protection_clause="Escopo aprovado",
                )
                sub_res = proposal_submitter.submit(proj_obj, prop_obj, increment_connection=False)
                if not sub_res.success:
                    with self._lock:
                        target["status"] = "pending_approval"
                    return False, f"Falha ao enviar proposta #{prop_id} no 99Freelas: {sub_res.message}"
                simulated = sub_res.simulated
                submission_msg = sub_res.message
            except Exception as e:
                with self._lock:
                    target["status"] = "pending_approval"
                return False, f"Falha ao enviar proposta #{prop_id} no 99Freelas: {e}"

        with self._lock:
            target["proposal_text"] = final_text
            target["price"] = final_price
            target["delivery_days"] = final_days
            target["status"] = "sent"
            target["simulated"] = simulated
            target["auto_submitted"] = bool(auto_submitted)
            target["submission_message"] = submission_msg
            target["approved_at"] = datetime.now().isoformat()

            if proj_id and proj_id in self._data.get("projects", {}):
                self._data["projects"][proj_id]["status"] = "proposal_sent"

            today = date.today().isoformat()
            conns = self._data.setdefault("daily_connections", {})
            conns[today] = int(conns.get(today, 0)) + 1
            used_now = conns[today]
            self._save()

        mode_label = "[DRY-RUN]" if simulated else "[ENVIO LIVE]"
        origin_label = " [AUTO ≥90%]" if auto_submitted else ""
        return (
            True,
            f"Proposta #{prop_id} aprovada com sucesso! {mode_label}{origin_label} "
            f"Conexão debitada ({used_now}/{max_conns}).",
        )

    def get_search_config(self) -> Dict[str, Any]:
        """Retorna as configurações ativas de busca e filtros, mesclando DB e defaults do config."""
        saved = self._data.get("search_config", {})

        target_kw = saved.get("target_keywords")
        if target_kw is None:
            target_kw = [k.strip() for k in settings.TARGET_KEYWORDS.split(",") if k.strip()]

        blacklist_kw = saved.get("blacklist_keywords")
        if blacklist_kw is None:
            blacklist_kw = [k.strip() for k in settings.BLACKLIST_KEYWORDS.split(",") if k.strip()]

        categories = saved.get("categories")
        if categories is None:
            categories = [c.strip() for c in settings.SEARCH_CATEGORIES.split(",") if c.strip()]

        search_queries = saved.get("search_queries")
        if search_queries is None:
            search_queries = ["python", "automacao", "api"]

        sort_order = str(saved.get("sort_order", "mais-recentes") or "mais-recentes").strip()
        try:
            pages_to_scan = max(1, min(5, int(saved.get("pages_to_scan", 2))))
        except (ValueError, TypeError):
            pages_to_scan = 2

        pricing_strategy = str(saved.get("pricing_strategy", "conquista") or "conquista").strip().lower()
        if pricing_strategy not in ("conquista", "equilibrado", "premium"):
            pricing_strategy = "conquista"
        try:
            followup_hours = max(4, min(168, int(saved.get("followup_hours", 24))))
        except (TypeError, ValueError):
            followup_hours = 24

        auto_cfg = self.get_auto_submit_config()
        return {
            "target_keywords": target_kw,
            "blacklist_keywords": blacklist_kw,
            "categories": categories,
            "search_queries": search_queries,
            "sort_order": sort_order,
            "pages_to_scan": pages_to_scan,
            "max_proposals": int(saved.get("max_proposals", settings.MAX_PROPOSALS)),
            "min_budget": float(saved.get("min_budget", settings.MIN_BUDGET)),
            "max_connections_per_day": self.get_max_connections_per_day(),
            "auto_submit_enabled": auto_cfg["enabled"],
            "auto_submit_min_score": auto_cfg["min_score"],
            "pricing_strategy": pricing_strategy,
            "followup_hours": followup_hours,
            "skip_exclusive_projects": bool(saved.get("skip_exclusive_projects", False)),
            "ab_style_testing": bool(saved.get("ab_style_testing", True)),
        }

    def save_search_config(self, new_config: Dict[str, Any]) -> Dict[str, Any]:
        """Salva novas configurações dinâmicas de busca no banco local (Card 6.3 & Card 8.1)."""
        current = self.get_search_config()
        if "target_keywords" in new_config:
            val = new_config["target_keywords"]
            current["target_keywords"] = [k.strip() for k in val.split(",") if k.strip()] if isinstance(val, str) else list(val)

        if "blacklist_keywords" in new_config:
            val = new_config["blacklist_keywords"]
            current["blacklist_keywords"] = [k.strip() for k in val.split(",") if k.strip()] if isinstance(val, str) else list(val)

        if "categories" in new_config:
            val = new_config["categories"]
            current["categories"] = [c.strip() for c in val.split(",") if c.strip()] if isinstance(val, str) else list(val)

        if "search_queries" in new_config:
            val = new_config["search_queries"]
            current["search_queries"] = [q.strip() for q in val.split(",") if q.strip()] if isinstance(val, str) else list(val)

        if "sort_order" in new_config:
            val = str(new_config["sort_order"] or "").strip()
            if val in ("mais-recentes", "relevancia"):
                current["sort_order"] = val

        if "pages_to_scan" in new_config:
            try:
                current["pages_to_scan"] = max(1, min(5, int(new_config["pages_to_scan"])))
            except (ValueError, TypeError):
                pass

        if "max_proposals" in new_config:
            try:
                current["max_proposals"] = int(new_config["max_proposals"])
            except (ValueError, TypeError):
                pass

        if "min_budget" in new_config:
            try:
                current["min_budget"] = float(new_config["min_budget"])
            except (ValueError, TypeError):
                pass

        if "max_connections_per_day" in new_config:
            try:
                current["max_connections_per_day"] = max(1, min(100, int(new_config["max_connections_per_day"])))
            except (TypeError, ValueError):
                pass

        if "auto_submit_enabled" in new_config:
            val = new_config["auto_submit_enabled"]
            current["auto_submit_enabled"] = (
                val.lower() in ("true", "1", "yes", "on") if isinstance(val, str) else bool(val)
            )

        if "auto_submit_min_score" in new_config:
            try:
                current["auto_submit_min_score"] = max(70.0, min(100.0, float(new_config["auto_submit_min_score"])))
            except (TypeError, ValueError):
                pass

        if "pricing_strategy" in new_config:
            val = str(new_config["pricing_strategy"] or "").strip().lower()
            if val in ("conquista", "equilibrado", "premium"):
                current["pricing_strategy"] = val

        if "followup_hours" in new_config:
            try:
                current["followup_hours"] = max(4, min(168, int(new_config["followup_hours"])))
            except (TypeError, ValueError):
                pass

        if "skip_exclusive_projects" in new_config:
            val = new_config["skip_exclusive_projects"]
            current["skip_exclusive_projects"] = (
                val.lower() in ("true", "1", "yes", "on") if isinstance(val, str) else bool(val)
            )

        if "ab_style_testing" in new_config:
            val = new_config["ab_style_testing"]
            current["ab_style_testing"] = (
                val.lower() in ("true", "1", "yes", "on") if isinstance(val, str) else bool(val)
            )

        with self._lock:
            existing_saved = self._data.get("search_config", {})
            if "proposal_dry_run" in existing_saved and "proposal_dry_run" not in new_config:
                current["proposal_dry_run"] = existing_saved["proposal_dry_run"]
            self._data["search_config"] = current
            self._save()
        return current

    def get_freelancer_profile(self) -> Dict[str, Any]:
        """Retorna o perfil e portfólio real do freelancer injetado nos prompts do Gemini (Card 10.2 & 15.2)."""
        saved = self._data.get("freelancer_profile", {})
        defaults = {
            "name": "Gabriel Barbosa",
            "headline": "Desenvolvedor Full-Stack (Python, TypeScript, Java) | Automação, Bots, Agentes de IA & QA/UX",
            "bio": (
                "Desenvolvedor Full-Stack focado em soluções rápidas, código limpo, automações, agentes de IA e garantia de qualidade (QA/UX). "
                "Experiência em Python, FastAPI, React / React Native (Expo), Java, bots (WhatsApp/Telegram), integração de APIs/webhooks, "
                "LLMs (Google Gemini), web scraping (Playwright/Selenium) e testes automatizados (pytest/Playwright)."
            ),
            "skills": (
                "Python, FastAPI, Automação, APIs REST, Bots Telegram/WhatsApp, Agentes de IA (Gemini/LLMs), "
                "QA & UX (Testes, Relatórios de Bugs, Pytest, Playwright), React, React Native/Expo, TypeScript, Java, Docker"
            ),
            "portfolio_cases": (
                "- App Mobile Offline-First com Visão Computacional (YOLO) e backend FastAPI desenvolvido em squad ágil (125+ commits, login OTP 2FA, QA/UX em dispositivos físicos Android/iOS).\n"
                "- Sistema de Automação e Atendimento 24/7 com IA Gemini, painel web, webhooks WhatsApp, controle bidirecional via Telegram e 27 módulos de testes automatizados (pytest).\n"
                "- Aplicações web (InovaMed em React e ferramenta OSINT em Python/JS), integrações de APIs/webhooks e relatórios estruturados de QA/UX com causa raiz."
            ),
            "portfolio_url": "https://gabriel-repositorio-iota.vercel.app",
            "github_url": "https://github.com/GabrielBarbosa21",
            "differentials": "Comunicação clara e rápida, entrega testada em etapas, código organizado e 7 dias de suporte pós-entrega.",
            "tone_of_voice": "Consultivo, direto, humano e confiante (sem clichês de robô).",
        }
        return {**defaults, **{k: v for k, v in saved.items() if v is not None}}

    def save_freelancer_profile(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        """Persiste o perfil e portfólio pessoal do freelancer."""
        with self._lock:
            current = self.get_freelancer_profile()
            for key in ("name", "headline", "bio", "skills", "portfolio_cases", "portfolio_url", "github_url", "differentials", "tone_of_voice"):
                if key in updates and updates[key] is not None:
                    current[key] = str(updates[key]).strip()
            self._data["freelancer_profile"] = current
            self._save()
            return current

    def reject_proposal(self, prop_id: int, reason: Optional[str] = None) -> Tuple[bool, str]:
        """Descarta uma proposta pendente sem debitar conexões."""
        with self._lock:
            proposals = self._data.get("proposals", [])
            target = None
            for p in proposals:
                if p.get("id") == prop_id:
                    target = p
                    break

            if not target:
                return False, f"Proposta #{prop_id} não encontrada."

            target["status"] = "rejected"
            target["rejected_at"] = datetime.now().isoformat()
            if reason:
                target["rejection_reason"] = reason

            self._save()
            return True, f"Proposta #{prop_id} descartada sem gasto de conexão."

    def update_proposal_rejection_reason(self, prop_id: int, reason: str) -> Tuple[bool, str]:
        """Atualiza o motivo de descarte de uma proposta (alimenta o aprendizado few-shot do Gemini - Card 14.3)."""
        clean_reason = (reason or "").strip()
        if not clean_reason:
            return False, "Motivo de descarte vazio."
        with self._lock:
            for p in self._data.get("proposals", []):
                if p.get("id") == prop_id:
                    p["rejection_reason"] = clean_reason
                    p["status"] = "rejected"
                    p.setdefault("rejected_at", datetime.now().isoformat())
                    self._save()
                    return True, f"Motivo registrado para Proposta #{prop_id}: {clean_reason}"
            return False, f"Proposta #{prop_id} não encontrada."

    def get_learning_examples(self, max_approved: int = 5, max_rejected: int = 5) -> Dict[str, List[Dict[str, Any]]]:
        """Coleta os últimos projetos aprovados/enviados e descartados manualmente para few-shot no Gemini (Card 14.3)."""
        with self._lock:
            projects = self._data.get("projects", {})
            proposals = list(self._data.get("proposals", []))

            approved_examples: List[Dict[str, Any]] = []
            rejected_examples: List[Dict[str, Any]] = []
            seen_app_pids = set()
            seen_rej_pids = set()

            for prop in reversed(proposals):
                pid = str(prop.get("project_id") or "")
                proj = projects.get(pid, {})
                title = (proj.get("title") or "").strip()
                if not title:
                    continue

                st = str(prop.get("status") or "").lower()
                if st in ("sent", "accepted", "completed") and len(approved_examples) < max_approved:
                    if pid in seen_app_pids:
                        continue
                    seen_app_pids.add(pid)
                    approved_examples.append({
                        "project_id": pid,
                        "title": title,
                        "category": proj.get("category") or "",
                        "budget_min": proj.get("budget_min"),
                        "budget_max": proj.get("budget_max"),
                        "price": prop.get("price"),
                        "proposals_count": int(proj.get("proposals_count") or 0),
                        "matched_tags": list(proj.get("matched_tags") or [])[:5],
                        "score": proj.get("score"),
                    })
                elif st == "rejected" and len(rejected_examples) < max_rejected:
                    reason = str(prop.get("rejection_reason") or "").strip()
                    # Ignora limpezas automáticas por saturação de concorrência — foca em descartes manuais reais
                    if reason.lower().startswith("concorrência saturada"):
                        continue
                    if pid in seen_rej_pids:
                        continue
                    seen_rej_pids.add(pid)
                    rejected_examples.append({
                        "project_id": pid,
                        "title": title,
                        "category": proj.get("category") or "",
                        "budget_min": proj.get("budget_min"),
                        "budget_max": proj.get("budget_max"),
                        "price": prop.get("price"),
                        "proposals_count": int(proj.get("proposals_count") or 0),
                        "matched_tags": list(proj.get("matched_tags") or [])[:5],
                        "rejection_reason": reason or "Descartado manualmente pelo freelancer",
                    })

                if len(approved_examples) >= max_approved and len(rejected_examples) >= max_rejected:
                    break

            return {
                "approved": approved_examples,
                "rejected": rejected_examples,
            }

    def get_hourly_metrics(self) -> Dict[str, Any]:
        """Calcula métricas das últimas horas e consolida estatísticas para o relatório executivo (Card 6.6)."""
        now = datetime.now()
        projects = self._data.get("projects", {})
        proposals = self._data.get("proposals", [])

        last_hour_projects = 0
        last_hour_rejected = 0
        last_hour_approved = 0
        rejection_reasons: Dict[str, int] = {}

        for p in projects.values():
            first_seen = p.get("first_seen_at")
            if first_seen:
                try:
                    dt = datetime.fromisoformat(first_seen)
                    delta_seconds = (now - dt).total_seconds()
                    if delta_seconds <= 3600:
                        last_hour_projects += 1
                        if p.get("status") == "rejected":
                            last_hour_rejected += 1
                            for r in p.get("reasons", "").split(";"):
                                r = r.strip()
                                if r:
                                    rejection_reasons[r] = rejection_reasons.get(r, 0) + 1
                        else:
                            last_hour_approved += 1
                except Exception:
                    pass

        pending_count = len(self.get_pending_proposals())
        used_connections = self.get_today_connections_used()
        remaining_connections = max(0, self.get_max_connections_per_day() - used_connections)

        top_rejections = sorted(rejection_reasons.items(), key=lambda x: x[1], reverse=True)[:3]

        return {
            "period": "Última 1 hora",
            "projects_scanned": last_hour_projects,
            "projects_approved": last_hour_approved,
            "projects_rejected": last_hour_rejected,
            "top_rejection_reasons": top_rejections,
            "pending_proposals": pending_count,
            "connections_used_today": used_connections,
            "connections_remaining": remaining_connections,
            "total_projects_stored": len(projects),
            "total_proposals_stored": len(proposals),
        }


db = Database()
