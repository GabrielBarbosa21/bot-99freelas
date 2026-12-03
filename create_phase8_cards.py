"""Cria os cards da Fase 8 (Interação Inteligente 99Freelas, Radar ao Vivo & Gemini Proativo) no Kanban do GitHub."""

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
        "title": "🔎 [Fase 8] Card 8.1: Crawler Inteligente 99Freelas (Mais Recentes, Multi-Categorias, Paginação & Busca por Termo)",
        "labels": ["fase-8", "crawler", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Melhorar radicalmente a qualidade das oportunidades capturadas no 99Freelas, saindo dos projetos antigos/lotados e buscando projetos frescos e direcionados.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Suportar ordenação configurável no 99Freelas (`order=mais-recentes` por padrão).\n"
            "- [ ] Corrigir o bug do `break` em `monitor.py` para varrer todas as categorias configuradas.\n"
            "- [ ] Suportar paginação configurável (`pages_to_scan`) e buscas diretas por palavra-chave no 99Freelas (`search_queries`, ex.: `?q=python`).\n"
            "- [ ] Persistir descrição completa, categoria, tags detectadas e análise do Gemini em `db.record_project()`.\n"
            "- [ ] Expor telemetria rica da última varredura (URLs consultadas, total lido, novos, aprovados, descartados) e endpoints `POST /api/monitor/scan-now` e `POST /api/projects/re-evaluate`."
        ),
    },
    {
        "title": "📡 [Fase 8] Card 8.2: Painel Radar ao Vivo & Feed de Projetos Interativo",
        "labels": ["fase-8", "ui-ux", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Dar visibilidade total do que o bot está buscando em tempo real e permitir interação direta com qualquer oportunidade encontrada.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Adicionar Barra **Radar ao Vivo** no topo do painel com categorias/buscas ativas, modo (`DRY-RUN`/`LIVE`), resumo do último ciclo, contagem regressiva e botão **⚡ Buscar Agora**.\n"
            "- [ ] Corrigir o KPI **Oportunidades Vistas** para exibir o total real de projetos analisados e taxa de aprovação.\n"
            "- [ ] Reformular o **Feed de Projetos** com busca por texto, exibição de orçamento, tags detectadas e motivo exato da aprovação/descarte.\n"
            "- [ ] Adicionar **Modal/Drawer de Detalhes do Projeto** com descrição completa, análise do Gemini e botões **🤖 Analisar com Gemini** e **✍️ Gerar Proposta com IA**.\n"
            "- [ ] Melhorar a aba **Filtros de Busca** com presets de categorias do 99Freelas, ordenação, páginas por ciclo, termos de busca ativa e botão **Salvar e Reavaliar Feed**."
        ),
    },
    {
        "title": "✨ [Fase 8] Card 8.3: Gemini Proativo na Geração de Propostas, Refino Rápido & Diagnóstico Real",
        "labels": ["fase-8", "ia-gemini", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Aproveitar de verdade o token do Google Gemini configurado no Render para redigir, refinar e analisar projetos sob demanda com transparência total.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Implementar `gemini_service.generate_proposal(project, pricing, style)` e conectar ao `ProposalGenerator` com fallback seguro para o template.\n"
            "- [ ] Criar endpoints `POST /api/projects/analyze-ai`, `POST /api/projects/create-proposal`, `POST /api/proposals/regenerate` e `POST /api/ai/test`.\n"
            "- [ ] Adicionar botões rápidos de refino no modal de revisão de proposta (*Mais Direta*, *Mais Técnica*, *Com Perguntas Estratégicas*).\n"
            "- [ ] Expor modelo ativo, status real e último erro do Gemini no painel e nos logs (sem silenciar exceções)."
        ),
    },
    {
        "title": "🧪 [Fase 8] Card 8.4: Testes Automatizados, Roadmap & Deploy Validado no Render",
        "labels": ["fase-8", "qa-deploy", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Validar todas as novas interações com testes automatizados, atualizar a documentação e colocar a Fase 8 em produção no Render.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Criar suíte `tests/test_phase8_interactive.py` cobrindo crawler multi-categoria/mais-recentes, scan sob demanda, reavaliação, propostas com Gemini e novos endpoints.\n"
            "- [ ] Executar toda a suíte `pytest` garantindo 100% de aprovação sem regressões.\n"
            "- [ ] Atualizar `docs/ROADMAP.md` com a Fase 8.\n"
            "- [ ] Publicar no GitHub, acionar deploy no Render e validar os novos endpoints em produção."
        ),
    },
]

if __name__ == "__main__":
    url = f"https://api.github.com/repos/{settings.GITHUB_REPO}/issues"
    created = []
    for c in cards:
        req = urllib.request.Request(url, data=json.dumps(c).encode("utf-8"), headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.load(resp)
                num = data.get("number")
                title = data.get("title")
                created.append((num, title, data.get("html_url")))
                print(f"✅ Card criado no GitHub: #{num} - {title} ({data.get('html_url')})")
        except Exception as e:
            print(f"❌ Erro ao criar card '{c['title']}': {e}")
