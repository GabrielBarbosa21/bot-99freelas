"""Cria os cards da Fase 7 (Estabilidade 24/7 & Produção) no Kanban do GitHub."""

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
        "title": "🔐 [Fase 7] Card 7.1: Segurança e Higiene de Credenciais (Pré-Produção)",
        "body": (
            "### 🎯 Objetivo\n"
            "Eliminar credenciais sensíveis hardcoded no repositório antes de colocar o bot em produção pública.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Remover `ADMIN_PASSWORD` hardcoded de `bot_99freelas/config.py` e `render.yaml`.\n"
            "- [ ] Configurar `render.yaml` com `sync: false` para segredos (preenchidos apenas no painel da nuvem).\n"
            "- [ ] Adicionar aviso de segurança caso `SESSION_SECRET` ou `ADMIN_PASSWORD` estejam em valores padrão.\n"
            "- [ ] Atualizar `.env.example` com todas as variáveis de produção (`DATA_DIR`, `PROPOSAL_DRY_RUN`, `GEMINI_API_KEY`, etc.)."
        ),
    },
    {
        "title": "🩺 [Fase 7] Card 7.2: Servidor Concorrente, Watchdog do Monitor e Healthcheck Real",
        "body": (
            "### 🎯 Objetivo\n"
            "Impedir travamentos do painel web e quedas silenciosas do monitor 24h, garantindo auto-recuperação contínua.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Migrar `HTTPServer` para `ThreadingHTTPServer` com `daemon_threads = True` e `allow_reuse_address = True`.\n"
            "- [ ] Implementar Watchdog com auto-restart e backoff exponencial no `MonitorController`.\n"
            "- [ ] Enriquecer `/health` e `/api/health` com status real do monitor, uptime, contagem de restarts e saúde da sessão.\n"
            "- [ ] Corrigir leak de threads/servidores nos testes para o `pytest` encerrar limpo e rápido."
        ),
    },
    {
        "title": "💾 [Fase 7] Card 7.3: Persistência Atômica em Volume e Gestão Real de Sessão/Cookies",
        "body": (
            "### 🎯 Objetivo\n"
            "Evitar perda de histórico em reinícios de container/nuvem e garantir detecção real de sessão expirada no 99Freelas.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Suportar `DATA_DIR` para persistir `bot_data.json` e `session_cookies.json` em volume montado (`/app/data`), com migração automática do arquivo legado na raiz.\n"
            "- [ ] Implementar escrita atômica (`.tmp` + `os.replace`) no banco JSON e nos cookies para evitar corrupção.\n"
            "- [ ] Corrigir precedência de cookies para que atualizações via painel (`/api/auth/cookies`) prevaleçam sobre `SESSION_COOKIES_JSON` antigo.\n"
            "- [ ] Adicionar verificação real (com cache TTL) da sessão autenticada no 99Freelas com alerta ao expirar."
        ),
    },
    {
        "title": "🚀 [Fase 7] Card 7.4: Submissão Configurável e Fluxo Real de Aprovação de Propostas",
        "body": (
            "### 🎯 Objetivo\n"
            "Remover trava fixa de `dry_run=True` e conectar a aprovação humana (Painel Web / WhatsApp) ao envio real no 99Freelas.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Tornar `PROPOSAL_DRY_RUN` configurável via `.env`/configuração (seguro `true` por padrão, `false` em produção real).\n"
            "- [ ] Integrar `db.approve_proposal()` com `proposal_submitter.submit()` preservando a proposta na fila caso o envio falhe.\n"
            "- [ ] Expor claramente no painel/status se o bot está em modo `DRY-RUN` ou `PRODUÇÃO LIVE`."
        ),
    },
    {
        "title": "🖥️ [Fase 7] Card 7.5: Supervisor 24/7 no Windows e Unificação do Interpretador Python",
        "body": (
            "### 🎯 Objetivo\n"
            "Manter o bot sempre ativo no Windows sem quedas silenciosas, com reinício automático, proteção contra duplicidade e resolução de conflito Python 3.13/3.14.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Criar supervisor Python (`bot_99freelas/supervisor.py`) com loop de auto-restart, backoff, lockfile anti-duplicidade e log dedicado (`logs/supervisor.log`).\n"
            "- [ ] Atualizar `.bat` e `.vbs` para detectar automaticamente o interpretador Python correto e acionar o supervisor.\n"
            "- [ ] Adicionar opção de instalação via Agendador de Tarefas do Windows (reinício automático mesmo sem janela aberta)."
        ),
    },
    {
        "title": "☁️ [Fase 7] Card 7.6: Pronto para Produção 24/7 na Nuvem (Docker, Render/VPS & Docs)",
        "body": (
            "### 🎯 Objetivo\n"
            "Deixar a infraestrutura de container e nuvem 100% pronta para execução contínua 24/7 sem hibernação e sem perda de dados.\n\n"
            "### 📋 Checklist de Implementação\n"
            "- [ ] Atualizar `Dockerfile`, `docker-compose.yml` e `render.yaml` com `DATA_DIR=/app/data`, healthcheck real e sem segredos commitados.\n"
            "- [ ] Atualizar `docs/DEPLOY_NUVEM.md` com guia prático de produção 24/7 (VPS Docker, Railway, Oracle Always Free e solução contra spin-down do Render Free).\n"
            "- [ ] Atualizar `docs/ROADMAP.md` e executar suíte completa de testes automatizados."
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
                created.append((num, title))
                print(f"✅ Card criado no GitHub: #{num} - {title}")
        except Exception as e:
            print(f"❌ Erro ao criar card '{c['title']}': {e}")
