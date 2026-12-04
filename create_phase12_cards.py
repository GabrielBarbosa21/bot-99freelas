"""Cria os cards da Fase 12 (Motor de Conversão & Fechamento) no Kanban do GitHub."""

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
        "title": "💰 [Fase 12] Card 12.1: Precificação Inteligente com Gemini + Modos de Estratégia (Conquista / Equilibrado / Premium)",
        "labels": ["fase-12", "precificacao", "ia-gemini", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Substituir a estimativa fixa por palavras-chave por precificação assistida pelo Gemini (horas, complexidade e prazo reais) combinada a 3 modos de estratégia selecionáveis com 1 clique.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Enriquecer `gemini_service.evaluate_project()` para estimar `estimated_hours`, `suggested_delivery_days` e `complexity` (`simples`/`media`/`alta`).\n"
            "- [ ] Atualizar `PricingCalculator` para incorporar a estimativa da IA e suportar estratégias `conquista` (30% desc., foco primeiras 5⭐), `equilibrado` (15% desc.) e `premium` (margem cheia).\n"
            "- [ ] Persistir `pricing_strategy` em `search_config` e gravar `style` + `pricing_strategy` em cada proposta criada no banco.\n"
            "- [ ] Adicionar seletor visual de Estratégia de Preço no Painel Web e comando `/estrategia` no Telegram."
        ),
    },
    {
        "title": "🔁 [Fase 12] Card 12.2: Radar de Follow-up Inteligente (24h / 48h) no Painel Web e Telegram",
        "labels": ["fase-12", "followup", "chat-99freelas", "telegram", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Recuperar clientes que abriram conversa ou receberam proposta e esfriaram há 24h/48h, gerando mensagens de follow-up ultra-curtas e humanas para envio com 1 clique.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Implementar detecção de conversas paradas há >= 24h (com cooldown anti-spam e controle de `dismiss`/`sent`) no `ChatMonitor`.\n"
            "- [ ] Implementar `gemini_service.generate_followup()` com tom leve, curto e natural (com fallback determinístico).\n"
            "- [ ] Expor endpoints `GET /api/followups`, `POST /api/followups/generate`, `POST /api/followups/send` e `POST /api/followups/dismiss`.\n"
            "- [ ] Integrar Radar de Follow-up na aba Chat do Painel Web + comando `/followup` e botões inline no Telegram (`📤 Enviar Follow-up`, `✨ Reescrever`, `🔕 Ignorar`)."
        ),
    },
    {
        "title": "📋 [Fase 12] Card 12.3: Assistente de Fechamento no Chat (Mini-Escopo & Orçar Extra / No-Free-Work)",
        "labels": ["fase-12", "chat-99freelas", "ia-gemini", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Acelerar o fechamento no chat com 1 clique gerando mini-escopo claro (etapas, entregáveis e prazo) ou resposta educada de aditivo precificado quando o cliente pedir extras fora do combinado.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Implementar `gemini_service.generate_mini_scope()` e `gemini_service.generate_scope_change_order()` (No-Free-Work em tom humano e texto puro).\n"
            "- [ ] Adicionar `chat_monitor.suggest_closing_helper(conversation_id, mode, extra_detail, extra_price)` e endpoint `POST /api/chat/closing-helper`.\n"
            "- [ ] Adicionar botões rápidos `📋 Mini-Escopo` e `🛡️ Orçar Extra` no Chat Web e no detalhe da conversa no Telegram."
        ),
    },
    {
        "title": "📊 [Fase 12] Card 12.4: Analytics de Conversão (Funil Real + Diagnóstico IA)",
        "labels": ["fase-12", "metricas", "ui-ux", "telegram", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Cruzar projetos vistos, propostas enviadas, `/my-proposals` e conversas no chat para mostrar exatamente qual estilo, concorrência, faixa de preço e stack mais gera resposta.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Criar `bot_99freelas/dashboard/analytics.py` com funil completo (Vistos ➔ Aprovados ➔ Enviadas ➔ Respondidas no Chat ➔ Aceitas) e quebras por estilo, concorrência, faixa de preço, tags e horário.\n"
            "- [ ] Implementar diagnóstico acionável com Gemini (`generate_conversion_diagnosis`) e fallback analítico.\n"
            "- [ ] Criar endpoints `GET /api/analytics/conversion` e `POST /api/analytics/diagnose`, nova aba **📊 Conversão** no Painel Web e comando `/conversao` no Telegram."
        ),
    },
    {
        "title": "✅ [Fase 12] Card 12.5: Testes Automatizados da Fase 12, Roadmap & Validação Final",
        "labels": ["fase-12", "tests", "docs", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Garantir cobertura completa para precificação IA, follow-up radar, assistente de fechamento e analytics de conversão sem regressões.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Criar suíte `tests/test_phase12_conversion_engine.py` cobrindo backend, endpoints HTTP, UI e comandos/callbacks do Telegram.\n"
            "- [ ] Validar sintaxe JavaScript (`node --check`) do Painel Web e atualizar `docs/ROADMAP.md`.\n"
            "- [ ] Executar suíte `pytest` completa e validar publicação no Render."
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
