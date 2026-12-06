"""Cria os cards da Fase 13 (Blindagem de Propostas, Alta Resposta & Velocidade Sniper na VPS) no GitHub."""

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
        "title": "🛡️ [Fase 13] Card 13.1: Blindagem Gemini (anti-truncamento MAX_TOKENS) & Trava de Qualidade no Auto-Envio",
        "labels": ["fase-13", "ia-gemini", "bug", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Eliminar envios de propostas cortadas no meio da palavra ou geradas pelo template genérico de fallback quando o Gemini falha.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Aumentar `maxOutputTokens` para `4096` em `bot_99freelas/intelligence/gemini.py` (evitando que thinking tokens dos modelos 2.5/3.x trunquem a resposta).\n"
            "- [ ] Detectar `finishReason == 'MAX_TOKENS'` e validar integridade do texto (tamanho mínimo e pontuação final completa).\n"
            "- [ ] Adicionar trava rígida de qualidade no auto-envio (`monitor.py`): só despachar automaticamente se `proposal.used_gemini=True`, `ai_analysis` presente e texto completo (caso contrário, mandar para fila manual no Telegram).\n"
            "- [ ] Corrigir exibição dinâmica de conexões no relatório horário do `whatsapp.py` (`db.get_max_connections_per_day()`)."
        ),
    },
    {
        "title": "✍️ [Fase 13] Card 13.2: Copywriting de Alta Resposta (5-7 linhas, Link Real de Portfólio & Oferta Risco Zero)",
        "labels": ["fase-13", "propostas", "ia-gemini", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Aumentar drasticamente a taxa de resposta de clientes no 99Freelas com propostas ultra-escaneáveis no celular, prova real de portfólio e fechamento de baixo atrito.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Refinar `gemini_service.generate_proposal()` para copy curta (5 a 7 linhas, ~450-650 caracteres) focada em leitura rápida no celular.\n"
            "- [ ] Instruir o Gemini a incluir link real do portfólio/case (`gabriel-repositorio-iota.vercel.app`, `InovaMed`, GitHub) quando relevante ao projeto.\n"
            "- [ ] Adicionar fechamento com oferta de baixo atrito/risco zero (ex.: esboço rápido/validação inicial + 1 pergunta de 10 segundos).\n"
            "- [ ] Reforçar em `evaluate_project()` a rejeição estrita de projetos não-dev (design 3D, tráfego pago, envelopamento, contabilidade manual, atendimento humano)."
        ),
    },
    {
        "title": "🎯 [Fase 13] Card 13.3: Filtro Sniper Dev, Estratégia Conquista (-30%) & Cadência 90s na VPS São Paulo",
        "labels": ["fase-13", "filtros", "precificacao", "vps", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Focar 100% das conexões em projetos reais de desenvolvimento/automação/IA com menor concorrência, preço agressivo para primeiras avaliações 5⭐ e chegada rápida entre os 5 primeiros.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Focar categorias ativas em `web-mobile-e-software` com `pages_to_scan=1` e buscas cirúrgicas dev (`python`, `automacao`, `bot`, `react`, `ia`, `api`), reduzindo de 17 para ~7 URLs/ciclo.\n"
            "- [ ] Ativar estratégia `conquista` (-30%) e `max_proposals=15` para maximizar chance de primeiras avaliações 5⭐.\n"
            "- [ ] Ajustar `MONITOR_CHECK_INTERVAL_SECONDS=90` na VPS São Paulo (menos URLs + intervalo ágil = seguro no Cloudflare e rápido nos anúncios novos)."
        ),
    },
    {
        "title": "🔔 [Fase 13] Card 13.4: Follow-up Proativo Automático no Telegram (18h-24h) + Chat Sincronizado",
        "labels": ["fase-13", "followup", "telegram", "chat-99freelas", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Reativar automaticamente propostas paradas em 'Aguardando resposta' enviando lembretes proativos no Telegram com botão de envio em 1 clique.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Adicionar checagem periódica de follow-ups pendentes no loop do `monitor.py` (horário comercial 09h-21h BRT, com controle anti-spam de 1 alerta por conversa e teto diário).\n"
            "- [ ] Enviar card interativo no Telegram com rascunho curto gerado pelo Gemini e botões inline (`📤 Enviar Follow-up`, `✨ Reescrever`, `🔕 Ignorar`).\n"
            "- [ ] Garantir atualização de contagem real de mensagens no chat para cruzar corretamente respostas em `/my-proposals`."
        ),
    },
    {
        "title": "✅ [Fase 13] Card 13.5: Testes Automatizados da Fase 13, Auto-Deploy na VPS & Validação em Produção",
        "labels": ["fase-13", "tests", "docs", "vps", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Garantir estabilidade total das melhorias da Fase 13 com cobertura automatizada e validar o deploy automático na VPS São Paulo.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Criar `tests/test_phase13_conversion_boost.py` cobrindo anti-truncamento Gemini, trava de qualidade do auto-envio, prompt de alta resposta e alertas proativos de follow-up no Telegram.\n"
            "- [ ] Executar suíte de testes completa sem regressões.\n"
            "- [ ] Atualizar `docs/ROADMAP.md`, dar `git push` e confirmar atualização automática na VPS (`43.91.2.123`)."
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
