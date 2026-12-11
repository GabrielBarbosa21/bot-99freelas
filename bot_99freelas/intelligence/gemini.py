"""Integração com Google Gemini AI para triagem avançada de projetos e atendimento a clientes."""

import os
import json
import logging
import urllib.request
import urllib.error
from typing import Optional, Dict, Any, List, TYPE_CHECKING

from bot_99freelas.config import BASE_DIR, settings
from bot_99freelas.models.project import Project

if TYPE_CHECKING:
    from bot_99freelas.chat.models import ChatMessage

logger = logging.getLogger("GeminiAI")


CONFIG_AI_FILE = settings.get_data_dir() / "gemini_config.json"

DEPRECATED_MODELS = {"gemini-3.5-flash-lite"}


class GeminiService:
    """Serviço de inteligência artificial com modelos Google Gemini (Gemini 2.5 Flash Lite / Flash)."""

    FALLBACK_MODELS = [
        ("v1beta", "gemini-2.5-flash-lite"),
        ("v1beta", "gemini-2.5-flash"),
        ("v1beta", "gemini-flash-lite-latest"),
        ("v1beta", "gemini-2.0-flash"),
    ]

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.model: str = ""
        self.api_version: str = "v1beta"
        self.last_error: str = ""

        if api_key is not None:
            self._api_key = api_key
        else:
            self._api_key = os.getenv("GEMINI_API_KEY") or settings.GEMINI_API_KEY or ""
            self._load_persisted_config()

        if model:
            self.model = model
        elif not self.model or self.model in DEPRECATED_MODELS:
            env_model = (os.getenv("GEMINI_MODEL") or settings.GEMINI_MODEL or "").strip()
            if env_model and env_model not in DEPRECATED_MODELS:
                self.model = env_model
            else:
                self.model = "gemini-2.5-flash-lite"

    def _load_persisted_config(self) -> None:
        """Carrega configuração de IA salva em disco se existir."""
        if CONFIG_AI_FILE.exists():
            try:
                with open(CONFIG_AI_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if not self._api_key and data.get("api_key"):
                        self._api_key = data["api_key"]
                    if data.get("model"):
                        self.model = data["model"]
                    if data.get("api_version"):
                        self.api_version = data["api_version"]
            except Exception:
                pass

    def is_configured(self) -> bool:
        """Verifica se a chave da API do Gemini está presente."""
        key = self.get_api_key()
        return bool(key and key.strip())

    def get_api_key(self) -> str:
        """Retorna a chave da API corrente."""
        if self._api_key is not None:
            return self._api_key
        return os.getenv("GEMINI_API_KEY") or settings.GEMINI_API_KEY or ""

    def auto_discover_model(self, api_key: str) -> Optional[str]:
        """Consulta o Google ListModels para descobrir os modelos suportados por esta chave."""
        for ver in ["v1beta", "v1"]:
            url = f"https://generativelanguage.googleapis.com/{ver}/models?key={api_key}"
            try:
                req = urllib.request.Request(url, headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=8) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    models = data.get("models", [])
                    available = [
                        m.get("name", "").replace("models/", "")
                        for m in models
                        if "generateContent" in m.get("supportedGenerationMethods", [])
                    ]
                    # Ordem de preferência de modelos rápidos e estáveis
                    for preferred in [
                        "gemini-2.5-flash-lite",
                        "gemini-2.5-flash",
                        "gemini-flash-lite-latest",
                        "gemini-2.0-flash",
                        "gemini-3.5-flash-lite",
                    ]:
                        if preferred in available:
                            self.model = preferred
                            self.api_version = ver
                            logger.info(f"Modelo Gemini detectado automaticamente: {preferred} ({ver})")
                            return preferred
                    if available:
                        self.model = available[0]
                        self.api_version = ver
                        return available[0]
            except Exception as e:
                logger.debug(f"Erro ao listar modelos no {ver}: {e}")
        return None

    def set_api_key(self, key: str, model: Optional[str] = None) -> None:
        """Define e atualiza a chave da API em tempo de execução e persiste em disco."""
        self._api_key = key.strip()
        os.environ["GEMINI_API_KEY"] = self._api_key

        # Tenta auto-descoberta se nenhum modelo específico foi forçado
        if not model or model in ("auto", "gemini-1.5-flash"):
            discovered = self.auto_discover_model(self._api_key)
            if not discovered and model:
                self.model = model.strip()
        elif model:
            self.model = model.strip()

        os.environ["GEMINI_MODEL"] = self.model
        self.last_error = ""

        # Persiste em data/gemini_config.json
        try:
            CONFIG_AI_FILE.parent.mkdir(parents=True, exist_ok=True)
            with open(CONFIG_AI_FILE, "w", encoding="utf-8") as f:
                json.dump({
                    "api_key": self._api_key,
                    "model": self.model,
                    "api_version": self.api_version
                }, f, indent=2)
        except Exception:
            pass

    def call_gemini(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        json_mode: bool = False,
        timeout: int = 20,
    ) -> Optional[str]:
        """Executa chamada HTTP direta para a API do Google Gemini com fallback seguro e auto-recuperação."""
        api_key = self.get_api_key()
        if not api_key:
            self.last_error = "Nenhuma chave da API Gemini configurada."
            return None

        # Monta lista de tentativas: o modelo atual primeiro, depois fallbacks
        attempts = [(self.api_version, self.model)]
        for ver, mod in self.FALLBACK_MODELS:
            if (ver, mod) not in attempts:
                attempts.append((ver, mod))

        # Se houver system instruction, combina no prompt para compatibilidade total universal
        final_prompt = prompt
        if system_instruction:
            final_prompt = f"### INSTRUÇÃO DO SISTEMA:\n{system_instruction}\n\n### SOLICITAÇÃO:\n{prompt}"

        payload: Dict[str, Any] = {
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": final_prompt}],
                }
            ],
            "generationConfig": {
                "temperature": 0.2 if json_mode else 0.7,
                "maxOutputTokens": 4096,
            },
        }

        if json_mode:
            payload["generationConfig"]["responseMimeType"] = "application/json"

        data = json.dumps(payload).encode("utf-8")
        had_transient_error = False

        for ver, mod in attempts:
            url = f"https://generativelanguage.googleapis.com/{ver}/models/{mod}:generateContent?key={api_key}"
            req = urllib.request.Request(
                url,
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST",
            )

            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    res_data = json.loads(resp.read().decode("utf-8"))
                    candidates = res_data.get("candidates", [])
                    if candidates:
                        cand = candidates[0]
                        finish_reason = str(cand.get("finishReason") or "").upper()
                        content = cand.get("content", {})
                        parts = content.get("parts", [])
                        text_chunks = [
                            p.get("text", "")
                            for p in parts
                            if isinstance(p, dict) and p.get("text") and not p.get("thought")
                        ]
                        combined_text = "".join(text_chunks).strip()
                        if finish_reason == "MAX_TOKENS":
                            self.last_error = f"Resposta truncada por MAX_TOKENS no modelo {mod}."
                            logger.warning(f"⚠️ {self.last_error} Tentando próximo fallback...")
                            had_transient_error = True
                            continue
                        if combined_text:
                            self.last_error = ""
                            # Atualiza modelo fixado apenas se o anterior não era o atual e não houve erro transitório
                            if (self.model != mod or self.api_version != ver) and not had_transient_error:
                                self.model = mod
                                self.api_version = ver
                                self.set_api_key(api_key, mod)
                            return combined_text
            except urllib.error.HTTPError as e:
                err_msg = ""
                try:
                    err_data = json.loads(e.read().decode("utf-8"))
                    err_msg = err_data.get("error", {}).get("message", e.reason)
                except Exception:
                    err_msg = str(e.reason)
                self.last_error = f"Erro HTTP {e.code}: {err_msg}"
                # Em 404 (modelo inexistente) ou sobrecarga temporária (429/500/502/503/504), tenta próximo fallback!
                if e.code in (404, 429, 500, 502, 503, 504):
                    if e.code != 404:
                        had_transient_error = True
                    logger.info(f"Modelo {mod} ({ver}) retornou HTTP {e.code}, tentando próximo fallback...")
                    continue
                else:
                    logger.warning(f"Erro HTTP ao chamar Gemini ({e.code}): {err_msg}")
                    break
            except Exception as e:
                self.last_error = f"Exceção: {str(e)}"
                logger.warning(f"Exceção na comunicação com Gemini: {e}")
                break

        return None

    @staticmethod
    def _get_profile_prompt_block() -> str:
        """Formata o perfil e portfólio real do freelancer cadastrado no banco para injeção nos prompts."""
        try:
            from bot_99freelas.storage.db import db
            prof = db.get_freelancer_profile()
        except Exception:
            return ""
        parts = []
        if prof.get("name"):
            parts.append(f"Nome do Freelancer: {prof['name']}")
        if prof.get("headline"):
            parts.append(f"Especialidade: {prof['headline']}")
        if prof.get("bio"):
            parts.append(f"Resumo Profissional: {prof['bio']}")
        if prof.get("skills"):
            parts.append(f"Principais Skills: {prof['skills']}")
        if prof.get("portfolio_cases"):
            parts.append(f"Cases Reais / Portfólio:\n{prof['portfolio_cases']}")
        if prof.get("portfolio_url"):
            parts.append(f"Site Portfólio: {prof['portfolio_url']}")
        if prof.get("github_url"):
            parts.append(f"GitHub: {prof['github_url']}")
        if prof.get("differentials"):
            parts.append(f"Diferenciais: {prof['differentials']}")
        if prof.get("tone_of_voice"):
            parts.append(f"Tom de Voz Preferido: {prof['tone_of_voice']}")
        return "\n".join(parts)

    @staticmethod
    def _get_few_shot_learning_block(max_approved: int = 5, max_rejected: int = 5) -> str:
        """Monta bloco few-shot com os últimos projetos aprovados/enviados e descartados manualmente (Card 14.3)."""
        try:
            from bot_99freelas.storage.db import db
            examples = db.get_learning_examples(max_approved=max_approved, max_rejected=max_rejected)
        except Exception:
            return ""

        approved = examples.get("approved") or []
        rejected = examples.get("rejected") or []
        if not approved and not rejected:
            return ""

        def _fmt_budget(it: Dict[str, Any]) -> str:
            bmin, bmax = it.get("budget_min"), it.get("budget_max")
            if bmin and bmax and bmin != bmax:
                return f"R$ {float(bmin):.0f}-{float(bmax):.0f}"
            if bmin or bmax:
                return f"R$ {float(bmin or bmax):.0f}"
            return "A combinar"

        lines = [
            "### HISTÓRICO REAL DE DECISÕES DO FREELANCER (APRENDIZADO FEW-SHOT):",
            "Use estas decisões reais recentes para calibrar seu critério de aprovação e score:",
        ]
        if approved:
            lines.append("✅ Projetos APROVADOS/ENVIADOS recentemente pelo freelancer (priorize perfis semelhantes):")
            for ex in approved:
                tags = f" | Tags: {', '.join(ex['matched_tags'])}" if ex.get("matched_tags") else ""
                lines.append(
                    f'- "{ex["title"]}" (Orçamento: {_fmt_budget(ex)}, Concorrência: {ex.get("proposals_count", 0)} prop.{tags})'
                )
        if rejected:
            lines.append("❌ Projetos DESCARTADOS manualmente pelo freelancer (reduza score/rejeite perfis semelhantes):")
            for ex in rejected:
                reason = ex.get("rejection_reason") or "Descartado manualmente"
                lines.append(
                    f'- "{ex["title"]}" (Orçamento: {_fmt_budget(ex)}, Motivo do descarte: {reason})'
                )
        return "\n".join(lines)

    def evaluate_project(self, project: Project) -> Optional[Dict[str, Any]]:
        """Avalia cirurgicamente a viabilidade, complexidade e atratividade do projeto com IA."""
        if not self.is_configured():
            return None

        profile_block = self._get_profile_prompt_block()
        few_shot_block = self._get_few_shot_learning_block(max_approved=5, max_rejected=5)
        few_shot_section = f"\n\n{few_shot_block}\n" if few_shot_block else "\n"
        system_prompt = (
            "Você é um Engenheiro de Software Sênior e Especialista em Bids Freelance no 99Freelas.\n"
            f"Perfil real do freelancer que você representa:\n{profile_block}"
            f"{few_shot_section}\n"
            "Analise a solicitação do cliente com visão crítica:\n"
            "1. O projeto tem alta afinidade com as skills e cases reais do freelancer?\n"
            "2. O orçamento é compatível com a complexidade demandada?\n"
            "3. Há pegadinhas ou armadilhas de escopo ('sistema igual uber/ifood por 100 reais')?\n"
            "4. Vale a pena investir uma conexão diária do freelancer neste projeto?\n"
            "5. REJEIÇÃO ESTRITA FORA DE ESCOPO: Se o projeto NÃO for de desenvolvimento de software, automação, bot, scraping, API, dados, IA aplicada ou web/app "
            "(ex.: design 3D/interiores, edição de vídeo, tráfego pago/Meta Ads, envelopamento, contabilidade ou emissão manual de nota fiscal, atendimento humano de WhatsApp, tradução, redação, TCC), "
            "retorne OBRIGATORIAMENTE accepted=false e score <= 25.\n\n"
            "Responda estritamente em formato JSON com o seguinte esquema:\n"
            "{\n"
            '  "accepted": true/false,\n'
            '  "score": float de 0 a 100,\n'
            '  "reason": "motivo conciso de 1 frase explicando a decisão",\n'
            '  "technical_angle": "melhor gancho técnico e qual case do portfólio citar para o cliente",\n'
            '  "complexity": "simples" | "media" | "alta",\n'
            '  "estimated_hours": float realista de horas (ex: 3.0, 8.0, 16.0),\n'
            '  "suggested_delivery_days": int realista de dias úteis (ex: 1, 3, 5),\n'
            '  "risks": ["lista de riscos identificados"]\n'
            "}"
        )

        skills_str = ", ".join(project.skills_required) if project.skills_required else "Não especificadas"
        user_prompt = (
            f"Projeto: '{project.title}'\n"
            f"Habilidades Pedidas: {skills_str}\n"
            f"Descrição Completa: {project.description}\n"
            f"Orçamento Informado: R$ {project.budget_min or 0:.2f} a R$ {project.budget_max or 0:.2f}\n"
            f"Propostas Concorrentes já enviadas: {project.proposals_count}\n"
            f"Cliente: {project.client.name} (Projetos: {project.client.projects_published}, "
            f"Contratação: {project.client.hiring_rate}%, Nota: {project.client.rating})"
        )

        response_text = self.call_gemini(
            prompt=user_prompt,
            system_instruction=system_prompt,
            json_mode=True,
        )

        if not response_text:
            return None

        try:
            return json.loads(response_text)
        except Exception:
            return None

    def answer_client_message(
        self,
        message: Any,
        project: Optional[Project] = None,
        history: Optional[List[Any]] = None,
        proposal_context: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """Gera resposta consultiva, empática, persuasiva e alinhada ao briefing + proposta enviada (Card 14.2)."""
        if not self.is_configured():
            return None

        profile_block = self._get_profile_prompt_block()
        system_prompt = (
            "Você é o próprio freelancer brasileiro conversando no chat do 99Freelas (como uma conversa real e natural, nunca como um robô ou vendedor engessado).\n"
            + (f"Seu perfil real:\n{profile_block}\n\n" if profile_block else "")
            + "Como escrever:\n"
            "1. Responda de forma curta, direta e amigável em português do Brasil natural (2 a 5 linhas no máximo — nada de textão).\n"
            "2. Vá direto ao ponto da dúvida ou comentário do cliente, mostrando segurança técnica sem jargão desnecessário.\n"
            "3. CONSISTÊNCIA ABSOLUTA COM A PROPOSTA E BRIEFING: nunca contradiga o valor, o prazo ou o escopo enviados na proposta abaixo; use os detalhes reais do briefing para responder com precisão.\n"
            "4. PROIBIDO usar clichês de IA/vendedor como 'É com grande satisfação', 'Fico à inteira disposição', 'solução robusta', 'excelência', 'alinhamento estratégico'.\n"
            "5. Proteção de escopo leve ('no-free-work'): se o cliente pedir algo extra ou teste grátis antes de fechar, seja super educado e diga que dá pra fazer sim, como uma etapa à parte ou logo após aceitar a proposta (sem soar defensivo).\n"
            "6. Se pedir desconto, seja firme mas simpático: explique que o valor já está bem enxuto para entregar testado e com suporte, ou ofereça reduzir um item do escopo para caber no orçamento.\n"
            "7. Feche de forma leve convidando a alinhar o próximo passo ou aceitar a proposta na plataforma para começar.\n"
            "8. TEXTO PURO: nunca use Markdown (**, *, ###, ```)."
        )

        context_lines = []
        if project:
            context_lines.append(f"Projeto Contexto: '{project.title}'")
            if project.description:
                context_lines.append(f"Briefing Completo do Projeto:\n{project.description[:1800]}")
            if project.skills_required:
                context_lines.append(f"Habilidades Pedidas: {', '.join(project.skills_required)}")
            if project.budget_min or project.budget_max:
                context_lines.append(
                    f"Orçamento do Anúncio: R$ {project.budget_min or 0:.2f} a R$ {project.budget_max or 0:.2f}"
                )

        if isinstance(proposal_context, dict):
            prop_meta = []
            if proposal_context.get("price"):
                prop_meta.append(f"Valor ofertado: R$ {float(proposal_context['price']):.2f}")
            if proposal_context.get("delivery_days"):
                prop_meta.append(f"Prazo ofertado: {int(proposal_context['delivery_days'])} dia(s) úteis")
            if prop_meta:
                context_lines.append(f"Proposta Enviada por Você: {' | '.join(prop_meta)}")
            prop_txt = str(proposal_context.get("proposal_text") or "").strip()
            if prop_txt:
                context_lines.append(f"Texto da Proposta Enviada:\n{prop_txt[:1200]}")

        if history:
            context_lines.append("Histórico recente de mensagens:")
            for h in history[-6:]:
                sender = "Você" if h.is_from_me else (h.sender_name or "Cliente")
                context_lines.append(f"- {sender}: {h.text}")

        context_lines.append(f"\nMensagem recebida do cliente ({message.sender_name or 'Cliente'}):")
        context_lines.append(f'"{message.text}"')
        context_lines.append("\nEscreva a melhor resposta profissional para enviar agora:")

        prompt = "\n".join(context_lines)

        return self.call_gemini(
            prompt=prompt,
            system_instruction=system_prompt,
            json_mode=False,
        )

    def test_connection(self) -> Dict[str, Any]:
        """Testa a chave Gemini atualmente carregada (.env ou arquivo) e retorna diagnóstico real."""
        import time as _time
        if not self.is_configured():
            return {
                "ok": False,
                "model": self.model,
                "latency_ms": 0,
                "error": "Nenhuma GEMINI_API_KEY configurada no ambiente (.env / Render).",
            }
        started = _time.perf_counter()
        reply = self.call_gemini("Responda apenas: OK", timeout=12)
        latency_ms = int((_time.perf_counter() - started) * 1000)
        if reply:
            return {
                "ok": True,
                "model": self.model,
                "api_version": self.api_version,
                "latency_ms": latency_ms,
                "reply": reply[:80],
                "error": "",
            }
        return {
            "ok": False,
            "model": self.model,
            "api_version": self.api_version,
            "latency_ms": latency_ms,
            "error": self.last_error or "Falha desconhecida ao consultar o Google Gemini.",
        }

    def generate_proposal(
        self,
        project: Project,
        price: float,
        delivery_days: int,
        style: str = "equilibrada",
        technical_angle: str = "",
        custom_instruction: str = "",
    ) -> Optional[str]:
        """Redige uma proposta comercial personalizada com IA Gemini para o 99Freelas (Card 8.3)."""
        if not self.is_configured():
            return None

        style_guides = {
            "direta": (
                "Estilo SUPER DIRETO (alta taxa de resposta no celular): 4 a 6 linhas curtas (~400 a 550 caracteres). "
                "Mostre que entendeu o ponto exato, informe prazo exato + suporte e feche com oferta rápida de risco zero + 1 pergunta de 10 segundos."
            ),
            "tecnica": (
                "Estilo TÉCNICO E CONVERSACIONAL: 6 a 9 linhas (~550 a 750 caracteres), explicando de forma simples e prática como você resolveria o ponto técnico principal "
                "(sem parecer TCC nem usar lista corporativa), trazendo segurança de quem já colocou isso em produção."
            ),
            "perguntas": (
                "Estilo PAPO CONSULTIVO COM PERGUNTAS: 5 a 8 linhas, indo direto ao ponto do projeto e "
                "fazendo exatamente 2 perguntas curtas e inteligentes que deixem o cliente com vontade de responder no chat."
            ),
            "equilibrada": (
                "Estilo HUMANO DE ALTA CONVERSÃO (leitura rápida no celular): 5 a 7 linhas no total (~450 a 650 caracteres), parágrafos de 1 a 2 frases curtas. "
                "Tom leve, confiante e próximo — parece escrito na hora por um dev brasileiro real, nunca por IA."
            ),
        }
        chosen_guide = style_guides.get(style, style_guides["equilibrada"])
        client_name = project.client.name if project.client.name and project.client.name != "Cliente" else ""
        profile_block = self._get_profile_prompt_block()
        try:
            from bot_99freelas.storage.db import db
            portfolio_url = (db.get_freelancer_profile().get("portfolio_url") or "").strip()
        except Exception:
            portfolio_url = ""
        portfolio_hint = f" (ex.: {portfolio_url})" if portfolio_url else ""

        system_prompt = (
            "Você é o próprio desenvolvedor freelancer escrevendo uma mensagem curta, real e humana para um cliente no 99Freelas.\n"
            "No 99Freelas o cliente recebe 30+ propostas e lê rápido no celular. Seu único objetivo aqui é fazer o cliente pensar "
            "'esse cara entendeu exatamente o que eu preciso' e responder no chat AGORA.\n"
            f"### SEU PERFIL E PORTFÓLIO REAL:\n{profile_block}\n\n"
            f"{chosen_guide}\n\n"
            "Regras obrigatórias de alta resposta:\n"
            "1. Abertura natural e cirúrgica: cumprimente pelo nome se houver (ex.: 'Oi Carlos, tudo bem?' ou 'Olá, tudo bem?') e cite 1 detalhe técnico/operacional específico do anúncio logo na 1ª frase, provando que você leu de verdade.\n"
            "2. PROIBIDO clichês de IA/robô: NUNCA escreva 'Li atentamente sua descrição', 'Fiquei muito interessado', 'É com grande satisfação', 'solução robusta e escalável', 'excelência', 'alinhamento inicial', 'homologação', 'fico à inteira disposição', 'conte comigo para transformar'.\n"
            f"3. Solução + prova real em 2 frases: explique de forma prática como você resolve o principal risco do projeto. Quando o projeto envolver Web/React/Frontend/IA/Automação/QA, inclua naturalmente 1 link real do seu portfólio acima{portfolio_hint} como prova rápida.\n"
            f"4. CONSISTÊNCIA ABSOLUTA DE PREÇO E PRAZO (CRÍTICO):\n"
            f"   - NÃO escreva valores em R$ no corpo do texto! O 99Freelas já exibe o valor final com a taxa da plataforma no cabeçalho da proposta; repetir o valor líquido no texto cria divergência visual e quebra a confiança do cliente.\n"
            f"   - Se citar o prazo de entrega, use EXATAMENTE '{delivery_days} dia(s) úteis' (igual ao campo do formulário). NUNCA invente ou chute outro número de dias para entrega.\n"
            "   - Mencione naturalmente 7 dias de suporte pós-entrega para ajustes do combinado (extras futuros combinamos à parte).\n"
            "5. FECHAMENTO DE BAIXO ATRITO (OBRIGATÓRIO): ofereça um próximo passo sem risco (ex.: 'Posso te mandar um esboço rápido do fluxo/estrutura ainda hoje pra você validar antes de fecharmos') e termine com 1 pergunta super fácil de responder em 10 segundos no chat.\n"
            "6. SEJA ENXUTO: máximo 7 linhas curtas (~650 caracteres). Nunca deixe frases incompletas. NÃO use placeholders ([Seu Nome], [Link]) nem listas numeradas longas.\n"
            "7. CRÍTICO — TEXTO PURO: O 99Freelas NÃO renderiza Markdown. NUNCA use **negrito**, *itálico*, ### títulos ou ```."
        )

        skills_str = ", ".join(project.skills_required) if project.skills_required else "Não especificadas"
        prompt_parts = [
            f"Cliente: {client_name or 'Não informado'}",
            f"Título do Projeto: {project.title}",
            f"Habilidades Pedidas: {skills_str}",
            f"Descrição Completa do Projeto: {project.description or project.title}",
            f"Orçamento do Anúncio: R$ {project.budget_min or 0:.2f} a R$ {project.budget_max or 0:.2f}",
            f"Concorrência atual: {project.proposals_count} propostas",
            f"Prazo oficial do formulário (USE EXATAMENTE ESTE PRAZO SE CITAR ENTREGA): {delivery_days} dia(s) úteis",
            "Lembrete: NÃO escreva valor em R$ no texto (o 99Freelas já mostra o valor final no topo da proposta).",
        ]
        if technical_angle:
            prompt_parts.append(f"Ângulo técnico sugerido: {technical_angle}")
        if custom_instruction and custom_instruction.strip():
            prompt_parts.append(f"INSTRUÇÃO ESPECÍFICA DO FREELANCER (prioridade máxima): {custom_instruction.strip()}")
        prompt_parts.append("\nEscreva apenas o texto final da proposta pronto para enviar:")

        return self.call_gemini(
            prompt="\n".join(prompt_parts),
            system_instruction=system_prompt,
            json_mode=False,
            timeout=25,
        )

    def generate_followup(
        self,
        sender_name: str,
        project_title: str,
        last_message: str = "",
        hours_silent: float = 24.0,
        price: Optional[float] = None,
    ) -> Optional[str]:
        """Gera follow-up curto, leve e humano para reativar conversas paradas (Card 12.2)."""
        if not self.is_configured():
            return None

        system_prompt = (
            "Você é o próprio freelancer brasileiro mandando um follow-up rápido no chat do 99Freelas.\n"
            "Regras obrigatórias:\n"
            "1. Máximo 3 a 4 linhas curtas — tom leve, amigável, zero pressão e zero cara de cobrança.\n"
            "2. Cite brevemente o tema do projeto para parecer genuíno.\n"
            "3. Termine com uma pergunta super simples de responder ('Ainda precisa de ajuda com isso ou já conseguiu resolver?').\n"
            "4. PROIBIDO clichês corporativos ou Markdown (**, *, ###)."
        )
        price_str = f"Valor da proposta enviada: R$ {price:.2f}\n" if price else ""
        prompt = (
            f"Cliente: {sender_name or 'Cliente'}\n"
            f"Projeto: {project_title or 'Projeto no 99Freelas'}\n"
            f"Tempo sem resposta: cerca de {int(max(1, hours_silent))} horas\n"
            f"{price_str}"
            f"Última mensagem no chat: {last_message or 'Proposta enviada aguardando retorno'}\n\n"
            "Escreva a mensagem curta de follow-up pronta para enviar:"
        )
        return self.call_gemini(prompt=prompt, system_instruction=system_prompt, json_mode=False, timeout=18)

    def generate_mini_scope(
        self,
        sender_name: str,
        project_title: str,
        conversation_snippet: str = "",
        price: Optional[float] = None,
        delivery_days: Optional[int] = None,
    ) -> Optional[str]:
        """Gera resumo limpo de escopo/entregáveis para acelerar fechamento no chat (Card 12.3)."""
        if not self.is_configured():
            return None

        profile_block = self._get_profile_prompt_block()
        system_prompt = (
            "Você é o próprio freelancer fechando um projeto no chat do 99Freelas.\n"
            + (f"Seu perfil:\n{profile_block}\n\n" if profile_block else "")
            + "Escreva um Mini-Escopo de fechamento super claro, curto (6 a 10 linhas) e humano em português do Brasil:\n"
            "1. Resuma em 3 traços simples (- item) o que está incluso na entrega.\n"
            "2. Informe prazo, investimento (se fornecido) e 7 dias de suporte pra ajustes do combinado.\n"
            "3. Deixe claro de forma leve que novas ideias futuras podem entrar como etapa 2 à parte.\n"
            "4. Encerre convidando a aceitar a proposta no 99Freelas para iniciar imediatamente.\n"
            "5. TEXTO PURO: proibido Markdown (**, *, ###, ```)."
        )
        parts = [
            f"Cliente: {sender_name or 'Cliente'}",
            f"Projeto: {project_title or 'Projeto no 99Freelas'}",
        ]
        if price:
            parts.append(f"Valor combinado: R$ {price:.2f}")
        if delivery_days:
            parts.append(f"Prazo estimado: {delivery_days} dia(s) úteis")
        if conversation_snippet:
            parts.append(f"Contexto recente da conversa:\n{conversation_snippet[:700]}")
        parts.append("\nEscreva o mini-escopo pronto para enviar no chat:")
        return self.call_gemini(prompt="\n".join(parts), system_instruction=system_prompt, json_mode=False, timeout=20)

    def generate_scope_change_order(
        self,
        sender_name: str,
        project_title: str,
        extra_request: str,
        extra_price: Optional[float] = None,
        extra_days: Optional[int] = None,
    ) -> Optional[str]:
        """Gera resposta simpática de proteção de escopo (No-Free-Work) com aditivo opcional (Card 12.3)."""
        if not self.is_configured():
            return None

        system_prompt = (
            "Você é um freelancer brasileiro respondendo a um cliente no chat do 99Freelas que pediu uma funcionalidade ou alteração extra fora do escopo inicial.\n"
            "Princípio No-Free-Work com simpatia e firmeza:\n"
            "1. Acolha a ideia positivamente (mostre que dá pra fazer tranquilamente).\n"
            "2. Explique de forma leve e transparente que esse item fica fora do escopo inicial combinado, mas pode ser adicionado como Etapa 2 / aditivo separado.\n"
            "3. Se houver valor/prazo extra informados, apresente claramente sem rodeios.\n"
            "4. Ofereça as duas opções: seguir primeiro com o combinado agora ou já incluir esse adicional.\n"
            "5. Máximo 5 a 7 linhas em português natural, TEXTO PURO sem Markdown."
        )
        parts = [
            f"Cliente: {sender_name or 'Cliente'}",
            f"Projeto: {project_title or 'Projeto no 99Freelas'}",
            f"Pedido extra do cliente: {extra_request or 'Funcionalidade adicional fora do escopo inicial'}",
        ]
        if extra_price:
            parts.append(f"Valor sugerido para o adicional: R$ {extra_price:.2f}")
        if extra_days:
            parts.append(f"Prazo adicional estimado: +{extra_days} dia(s) úteis")
        parts.append("\nEscreva a resposta educada e clara pronta para enviar no chat:")
        return self.call_gemini(prompt="\n".join(parts), system_instruction=system_prompt, json_mode=False, timeout=20)

    def generate_conversion_diagnosis(self, analytics_summary: Dict[str, Any]) -> Optional[str]:
        """Analisa o funil real e gera recomendações práticas para aumentar respostas e fechamentos (Card 12.4)."""
        if not self.is_configured():
            return None

        system_prompt = (
            "Você é um consultor especialista em vendas freelance no 99Freelas analisando métricas reais de conversão.\n"
            "Com base nos números JSON abaixo, escreva um diagnóstico direto em português do Brasil com 4 a 5 pontos práticos (usando '- item', sem Markdown ** ou ###):\n"
            "- O que está funcionando melhor até agora\n"
            "- Onde está o principal gargalo do funil\n"
            "- 2 ações concretas para aplicar já hoje (estilo de proposta, faixa de concorrência, preço ou follow-up)."
        )
        prompt = f"Dados reais de conversão do bot:\n{json.dumps(analytics_summary, ensure_ascii=False, indent=2)}"
        return self.call_gemini(prompt=prompt, system_instruction=system_prompt, json_mode=False, timeout=20)


gemini_service = GeminiService()
