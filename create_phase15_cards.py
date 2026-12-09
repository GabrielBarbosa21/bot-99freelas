"""Cria os cards da Fase 15 (Motor de Conversão & Precisão Sniper 2.0) no GitHub."""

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
        "title": "🔎 [Fase 15] Card 15.1: Enriquecimento Pré-Gemini (Briefing Completo Antes da Triagem IA)",
        "labels": ["fase-15", "crawler", "ia-gemini", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Garantir que o Google Gemini avalie o projeto, estime horas e defina prazo usando a descrição completa da página de detalhes (e não o resumo cortado do card do feed).\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Separar pré-triagem heurística gratuita (`pre_screen`) em `ProjectFilter` para descartar spam/blacklist/categoria fora de escopo/concorrência antes de qualquer requisição extra.\n"
            "- [ ] Enriquecer a página completa (`FreelasParser.fetch_and_enrich_project`) antes da avaliação do Gemini em `FreelasMonitor`, evitando fetch duplicado.\n"
            "- [ ] Garantir que skills, orçamento real, histórico do cliente e descrição completa alimentem `evaluate_project()` e `PricingCalculator`."
        ),
    },
    {
        "title": "🧑‍💻 [Fase 15] Card 15.2: Perfil Freelancer 2.0 (Cases Reais, QA/UX & Portfólio Atualizado)",
        "labels": ["fase-15", "propostas", "ia-gemini", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Enriquecer o perfil padrão injetado em todos os prompts do Gemini com cases reais recentes (projeto mobile/FastAPI/YOLO em equipe, bot 24/7 com 27 módulos de testes, QA/UX e link do portfólio atualizado).\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Atualizar defaults de `db.get_freelancer_profile()` com headline Full-Stack/IA/QA, novos cases reais (sem dados sensíveis) e `portfolio_url` (`https://gabriel-repositorio-iota.vercel.app`).\n"
            "- [ ] Injetar `portfolio_url` no `_get_profile_prompt_block()` em `bot_99freelas/intelligence/gemini.py`.\n"
            "- [ ] Manter compatibilidade com perfis já salvos pelo usuário no banco."
        ),
    },
    {
        "title": "🎯 [Fase 15] Card 15.3: Expansão do Filtro Sniper para QA/UX, Mobile (React Native/Expo) e Java",
        "labels": ["fase-15", "filtros", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Capturar oportunidades de alta afinidade e menor concorrência em QA/Testes/UX, Mobile (React Native/Expo) e Java.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Adicionar padrões de QA/Testes/UX (`qa`, `testes`, `usabilidade`, `ux`, `relatório de bugs`, `pytest`, `playwright`) em `CODE_DEV_PATTERNS` e `TARGET_STACK_PATTERNS`.\n"
            "- [ ] Adicionar padrões de Mobile (`react native`, `expo`, `app mobile`) e Java (`java`, `spring boot`) em `TARGET_STACK_PATTERNS`.\n"
            "- [ ] Validar que demandas fora de escopo (design puro, vídeo, redação) continuam sendo bloqueadas."
        ),
    },
    {
        "title": "🟢 [Fase 15] Card 15.4: Sinais de Compra no Score (Cliente Online Recentemente & Projetos Exclusivos Pro)",
        "labels": ["fase-15", "filtros", "crawler", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Priorizar anúncios cujo cliente está ativo recentemente (maior probabilidade de resposta imediata) e tratar projetos exclusivos Pro.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Adicionar `last_seen` em `ClientProfile` e propagá-lo no `FreelasParser.fetch_and_enrich_project()`.\n"
            "- [ ] Conceder bônus de score (+10 pts) quando o cliente esteve online recentemente (`agora`, `minuto(s)`, `hoje`, até 2h).\n"
            "- [ ] Adicionar suporte opcional `skip_exclusive_projects` na configuração de busca e aviso explícito quando `is_exclusive=True`."
        ),
    },
    {
        "title": "🏆 [Fase 15] Card 15.5: Priorização por Score na Varredura (Preservação Inteligente de Cota Diária)",
        "labels": ["fase-15", "crawler", "propostas", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Evitar que projetos de score médio consumam a última conexão do dia quando há um projeto nota 90+ na mesma varredura.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Separar avaliação/persistência (`evaluate_and_record_project`) da geração/despacho de proposta (`prepare_and_dispatch_proposal`) em `FreelasMonitor`.\n"
            "- [ ] Em `run_single_scan`, avaliar todos os novos projetos primeiro, ordenar os aprovados do maior para o menor score e só então gerar/enfileirar propostas respeitando a cota diária."
        ),
    },
    {
        "title": "📈 [Fase 15] Card 15.6: Estilo Inteligente (Analytics A/B) & Auto-Deploy Seguro da VPS via GitHub Actions",
        "labels": ["fase-15", "analytics", "vps", "infra", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Otimizar automaticamente o estilo das propostas com base nas taxas reais de resposta e eliminar a dependência de SSH local para atualizar a VPS.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Implementar `analytics_service.recommend_proposal_style()` usando taxas reais de resposta por estilo (com rotação A/B controlada quando houver poucos dados).\n"
            "- [ ] Integrar a recomendação de estilo na geração automática de propostas do `FreelasMonitor`.\n"
            "- [ ] Criar workflow `.github/workflows/deploy-vps.yml` para deploy automático via SSH a partir do GitHub Actions (com guarda segura se os secrets ainda não estiverem configurados)."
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
                created.append({"number": num, "title": data.get("title"), "url": data.get("html_url")})
                print(f"✅ Card criado no GitHub: #{num} - {data.get('title')} ({data.get('html_url')})")
        except Exception as e:
            print(f"❌ Erro ao criar card '{c['title']}': {e}")
    print(f"\nTotal criados: {len(created)}/{len(cards)}")
