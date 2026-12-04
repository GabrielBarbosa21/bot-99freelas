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


CONFIG_AI_FILE = BASE_DIR / "data" / "gemini_config.json"


class GeminiService:
    """Serviço de inteligência artificial com modelos Google Gemini (Gemini 3.5 Flash Lite / 3.6 Flash)."""

    FALLBACK_MODELS = [
        ("v1beta", "gemini-2.5-flash-lite"),
        ("v1beta", "gemini-2.5-flash"),
        ("v1beta", "gemini-flash-lite-latest"),
        ("v1beta", "gemini-2.0-flash"),
        ("v1beta", "gemini-3.5-flash-lite"),
    ]

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        if api_key is not None:
            self._api_key = api_key
        else:
            self._api_key = os.getenv("GEMINI_API_KEY") or settings.GEMINI_API_KEY or ""
            self._load_persisted_config()
        self.model = model or os.getenv("GEMINI_MODEL") or settings.GEMINI_MODEL or "gemini-3.5-flash-lite"
        self.api_version: str = "v1beta"
        self.last_error: str = ""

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
        if self._api_key is not None and self._api_key != "":
            return self._api_key
        return self._api_key if self._api_key == "" else (os.getenv("GEMINI_API_KEY") or settings.GEMINI_API_KEY or "")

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
                "maxOutputTokens": 1024,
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
                        content = candidates[0].get("content", {})
                        parts = content.get("parts", [])
                        if parts:
                            self.last_error = ""
                            # Atualiza modelo fixado apenas se o anterior não era o atual e não houve erro transitório
                            if (self.model != mod or self.api_version != ver) and not had_transient_error:
                                self.model = mod
                                self.api_version = ver
                                self.set_api_key(api_key, mod)
                            return parts[0].get("text", "").strip()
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
        if prof.get("github_url"):
            parts.append(f"GitHub/Portfólio: {prof['github_url']}")
        if prof.get("differentials"):
            parts.append(f"Diferenciais: {prof['differentials']}")
        if prof.get("tone_of_voice"):
            parts.append(f"Tom de Voz Preferido: {prof['tone_of_voice']}")
        return "\n".join(parts)

    def evaluate_project(self, project: Project) -> Optional[Dict[str, Any]]:
        """Avalia cirurgicamente a viabilidade, complexidade e atratividade do projeto com IA."""
        if not self.is_configured():
            return None

        profile_block = self._get_profile_prompt_block()
        system_prompt = (
            "Você é um Engenheiro de Software Sênior e Especialista em Bids Freelance no 99Freelas.\n"
            f"Perfil real do freelancer que você representa:\n{profile_block}\n\n"
            "Analise a solicitação do cliente com visão crítica:\n"
            "1. O projeto tem alta afinidade com as skills e cases reais do freelancer?\n"
            "2. O orçamento é compatível com a complexidade demandada?\n"
            "3. Há pegadinhas ou armadilhas de escopo ('sistema igual uber/ifood por 100 reais')?\n"
            "4. Vale a pena gastar 1 das 3 conexões diárias do freelancer neste projeto?\n\n"
            "Responda estritamente em formato JSON com o seguinte esquema:\n"
            "{\n"
            '  "accepted": true/false,\n'
            '  "score": float de 0 a 100,\n'
            '  "reason": "motivo conciso de 1 frase explicando a decisão",\n'
            '  "technical_angle": "melhor gancho técnico e qual case do portfólio citar para o cliente",\n'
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
    ) -> Optional[str]:
        """Gera resposta consultiva, empática, persuasiva e com proteção de escopo (no-free-work)."""
        if not self.is_configured():
            return None

        system_prompt = (
            "Você é um Desenvolvedor de Software Freelancer de elite e consultor no 99Freelas.\n"
            "Sua comunicação é impecável, polida, assertiva e humana (sem jargões desnecessários).\n"
            "Princípios Fundamentais:\n"
            "1. Responda diretamente e tecnicamente à dúvida ou objeção do cliente em português do Brasil.\n"
            "2. Demonstre segurança e domínio técnico no problema relatado.\n"
            "3. Proteja o escopo acordado (princípio 'no-free-work'): se o cliente pedir trabalho extra antes de fechar ou fora do combinado, acolha a ideia com entusiasmo mas posicione que pode ser adicionada como etapa extra precificada.\n"
            "4. Firmeza em negociação de preço: o valor já é competitivo de entrada, incluindo garantia e código testado.\n"
            "5. Finalize sempre com uma chamada para ação (CTA) convidando o cliente a aceitar a proposta na plataforma 99Freelas para início imediato."
        )

        context_lines = []
        if project:
            context_lines.append(f"Projeto Contexto: '{project.title}'")
            context_lines.append(f"Descrição do Projeto: '{project.description}'")

        if history:
            context_lines.append("Histórico recente de mensagens:")
            for h in history[-3:]:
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
                "Estilo ULTRA-DIRETO: máximo 8 a 10 linhas no total, sem enrolação, "
                "mostrando domínio imediato do problema, valor, prazo e convite rápido para conversar."
            ),
            "tecnica": (
                "Estilo TÉCNICO E CONSULTIVO: destaque arquitetura limpa, automação confiável, "
                "tratamento de erros, testes e entrega documentada em etapas claras."
            ),
            "perguntas": (
                "Estilo CONSULTIVO COM PERGUNTAS: comece mostrando entendimento específico do pedido e "
                "inclua exatamente 2 perguntas técnicas curtas e inteligentes para estimular o cliente a responder no chat."
            ),
            "equilibrada": (
                "Estilo EQUILIBRADO: humano, confiante, consultivo e persuasivo, com foco no resultado de negócio "
                "e nos detalhes específicos mencionados pelo cliente."
            ),
        }
        chosen_guide = style_guides.get(style, style_guides["equilibrada"])
        client_name = project.client.name if project.client.name and project.client.name != "Cliente" else ""
        profile_block = self._get_profile_prompt_block()

        system_prompt = (
            "Você é um Desenvolvedor de Software Freelancer escrevendo uma proposta real no 99Freelas.\n"
            f"### SEU PERFIL E PORTFÓLIO REAL (use isso com naturalidade, citando cases relevantes quando fizer sentido):\n{profile_block}\n\n"
            "Escreva uma proposta pronta para envio em português do Brasil.\n"
            f"{chosen_guide}\n"
            "Regras obrigatórias:\n"
            "1. Cite elementos concretos do título/descrição/habilidades do projeto (nunca pareça texto genérico).\n"
            "2. Quando algum case do seu portfólio tiver relação com o projeto, mencione brevemente como prova real de experiência.\n"
            "3. NÃO use placeholders como [Seu Nome], [Empresa] ou [Link]. Assine naturalmente se desejar.\n"
            "4. Inclua claramente o valor de investimento e o prazo informados, além de suporte/garantia pós-entrega.\n"
            "5. Proteja o escopo de forma elegante (extras futuros podem ser combinados à parte).\n"
            "6. Encerre com uma chamada para ação leve convidando para conversar pelo chat do 99Freelas.\n"
            "7. CRÍTICO — TEXTO PURO: O 99Freelas NÃO renderiza Markdown. NUNCA use **negrito**, *itálico*, ### títulos ou blocos ```. Escreva em português natural com parágrafos curtos e traços simples (- item)."
        )

        skills_str = ", ".join(project.skills_required) if project.skills_required else "Não especificadas"
        prompt_parts = [
            f"Cliente: {client_name or 'Não informado'}",
            f"Título do Projeto: {project.title}",
            f"Habilidades Pedidas: {skills_str}",
            f"Descrição Completa do Projeto: {project.description or project.title}",
            f"Orçamento do Anúncio: R$ {project.budget_min or 0:.2f} a R$ {project.budget_max or 0:.2f}",
            f"Concorrência atual: {project.proposals_count} propostas",
            f"Valor da nossa proposta: R$ {price:.2f}",
            f"Prazo estimado: {delivery_days} dia(s) úteis",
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


gemini_service = GeminiService()
