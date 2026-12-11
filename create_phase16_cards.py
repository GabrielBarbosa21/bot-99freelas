"""Cria os cards da Fase 16 (Auditoria Geral, Blindagem de Segurança & Correções de Fluxo) no GitHub."""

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
        "title": "🔒 [Fase 16] Card 16.1: Blindagem de Webhooks (WhatsApp & Telegram), Auth atrás de Proxy e Higiene de Credenciais",
        "labels": ["fase-16", "seguranca", "dashboard", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Fechar brechas de segurança nos endpoints públicos de webhook, proteger o login atrás de reverse proxy (Caddy/Render) e evitar exposição de chaves no painel.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Validar `WHATSAPP_WEBHOOK_SECRET` (header `X-Webhook-Secret` / `apikey` / query `secret`) e restringir `from_number` autorizado em `/api/webhook/whatsapp`.\n"
            "- [ ] Enviar `secret_token` em `telegram_notifier.setup_webhook()` e validar o header `X-Telegram-Bot-Api-Secret-Token` em `/api/webhook/telegram`.\n"
            "- [ ] Extrair IP real via `X-Forwarded-For` / `CF-Connecting-IP` no rate-limit de login e aplicar `Secure` no cookie de sessão em HTTPS.\n"
            "- [ ] Mascarar `api_key` no retorno de `GET /api/whatsapp/config` (método `get_public_config()`)."
        ),
    },
    {
        "title": "🧱 [Fase 16] Card 16.2: Thread-Safety no Database JSON, Trava Anti-Duplicidade em Propostas & Persistência de Modo",
        "labels": ["fase-16", "storage", "resiliencia", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Garantir integridade concorrente no `bot_data.json`, impedir envio duplicado de propostas por clique duplo/corrida e persistir o modo LIVE/DRY-RUN entre reinícios.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Substituir `threading.Lock` por `threading.RLock` protegendo leitura/escrita e serialização no `Database` (com log explícito de erro em `_save()`).\n"
            "- [ ] Implementar trava atômica de submissão (`submitting` sob lock) em `db.approve_proposal()` com rollback seguro se o 99Freelas recusar, impedindo gasto duplo de conexão.\n"
            "- [ ] Eliminar gravação dupla em disco no `approve_proposal()` e usar `max(id) + 1` seguro em `record_proposal()`.\n"
            "- [ ] Persistir `proposal_dry_run` no `search_config` do banco (Painel Web + Telegram `/modo`) e restaurá-lo na inicialização.\n"
            "- [ ] Preservar `client_last_seen` em `db.build_project_from_dict()` e reutilizá-lo em `approve_proposal()` e `/api/projects/enrich`."
        ),
    },
    {
        "title": "🤖 [Fase 16] Card 16.3: Correção da Triagem IA (use_ai), Modelo Gemini, Consistência de Propostas & Métricas Reais",
        "labels": ["fase-16", "ia-gemini", "propostas", "analytics", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Corrigir consumo indevido de cota Gemini ao reavaliar o feed sem IA, corrigir sobrescrita do modelo Gemini no startup, alinhar fallback de propostas à regra sem R$ e corrigir KPIs do Dashboard.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Adicionar parâmetro `use_ai: bool = True` em `ProjectFilter.evaluate()` e usá-lo em `/api/projects/re-evaluate` e Telegram `flt:reeval` (com save em lote no banco).\n"
            "- [ ] Corrigir `GeminiService.__init__` para não sobrescrever modelo persistido/válido com o inexistente `gemini-3.5-flash-lite`; atualizar default para `gemini-2.5-flash-lite` e usar `settings.get_data_dir()` para `gemini_config.json`.\n"
            "- [ ] Corrigir lógica morta em `GeminiService.get_api_key()` e remover URL de portfólio hardcoded no prompt.\n"
            "- [ ] Alinhar fallback de `ProposalGenerator.generate()` para não escrever `R$` no corpo e não aprovar texto inconsistente no retry.\n"
            "- [ ] Corrigir `DashboardService.calculate_metrics()` para contar apenas propostas realmente enviadas (`sent`, `accepted`, `completed`, `canceled`)."
        ),
    },
    {
        "title": "💬 [Fase 16] Card 16.4: Correções na Ponte de Chat, Alertas Telegram/Follow-up & Enriquecimento Completo do Parser",
        "labels": ["fase-16", "chat", "telegram", "crawler", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Eliminar chamadas duplicadas no chat, remover Markdown cru nas mensagens enviadas ao 99Freelas, corrigir alertas HTML/Follow-up no Telegram e propagar todos os metadados no parser.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Evitar chamada duplicada ao Gemini em `ChatMonitor._generate_smart_reply()` + `ChatResponder.generate_reply()`, passando o preço real da proposta em vez de `280.0` fixo.\n"
            "- [ ] Remover `**negrito**` dos fallbacks de `ChatResponder` e aplicar `strip_markdown_for_99freelas()` em toda resposta do chat.\n"
            "- [ ] Eliminar chamada duplicada a `get_conversation_messages()` entre `fetch_incoming_messages()` e `handle_message()`.\n"
            "- [ ] Não marcar conversa como enviada nem incrementar `followup_count` quando estiver em modo `DRY-RUN`.\n"
            "- [ ] Corrigir alerta de sessão com HTML válido (`<b>`) no Telegram e corrigir botão `Reescrever` do follow-up proativo para exibir a conversa exata (`cid`).\n"
            "- [ ] Propagar `client_name`, `published_at`, `is_exclusive` e `DEFAULT_HEADERS` em `FreelasParser.fetch_and_enrich_project()`."
        ),
    },
    {
        "title": "⚡ [Fase 16] Card 16.5: Concorrência de Varredura, Execução Não-Bloqueante, Cota Diária & Login Portátil",
        "labels": ["fase-16", "crawler", "resiliencia", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Evitar corrida entre varredura manual e loop automático, tirar chamadas bloqueantes do event loop asyncio, não perder projetos aprovados após esgotar a cota diária e melhorar `browser_login.py`.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Compartilhar lock de varredura entre o loop automático e `trigger_scan_now()` e evitar que varredura manual sobrescreva `_next_scan_ts` do loop.\n"
            "- [ ] Executar chamadas síncronas de rede/IA em `asyncio.to_thread()` dentro de `FreelasMonitor`.\n"
            "- [ ] Quando a cota diária estiver cheia e `AUTO_SUBMIT_ENABLED=False`, ainda gerar rascunho `pending_approval` na fila para aprovação no dia seguinte.\n"
            "- [ ] Adicionar `JSESSIONID` na checagem de cookies de `browser_login.py` e remover dependência rígida de caminho absoluto do usuário."
        ),
    },
    {
        "title": "🧪 [Fase 16] Card 16.6: Isolamento Total da Suíte Pytest, GitHub Actions Deploy & Testes da Fase 16",
        "labels": ["fase-16", "testes", "infra", "vps", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Garantir execução 100% determinística e offline do `pytest` sem vazar `.env`/Telegram/Gemini/logs reais, ativar o workflow oficial no GitHub Actions e cobrir todas as correções da Fase 16 com testes automatizados.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Isolar `gemini_service`, `telegram_notifier`, `whatsapp_service`, `cloud_sync` e file handlers de log em `tests/conftest.py`.\n"
            "- [ ] Corrigir os 4 testes falhando (`test_filters.py`, `test_suite.py`, `test_phase8_interactive.py`).\n"
            "- [ ] Criar `.github/workflows/deploy-vps.yml` no caminho oficial do GitHub Actions.\n"
            "- [ ] Criar `tests/test_phase16_audit_fixes.py` validando todas as correções e atualizar `docs/ROADMAP.md`."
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
