"""Cria os cards da Fase 14 (Qualidade do Cliente, Chat Contextual, Aprendizado IA & Observabilidade VPS) no GitHub."""

import json
import urllib.request
from bot_99freelas.config import settings

headers = {
    "Authorization": f"Bearer {settings.GITHUB_TOKEN}",
    "Accept": "application/vnd.github+json",
    "User-Agent": "Bot-99Freelas",
    "Content-Type": "application/json",
}

cards = [
    {
        "title": "🕵️ [Fase 14] Card 14.1: Qualidade do Cliente no Score (Histórico de Contratação & Último Acesso)",
        "labels": ["fase-14", "filtros", "crawler", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Evitar gastar conexões em anúncios 'fantasma' pontuando a qualidade real do cliente comprador.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Extrair na página do projeto os indicadores do cliente (`projetos publicados`, `projetos pagos/taxa de contratação`, `avaliação` e `último acesso`).\n"
            "- [ ] Dar bônus de score para clientes com histórico real de contratação e online recentemente.\n"
            "- [ ] Penalizar anúncios de clientes com muitos projetos publicados e 0% de contratação.\n"
            "- [ ] Exibir o selo de qualidade do cliente nos cards do Feed e alertas do Telegram."
        ),
    },
    {
        "title": "💬 [Fase 14] Card 14.2: Chat IA com Contexto Completo (Briefing + Proposta Enviada + Botões de Negociação)",
        "labels": ["fase-14", "chat-99freelas", "ia-gemini", "telegram", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Tornar as sugestões de resposta no chat muito mais precisas e alinhadas ao que foi ofertado, acelerando fechamentos direto no Telegram.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Injetar a descrição completa do projeto e a proposta/valor/prazo enviados no `_generate_smart_reply()` em `bot_99freelas/chat/monitor.py`.\n"
            "- [ ] Passar esse contexto estruturado para `gemini_service.answer_client_message()` evitando contradições de valor ou escopo.\n"
            "- [ ] Adicionar botões rápidos `📋 Mini-Escopo` e `🛡️ Orçar Extra` diretamente no alerta de nova mensagem de cliente no Telegram."
        ),
    },
    {
        "title": "🧠 [Fase 14] Card 14.3: Aprendizado Contínuo com Aprovações e Descartes Reais (Few-Shot Gemini)",
        "labels": ["fase-14", "ia-gemini", "filtros", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Fazer o filtro Gemini aprender automaticamente com suas decisões reais de aprovar ou descartar propostas.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Coletar automaticamente os últimos 5 projetos aprovados/enviados e os últimos 5 descartados manualmente no banco.\n"
            "- [ ] Injetar esses exemplos reais (few-shot) no prompt de `gemini_service.evaluate_project()`.\n"
            "- [ ] Adicionar opção opcional de motivo rápido ao descartar no Telegram (`Fora da área`, `Orçamento baixo`, `Cliente ruim`)."
        ),
    },
    {
        "title": "📡 [Fase 14] Card 14.4: Observabilidade da VPS & Chat ao Vivo no /status do Telegram + Higiene .env Docker",
        "labels": ["fase-14", "vps", "telegram", "infra", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Permitir acompanhar a saúde completa da VPS (RAM, disco, CloudSync, último ping do chat ao vivo e intervalo de varredura) direto pelo `/status` do Telegram e eliminar warnings de `$` no Docker Compose.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Registrar timestamp da última checagem do **Chat ao Vivo** (`last_chat_sync`) e métricas de sistema da VPS (uso de RAM e disco em `/app/data`) em `monitor_controller`.\n"
            "- [ ] Exibir no `/status` do Telegram e em `/api/monitor/status`: ciclo de busca (`600s`), chat ao vivo (`25s` + última checagem), RAM/disco da VPS e status do CloudSync.\n"
            "- [ ] Remover `SESSION_COOKIES_JSON` duplicado com `$` no `.env` da VPS (mantendo persistência limpa em `/opt/bot-99freelas/data/session_cookies.json`) eliminando warnings do `docker compose`.\n"
            "- [ ] Cobrir observabilidade com testes automatizados e validar na VPS."
        ),
    },
]

if __name__ == "__main__":
    url = f"https://api.github.com/repos/{settings.GITHUB_REPO}/issues"
    for c in cards:
        req = urllib.request.Request(url, data=json.dumps(c).encode("utf-8"), headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.load(resp)
                print(f"✅ Card criado no GitHub: #{data.get('number')} - {data.get('title')} ({data.get('html_url')})")
        except Exception as e:
            print(f"❌ Erro ao criar card '{c['title']}': {e}")
