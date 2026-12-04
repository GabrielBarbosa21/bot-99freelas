"""Cria os cards da Fase 11 (Busca Ágil de Projetos & Central de Propostas) no Kanban do GitHub."""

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
        "title": "🛠️ [Fase 11] Card 11.1: Correções de Precisão, Concorrência em Tempo Real & Crawler Paralelo",
        "labels": ["fase-11", "bugfix", "crawler", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Corrigir falhas silenciosas no fluxo base de captação, triagem e geração de propostas para evitar valores falsos, duplicidades e gasto indevido de conexões.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Corrigir `FreelasParser.parse_budget_string()` para não inventar `R$ 200 - R$ 500` em projetos sem orçamento informado (retornar `None, None` = 'A combinar' e evitar capturar valores citados no meio da descrição).\n"
            "- [ ] Atualizar `proposals_count` de projetos já vistos em varreduras seguintes no `FreelasMonitor` (com alerta na fila caso a concorrência tenha estourado).\n"
            "- [ ] Enriquecer automaticamente (`fetch_and_enrich_project`) e evitar duplicidade de propostas pendentes ao clicar em `✍️ Gerar Proposta` manualmente no Web e no Telegram.\n"
            "- [ ] Preservar `published_at` e `skills_required` no `Reavaliar Feed` (Web e Telegram) e corrigir `monitor_controller.get_status()` para ler `db.get_auto_submit_config()`.\n"
            "- [ ] Paralelizar varredura multi-fontes com `asyncio.Semaphore(3)` em `fetch_latest_projects()` para buscas 2–3x mais rápidas."
        ),
    },
    {
        "title": "🔎 [Fase 11] Card 11.2: Busca Instantânea, Importar Link do 99Freelas & Feed Inteligente",
        "labels": ["fase-11", "busca", "ui-ux", "telegram", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Facilitar radicalmente a descoberta e filtragem de oportunidades tanto pelo Painel Web quanto pelo Telegram.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Implementar busca sob demanda no 99Freelas (`POST /api/projects/quick-search` no Painel Web e `/buscar <termo>` no Telegram) sem alterar os filtros fixos do monitor.\n"
            "- [ ] Implementar importação direta por URL do 99Freelas (`POST /api/projects/import-url` no Painel Web e envio direto de link no Telegram): lê página completa, avalia com Gemini, precifica e gera proposta pronta.\n"
            "- [ ] Turbinar o Feed Web com ordenação (Mais Recentes, Maior Score, Menor Concorrência, Maior Orçamento), chips rápidos (`🔥 Recentes`, `👥 ≤5 prop.`, `⭐ Exclusivo Pro`, `✨ Sem proposta`) e paginação real.\n"
            "- [ ] Adicionar filtros rápidos no `/feed` do Telegram (`Todos`, `✅ Aprovados`, `🔥 Recentes`, `👥 ≤5 prop.`).\n"
            "- [ ] Adicionar Presets 1-clique na aba **Filtros de Busca** (*Python & Automação*, *Bots & IA*, *Web Scraping & Dados*, *Quick Wins*)."
        ),
    },
    {
        "title": "✍️ [Fase 11] Card 11.3: Central de Propostas Completa & Modal de Revisão Turbinado",
        "labels": ["fase-11", "propostas", "ui-ux", "ia-gemini", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Tornar a revisão, personalização, envio e acompanhamento de propostas rápido, completo e sem atrito.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Transformar a aba de Propostas em uma Central com sub-abas: `⏳ Fila de Aprovação`, `🚀 Enviadas & 99Freelas` (integrada a `/api/my-proposals` e botão Sincronizar) e `🗑️ Descartadas`.\n"
            "- [ ] Turbinar o Modal de Revisão de Proposta: exibir briefing completo do projeto (descrição, orçamento, skills e ângulo técnico IA), liberar edição do **Prazo (dias úteis)**, adicionar botões `-15% / +15%`, **💾 Salvar Rascunho**, **📋 Copiar texto** e contador `X / 3000` caracteres.\n"
            "- [ ] Adicionar **Refino Livre com Gemini** (instrução customizada do usuário) além dos 4 estilos prontos, e alerta visual caso a concorrência tenha subido desde a entrada na fila.\n"
            "- [ ] Adicionar ação em lote para limpar propostas pendentes saturadas (`> max_proposals`) e suporte a edição de prazo (`delivery_days`) em `db.approve_proposal` / `db.update_proposal_text` e comando `/prazo <id> <dias>` no Telegram."
        ),
    },
    {
        "title": "✅ [Fase 11] Card 11.4: Testes Automatizados da Fase 11, Roadmap & Validação Final",
        "labels": ["fase-11", "tests", "docs", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Garantir cobertura de testes para todas as correções e novas funcionalidades da Fase 11, mantendo 100% da suíte existente verde.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Criar suíte `tests/test_phase11_flow_improvements.py` cobrindo parser de orçamento, atualização de concorrência, busca rápida, importação por URL, anti-duplicidade, edição de rascunho/prazo, refino livre com Gemini e novos comandos do Telegram.\n"
            "- [ ] Atualizar `docs/ROADMAP.md` com os cards da Fase 11.\n"
            "- [ ] Executar toda a suíte `pytest` e validar que todos os testes passam sem regressões."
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
