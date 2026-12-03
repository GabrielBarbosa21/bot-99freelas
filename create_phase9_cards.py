"""Cria os cards da Fase 9 (Telegram Copilot Interativo em Tempo Real) no Kanban do GitHub."""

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
        "title": "🤖 [Fase 9] Card 9.1: Motor Telegram Copilot Interativo (Botões Inline, Comandos & Menu Dinâmico)",
        "labels": ["fase-9", "telegram", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Transformar o Telegram no centro de comando em tempo real do Bot 99Freelas — 100% gratuito, sem servidores extras e com interação por 1 toque.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Evoluir `bot_99freelas/notifier/telegram.py` com suporte a HTML seguro, `InlineKeyboardMarkup`, `answerCallbackQuery`, `editMessageText`, `setWebhook` e `setMyCommands`.\n"
            "- [ ] Implementar comandos interativos: `/start`, `/menu`, `/status`, `/fila`, `/feed`, `/buscar`, `/logs`, `/resumo`, `/modo` e `/ajuda`.\n"
            "- [ ] Implementar callbacks por botão inline: `approve:<id>`, `reject:<id>`, `regen:<id>:<estilo>`, `propose:<proj_id>`, `analyze:<proj_id>` e navegação rápida (`cmd:*`).\n"
            "- [ ] Implementar pareamento automático do `chat_id` no primeiro `/start` (quando ainda não configurado) e bloqueio de usuários não autorizados."
        ),
    },
    {
        "title": "🔔 [Fase 9] Card 9.2: Webhook Telegram, Alertas em Tempo Real & Gestão no Painel Web",
        "labels": ["fase-9", "telegram", "ui-ux", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Conectar o Telegram via Webhook diretamente no Render, notificar atividades/propostas em tempo real e permitir gerenciar tudo pelo Painel Web.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Criar endpoint público `POST /api/webhook/telegram` em `bot_99freelas/dashboard/web.py` processando comandos e cliques em botões inline.\n"
            "- [ ] Criar endpoints autenticados `GET/POST /api/telegram/config`, `POST /api/telegram/test` e `POST /api/telegram/setup-webhook`.\n"
            "- [ ] Adicionar pill **✈️ Telegram** e Modal de configuração/teste/webhook no Painel Web (`templates.py`).\n"
            "- [ ] Integrar `monitor.py` para disparar alertas de propostas com botões inline (`✅ Aprovar & Enviar`, `⚡ Refinar`, `❌ Descartar`), resumo periódico e alerta de sessão expirada."
        ),
    },
    {
        "title": "🧪 [Fase 9] Card 9.3: Testes Automatizados, Deploy no Render & Ativação do Webhook Oficial",
        "labels": ["fase-9", "qa-deploy", "kanban"],
        "body": (
            "### 🎯 Objetivo\n"
            "Garantir estabilidade com testes completos, configurar variáveis do Telegram no Render, registrar o Webhook oficial no `@Gabriel99freelasbot` e validar em produção.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Criar suíte `tests/test_phase9_telegram.py` cobrindo comandos, botões inline, webhook HTTP, pareamento/segurança e endpoints do painel.\n"
            "- [ ] Executar `pytest` sem regressões e atualizar `docs/ROADMAP.md`.\n"
            "- [ ] Configurar `TELEGRAM_ALERT_ENABLED=true` e `TELEGRAM_BOT_TOKEN` no Render e subir deploy.\n"
            "- [ ] Registrar webhook `https://bot-99freelas.onrender.com/api/webhook/telegram` e menu de comandos (`setMyCommands`) na API oficial do Telegram."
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
