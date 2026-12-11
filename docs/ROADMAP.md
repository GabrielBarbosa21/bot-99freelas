# 🗺️ Roadmap de Desenvolvimento - Bot 99Freelas

Este roadmap define as 4 fases de implementação do projeto. Cada item corresponde a um card no Kanban do projeto.

---

### 📌 Fase 1: Motor de Filtragem, Precificação e Propostas
- [x] **Card 1.1**: Configurar repositório, branches (`main`, `develop`) e skills no `.agents/skills`.
- [x] **Card 1.2**: Implementar modelo de dados de projetos e filtro de relevância (descarte de spam e clientes com histórico ruim).
- [x] **Card 1.3**: Criar algoritmo de precificação de entrada (cálculo de complexidade com desconto de penetração de mercado).
- [x] **Card 1.4**: Desenvolver o gerador de propostas humanizadas (prompt de copywriting baseado no `sales-automator`).
- [x] **Card 1.5**: Testes de simulação em projetos reais do 99Freelas sem envio (modo teste).

---

### 📌 Fase 2: Automação e Monitoramento no 99Freelas
- [x] **Card 2.1**: Script de login e persistência de sessão (armazenamento seguro de cookies).
- [x] **Card 2.2**: Crawler assíncrono para varredura do feed de novos projetos em tempo real.
- [x] **Card 2.3**: Sistema de notificação semiautomática (envio de alerta com proposta pronta para aprovação com 1 clique).
- [x] **Card 2.4**: Módulo de envio de propostas autenticado.

---

### 📌 Fase 3: Módulo de Conversação Inteligente
- [x] **Card 3.1**: Monitoramento da caixa de mensagens / chat do 99Freelas.
- [x] **Card 3.2**: Classificador de intenção do cliente (dúvida técnica, negociação de preço, prazo, fechamento).
- [x] **Card 3.3**: Gerador de respostas em tempo real com proteção de escopo (`no-free-work`).

---

### 📌 Fase 4: Painel de Controle (Dashboard) & Tarefas
- [x] **Card 4.1**: Backend de gestão de propostas e conexões gastas/restantes.
- [x] **Card 4.2**: Quadro Kanban interativo para tarefas dos projetos aceitos.
- [x] **Card 4.3**: Métricas de conversão e faturamento acumulado.

---

### 📌 Fase 5: Operação Contínua 24h & Modo Sniper
- [x] **Card 5.1**: Unificação do Monitor 24h diretamente no Painel Web (`http://localhost:5000`) com terminal de logs ao vivo e controle de pausa/ativação.
- [x] **Card 5.2**: Filtro Sniper calibrado para oportunidades de desenvolvimento (Python, Automação, APIs, Scraping, IA, Bots) e descarte silencioso de categorias fora de escopo.
- [x] **Card 5.3**: Motor de resiliência e auto-recuperação contínua 24h (retentativas com backoff exponencial, checagem contínua de sessão e rotação automática de logs).
- [x] **Card 5.4**: Inicialização automática no Windows (`shell:startup`) e modo silencioso em segundo plano (`iniciar_silencioso.vbs`, `parar_bot.bat`).

---

### 📌 Fase 6: WhatsApp Copilot, Controle Granular & Segurança/Redesign do Painel
- [x] **Card 6.1**: Autenticação e Segurança do Painel Web (Login Seguro & Proteção de Rotas).
- [x] **Card 6.2**: Redesign Visual Minimalista da UI (Dashboard Clean & Fila de Aprovação).
- [x] **Card 6.3**: Controle Granular de Varredura e Filtros de Busca (Tags, Categorias e Blacklist).
- [x] **Card 6.4**: WhatsApp Copilot — Aprovação de Conexões e Propostas com 1 Comando.
- [x] **Card 6.5**: Ponte Bidirecional WhatsApp ➔ Chat do 99Freelas (Notificação e Resposta).
- [x] **Card 6.6**: Relatório Periódico de 1 Hora no WhatsApp (Métricas e Execução).

---

### 📌 Fase 7: Estabilidade 24/7, Segurança & Pronto para Produção
- [x] **Card 7.1**: Segurança e Higiene de Credenciais (Pré-Produção — sem segredos no código).
- [x] **Card 7.2**: Servidor Concorrente (`ThreadingHTTPServer`), Watchdog do Monitor com Auto-Restart e `/health` Real.
- [x] **Card 7.3**: Persistência Atômica em Volume (`DATA_DIR`) e Gestão Real de Sessão/Cookies do 99Freelas.
- [x] **Card 7.4**: Submissão Configurável (`PROPOSAL_DRY_RUN`) e Fluxo Real de Aprovação de Propostas.
- [x] **Card 7.5**: Supervisor 24/7 no Windows (Auto-Restart, Lockfile, Logs e Detector Automático de Python).
- [x] **Card 7.6**: Infraestrutura Pronta para Produção 24/7 (Docker, Render/Railway/VPS, Docs e Validação Completa).

---

### 📌 Fase 8: Interação Inteligente 99Freelas, Radar ao Vivo & Gemini Proativo
- [x] **Card 8.1**: Crawler Inteligente 99Freelas (Ordenação por Mais Recentes, Multi-Categorias sem `break`, Paginação, Buscas `?q=` e Persistência Rica).
- [x] **Card 8.2**: Painel Radar ao Vivo & Feed Interativo (Barra Radar, Botão **Buscar Agora**, KPIs Reais, Motivos da Triagem, Modal de Detalhes e Reavaliação de Feed).
- [x] **Card 8.3**: Gemini Proativo na Geração de Propostas, Refino Rápido de Tom (*Mais Direta*, *Mais Técnica*, *Com Perguntas*) e Diagnóstico Real no Painel.
- [x] **Card 8.4**: Suíte de Testes Automatizados da Fase 8, Kanban no GitHub e Deploy Validado no Render.

---

### 📌 Fase 9: Telegram Copilot Interativo em Tempo Real
- [x] **Card 9.1**: Motor Telegram Interativo com Botões Inline (`✅ Aprovar`, `❌ Descartar`, `⚡ Refinar Gemini`, `🤖 IA`, `✍️ Proposta`), Comandos (`/menu`, `/status`, `/fila`, `/feed`, `/buscar`, `/logs`, `/resumo`, `/modo`) e Pareamento Automático de `chat_id`.
- [x] **Card 9.2**: Webhook Público `/api/webhook/telegram`, Alertas Proativos em Tempo Real no Monitor e Modal/Pill **✈️ Telegram** no Painel Web.
- [x] **Card 9.3**: Testes Automatizados (`test_phase9_telegram.py`), Deploy no Render e Ativação do Webhook Oficial no `@Gabriel99freelasbot`.

---

### 📌 Fase 10: Operação Elite 99Freelas (Propostas 1 a 5)
- [x] **Card 10.1 (Proposta 1)**: Ponte Real de Chat do 99Freelas → Telegram & Respostas com Gemini (`freelas_client.py`, polling real de mensagens, alertas com botões inline `📤 Enviar Resposta IA` / `✨ Reescrever`, `/chat`, `/r` e Caixa Real no Painel Web).
- [x] **Card 10.2 (Proposta 2)**: Enriquecimento Real do Projeto + Perfil/Portfólio Pessoal no Gemini (`parse_project_detail_page`, `fetch_and_enrich_project`, aba **👤 Meu Portfólio IA** e injeção automática nos prompts do Gemini).
- [x] **Card 10.3 (Proposta 3)**: Persistência Real na Nuvem (`cloud_sync.py` com Sync automático em repositório privado GitHub / Gist privado + `TELEGRAM_CHAT_ID` fixo no Render).
- [x] **Card 10.4 (Proposta 4)**: Acompanhamento Real de `/my-proposals` (`proposals_tracker.py` atualizando Kanban/KPIs + alertas no Telegram) + Ajuste Rápido de Preço (`[💰 -15%]`, `[💰 +15%]`, `/preco` e `/propostas`).
- [x] **Card 10.5 (Proposta 5)**: Modo Sniper por Frescor (`cp-datetime` no parser, bônus `+15/+8 pts` para recém-publicados, badge `🔥 há Xm` no Feed) + Calibragem de Filtros pelo Telegram (`/filtros`, `/blacklist`, `/busca`).

---

### 📌 Fase 11: Busca Ágil de Projetos & Central de Propostas
- [x] **Card 11.1**: Correções de Precisão & Fluxo Base (orçamento "A combinar" sem fallback falso, atualização contínua de concorrência `proposals_count`, enriquecimento + anti-duplicidade na geração manual, preservação de frescor/skills no Reavaliar Feed, `get_status()` dinâmico e varredura paralela controlada `Semaphore=3`).
- [x] **Card 11.2**: Busca Instantânea sob Demanda (`POST /api/projects/quick-search` + `/buscar <termo>` no Telegram), Importar Projeto por Link do 99Freelas (`POST /api/projects/import-url` + colar URL direto no Telegram), Feed Inteligente (ordenação, chips rápidos, paginação e filtros no `/feed` do Telegram) e Presets 1-clique na aba Filtros.
- [x] **Card 11.3**: Central de Propostas Completa (`⏳ Pendentes`, `🚀 Enviadas & 99Freelas` com sync `/my-proposals`, `🗑️ Descartadas`), Modal de Revisão Turbinado (briefing visível, edição de preço e prazo, `-15%/+15%`, rascunho, copiar, contador `X/3000`, instrução livre para o Gemini, alerta de concorrência atualizada, limpeza em lote de saturadas) e comando `/prazo` no Telegram.
- [x] **Card 11.4**: Suíte de Testes Automatizados da Fase 11 (`test_phase11_flow_improvements.py`) e validação completa sem regressões.

---

### 📌 Fase 12: Motor de Conversão & Fechamento
- [x] **Card 12.1**: Precificação Inteligente com Gemini (`estimated_hours`, `suggested_delivery_days`, `complexity`) + Modos de Estratégia (`🎯 Conquista -30%`, `⚖️ Equilibrado -15%`, `💎 Premium 0%`) no Painel Web e Telegram (`/estrategia`).
- [x] **Card 12.2**: Radar de Follow-up Inteligente (24h/48h) com detecção de conversas paradas, cooldown anti-spam, geração humana com Gemini, painel na aba Chat e comando `/followup` no Telegram.
- [x] **Card 12.3**: Assistente de Fechamento no Chat com 1 clique (`📋 Mini-Escopo` e `🛡️ Orçar Extra / No-Free-Work`) no Painel Web e no Telegram.
- [x] **Card 12.4**: Analytics de Conversão (`analytics.py`, aba **📊 Conversão** no Painel Web e `/conversao` no Telegram) com funil real, quebras por estilo/concorrência/preço/tag e diagnóstico IA.
- [x] **Card 12.5**: Suíte de Testes Automatizados da Fase 12 (`test_phase12_conversion_engine.py`), validação JS e deploy em produção.

---

### 📌 Fase 13: Blindagem de Propostas, Alta Resposta & Velocidade Sniper na VPS
- [x] **Card 13.1**: Blindagem Gemini (`maxOutputTokens=4096`, detecção `MAX_TOKENS`, exclusão de `thought` parts, `is_proposal_text_complete`), trava de qualidade obrigatória no Auto-Envio (`used_gemini=True` + texto completo) e correção do limite dinâmico no relatório WhatsApp.
- [x] **Card 13.2**: Copywriting de Alta Resposta no `gemini.py` (5–7 linhas escaneáveis no celular, inclusão natural do portfólio real, fechamento de baixo atrito/risco zero + pergunta de 10s) e rejeição estrita de projetos não-dev no `evaluate_project()`.
- [x] **Card 13.3**: Filtro Sniper Dev (`web-mobile-e-software` + buscas dev cirúrgicas), estratégia **Conquista (-30%)**, `max_proposals=15` e cadência rápida de **90s** na VPS São Paulo.
- [x] **Card 13.4**: Radar Proativo de Follow-up no Telegram (`dispatch_proactive_followup_alerts` em horário comercial 09h–21h com anti-spam 48h, teto diário e filtro automático de projetos fechados/cancelados).
- [x] **Card 13.5**: Suíte de Testes Automatizados da Fase 13 (`test_phase13_conversion_boost.py`), auto-deploy na VPS São Paulo e validação em produção.

---

### 📌 Fase 14: Qualidade do Cliente, Chat Contextual, Aprendizado IA & Observabilidade VPS
- [x] **Card 14.1 (#54)**: Qualidade do Cliente no Score (extração de projetos publicados/pagos/nota/último acesso, bônus/penalização no `ProjectFilter`, persistência no banco e selo de qualidade no Feed Web, Modal, Fila e alertas do Telegram).
- [x] **Card 14.2 (#55)**: Chat IA com Contexto Completo (injeção do briefing completo + proposta/valor/prazo enviados em `_generate_smart_reply()` e `gemini_service.answer_client_message()` + botões rápidos `📋 Mini-Escopo` e `🛡️ Orçar Extra` no alerta de nova mensagem no Telegram).
- [x] **Card 14.3 (#56)**: Aprendizado Contínuo com Aprovações e Descartes Reais (coleta automática dos últimos 5 aprovados/enviados e 5 descartados manualmente em `db.get_learning_examples()`, injeção few-shot em `gemini_service.evaluate_project()` e botões rápidos de motivo ao descartar no Telegram).
- [x] **Card 14.4 (#57)**: Observabilidade da VPS & Chat ao Vivo no `/status` do Telegram (RAM, disco, tamanho do DB, último ping do chat e CloudSync) + higiene do `.env` Docker.

---

### 📌 Fase 15: Motor de Conversão & Precisão Sniper 2.0
- [x] **Card 15.1**: Enriquecimento Pré-Gemini (pré-triagem gratuita `pre_screen` + briefing completo antes da avaliação IA).
- [x] **Card 15.2**: Perfil Freelancer 2.0 (cases reais, QA/UX e link de portfólio dinâmico no Gemini).
- [x] **Card 15.3**: Expansão do Filtro Sniper para QA/UX, Mobile (React Native/Expo) e Java.
- [x] **Card 15.4**: Sinais de Compra no Score (bônus cliente online recentemente + tratamento de projetos exclusivos Pro).
- [x] **Card 15.5**: Priorização por Score na Varredura antes de alocar cota diária.
- [x] **Card 15.6**: Estilo Inteligente (Analytics A/B `recommend_proposal_style`) e Auto-Deploy da VPS.

---

### 📌 Fase 16: Auditoria Geral, Blindagem de Segurança & Correções de Fluxo
- [x] **Card 16.1 (#64)**: Blindagem de Webhooks (`WHATSAPP_WEBHOOK_SECRET` + validação de remetente, `X-Telegram-Bot-Api-Secret-Token` no Telegram), IP real atrás de proxy (`X-Forwarded-For`/`CF-Connecting-IP`), cookie `Secure` em HTTPS e mascaramento da `api_key` do WhatsApp.
- [x] **Card 16.2 (#65)**: Thread-safety no `Database` (`RLock` + snapshot seguro para CloudSync), trava atômica anti-duplicidade (`submitting` + rollback) em `approve_proposal()`, persistência do modo `LIVE/DRY-RUN` no banco e preservação de `client_last_seen` em `build_project_from_dict()`.
- [x] **Card 16.3 (#66)**: Correção da triagem IA com parâmetro explícito `use_ai` (Reavaliar Feed em lote sem queimar cota Gemini), correção de sobrescrita de `GEMINI_MODEL` (`gemini-2.5-flash-lite` + `DATA_DIR`), fallback de propostas sem `R$` e métricas reais de envio/conversão no `DashboardService`.
- [x] **Card 16.4 (#67)**: Correções na Ponte de Chat (eliminação de chamada dupla ao Gemini e `get_conversation_messages`, preço real no fallback, remoção de Markdown `**`, preservação de estado em `DRY-RUN`), alerta de sessão HTML no Telegram, follow-up `Reescrever` por conversa exata e propagação completa no `FreelasParser`.
- [x] **Card 16.5 (#68)**: Lock compartilhado entre varredura manual e loop automático, chamadas bloqueantes em `asyncio.to_thread()`, enfileiramento de rascunhos quando cota diária estiver cheia e melhoria de detecção (`JSESSIONID`) no `browser_login.py`.
- [x] **Card 16.6 (#69)**: Isolamento total do `pytest` em `tests/conftest.py` (sem vazar `.env`/Telegram/Gemini/logs), validação do template `deploy/github-deploy-vps.yml` e suíte `tests/test_phase16_audit_fixes.py`.







