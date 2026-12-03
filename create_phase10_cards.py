"""Cria os 5 cards da Fase 10 (Operação Elite 99Freelas - Propostas 1 a 5) no Kanban do GitHub."""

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
        "title": "💬 [Fase 10] Card 10.1 (Proposta 1): Ponte Real de Chat do 99Freelas → Telegram & Respostas com Gemini",
        "labels": ["fase-10", "chat-99freelas", "telegram", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Monitorar em tempo real as mensagens reais de clientes no chat do 99Freelas, notificar imediatamente no Telegram com sugestão de resposta escrita pelo Gemini (protegendo preço e escopo) e permitir responder com 1 toque.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Inspecionar e mapear os endpoints reais de listagem de conversas, leitura e envio de mensagens do 99Freelas.\n"
            "- [ ] Implementar cliente real autenticado de chat do 99Freelas (`bot_99freelas/chat/freelas_client.py`) com detecção de novas mensagens de clientes (evitando duplicidade).\n"
            "- [ ] Integrar o monitoramento de chat ao loop contínuo do `FreelasMonitor`.\n"
            "- [ ] Disparar alerta imediato no Telegram com sugestão de resposta gerada pelo Gemini e botões inline (`📤 Enviar Resposta IA`, `✨ Reescrever`, `🔗 Abrir Chat`) + comando `/r <conversa_id> <texto>` e `/chat`.\n"
            "- [ ] Adicionar endpoints no Painel Web (`GET /api/chat/conversations`, `POST /api/chat/sync`, `POST /api/chat/reply`, `POST /api/chat/suggest`) e exibir conversas reais na aba Chat.\n"
            "- [ ] Criar testes automatizados, publicar no Render e validar em produção."
        ),
    },
    {
        "title": "🧠 [Fase 10] Card 10.2 (Proposta 2): Enriquecimento Real do Projeto + Perfil/Portfólio Pessoal no Gemini",
        "labels": ["fase-10", "ia-gemini", "crawler", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Ler a página completa dos projetos promissores no 99Freelas (descrição integral, habilidades e histórico real do cliente) e ensinar ao Gemini seu portfólio/cases reais para gerar propostas muito mais persuasivas.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Implementar parser de página de detalhes do projeto no 99Freelas (descrição completa, skills, taxa real de contratação e avaliações do cliente).\n"
            "- [ ] Criar configuração persistente de **Meu Perfil & Portfólio** (stack principal, cases reais com links, diferenciais e tom de voz) editável no Painel Web.\n"
            "- [ ] Injetar automaticamente o portfólio real e o briefing completo nos prompts do Gemini (`evaluate_project` e `generate_proposal`).\n"
            "- [ ] Adicionar testes automatizados e validar em produção."
        ),
    },
    {
        "title": "💾 [Fase 10] Card 10.3 (Proposta 3): Persistência Real na Nuvem (Sync em GitHub Gist Privado + Chat ID Fixo)",
        "labels": ["fase-10", "infra", "persistencia", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Eliminar perda de histórico, filtros, propostas e pareamento do Telegram em reinícios/redeploys do Render Free usando sincronização gratuita em nuvem.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Implementar backend de sincronização automática de `bot_data.json` e `telegram_config.json` com GitHub Gist privado (pull no startup, push debounced/atômico ao salvar).\n"
            "- [ ] Garantir fallback 100% seguro caso o sync esteja desativado ou offline.\n"
            "- [ ] Fixar `TELEGRAM_CHAT_ID` e estado persistido no Render.\n"
            "- [ ] Adicionar indicador de status de sincronização no Painel Web e testes automatizados."
        ),
    },
    {
        "title": "📈 [Fase 10] Card 10.4 (Proposta 4): Acompanhamento Real de /my-proposals + Ajuste de Preço pelo Telegram",
        "labels": ["fase-10", "telegram", "metricas", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Acompanhar em tempo real o status das propostas enviadas no 99Freelas (visualizada, aceita, recusada), atualizar o Kanban/KPIs automaticamente e permitir ajustar valores direto pelo Telegram.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Implementar leitor real de `/my-proposals` do 99Freelas para detectar mudanças de status das propostas enviadas.\n"
            "- [ ] Alertar no Telegram quando uma proposta for visualizada ou aceita e atualizar faturamento/Kanban automaticamente.\n"
            "- [ ] Adicionar botões `[💰 -15%]` / `[💰 +15%]` nos cards de proposta no Telegram e comando `/preco <id> <valor>` antes do envio.\n"
            "- [ ] Adicionar testes automatizados e validar em produção."
        ),
    },
    {
        "title": "⚡ [Fase 10] Card 10.5 (Proposta 5): Modo Sniper por Frescor ('Recém-publicado') + Filtros pelo Telegram",
        "labels": ["fase-10", "crawler", "telegram", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Detectar o tempo exato de publicação de cada anúncio no 99Freelas para priorizar oportunidades recém-publicadas e permitir calibrar filtros de busca direto pelo celular.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Extrair timestamp/idade de publicação (*há 5 min*, *há 1 hora*) no `FreelasParser` e exibir no Feed e no Telegram.\n"
            "- [ ] Adicionar bônus Sniper de frescor no `ProjectFilter` para projetos publicados há menos de 30–60 minutos com poucas propostas.\n"
            "- [ ] Implementar comando `/filtros` e botões interativos no Telegram para alterar `max_proposals`, orçamento mínimo e adicionar termos na blacklist/busca.\n"
            "- [ ] Adicionar testes automatizados e validar em produção."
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
