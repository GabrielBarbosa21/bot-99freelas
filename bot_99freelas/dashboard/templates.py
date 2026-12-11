"""Templates HTML modernos e minimalistas para o Dashboard Web (Card 6.2)."""

DASHBOARD_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Bot 99Freelas | Painel Operacional</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
    <style>
        body { font-family: 'Inter', sans-serif; }
        .font-mono-code { font-family: 'JetBrains Mono', monospace; }
        ::-webkit-scrollbar { width: 6px; height: 6px; }
        ::-webkit-scrollbar-track { background: #090d16; }
        ::-webkit-scrollbar-thumb { background: #1e293b; border-radius: 3px; }
        ::-webkit-scrollbar-thumb:hover { background: #334155; }
    </style>
</head>
<body class="bg-slate-950 text-slate-100 min-h-screen flex flex-col antialiased">
    <!-- Header Minimalista -->
    <header class="border-b border-slate-800/80 bg-slate-900/90 backdrop-blur sticky top-0 z-40">
        <div class="max-w-7xl mx-auto px-4 sm:px-6 h-14 flex items-center justify-between">
            <div class="flex items-center space-x-3">
                <div class="flex items-center space-x-2">
                    <span class="text-xl">⚡</span>
                    <span class="font-bold text-base text-white tracking-tight">Bot 99Freelas</span>
                </div>

                <!-- Status Pills -->
                <div class="hidden sm:flex items-center space-x-2 pl-2 border-l border-slate-800">
                    <span id="badge-monitor" class="px-2 py-0.5 rounded-full text-[11px] font-medium bg-slate-800 text-slate-400 border border-slate-700">
                        Carregando...
                    </span>
                    <button onclick="toggleSubmissionMode()" id="badge-mode" class="px-2 py-0.5 rounded-full text-[11px] font-medium bg-amber-500/10 hover:bg-amber-500/20 text-amber-300 border border-amber-500/20 transition cursor-pointer" title="Clique para alternar entre DRY-RUN (simulação) e LIVE (envio real no 99Freelas)">
                        🧪 DRY-RUN
                    </button>
                    <button onclick="openLoginModal()" id="badge-session" class="px-2 py-0.5 rounded-full text-[11px] font-medium bg-slate-800 hover:bg-slate-700 text-slate-400 border border-slate-700 transition cursor-pointer">
                        🔑 Sessão
                    </button>
                    <button onclick="openAIModal()" id="badge-ai" class="px-2 py-0.5 rounded-full text-[11px] font-medium bg-purple-500/10 hover:bg-purple-500/20 text-purple-300 border border-purple-500/20 transition cursor-pointer">
                        ✨ Gemini IA
                    </button>
                    <button onclick="openTelegramModal()" id="badge-telegram" class="px-2 py-0.5 rounded-full text-[11px] font-medium bg-sky-500/10 hover:bg-sky-500/20 text-sky-300 border border-sky-500/20 transition cursor-pointer">
                        ✈️ Telegram
                    </button>
                    <button onclick="triggerCloudSync()" id="badge-cloud" class="px-2 py-0.5 rounded-full text-[11px] font-medium bg-slate-800 hover:bg-slate-700 text-slate-400 border border-slate-700 transition cursor-pointer" title="Backup automático do banco na nuvem privada">
                        ☁️ Nuvem
                    </button>
                    <button onclick="openWhatsAppModal()" id="badge-whatsapp" class="px-2 py-0.5 rounded-full text-[11px] font-medium bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-300 border border-emerald-500/20 transition cursor-pointer">
                        📱 WhatsApp
                    </button>
                </div>
            </div>

            <!-- Ações do Topo -->
            <div class="flex items-center space-x-2">
                <button id="btn-scan-now-top" onclick="triggerScanNow()" class="text-xs font-semibold px-3 py-1.5 rounded-lg border transition shadow-sm bg-indigo-600 hover:bg-indigo-500 text-white border-indigo-500/30 flex items-center space-x-1.5" title="Executar varredura imediata no 99Freelas">
                    <span>⚡</span>
                    <span class="hidden md:inline">Buscar Agora</span>
                </button>
                <button id="btn-toggle-monitor" onclick="toggleMonitor()" class="text-xs font-semibold px-3 py-1.5 rounded-lg border transition shadow-sm bg-emerald-600 hover:bg-emerald-500 text-white border-emerald-500/30 flex items-center space-x-1.5">
                    <span id="icon-monitor">▶</span>
                    <span id="label-monitor">Iniciar Monitor</span>
                </button>
                <button onclick="fetchData()" title="Atualizar dados" class="text-xs bg-slate-800 hover:bg-slate-700 text-slate-300 px-2.5 py-1.5 rounded-lg border border-slate-700 transition">
                    🔄
                </button>
                <button onclick="openWhatsAppModal()" title="WhatsApp Copilot" class="text-xs bg-emerald-950/60 hover:bg-emerald-900/60 text-emerald-300 px-2.5 py-1.5 rounded-lg border border-emerald-800/40 transition">
                    📱
                </button>
                <button onclick="openAIModal()" title="Configurações IA" class="text-xs bg-purple-950/60 hover:bg-purple-900/60 text-purple-300 px-2.5 py-1.5 rounded-lg border border-purple-800/40 transition">
                    🤖
                </button>
                <button onclick="openLoginModal()" title="Conta 99Freelas" class="text-xs bg-indigo-950/60 hover:bg-indigo-900/60 text-indigo-300 px-2.5 py-1.5 rounded-lg border border-indigo-800/40 transition">
                    🔑
                </button>
                <a href="/logout" title="Sair do painel" class="text-xs bg-slate-800 hover:bg-rose-500/20 text-slate-400 hover:text-rose-300 px-2.5 py-1.5 rounded-lg border border-slate-700 transition">
                    🚪 Sair
                </a>
            </div>
        </div>
    </header>

    <main class="max-w-7xl mx-auto px-4 sm:px-6 py-6 space-y-6 flex-1 w-full">
        <!-- Banner de Sessão Desconectada (apenas se expirada) -->
        <div id="session-alert-banner" class="hidden bg-amber-500/10 border border-amber-500/30 rounded-xl p-3.5 flex items-center justify-between text-xs text-amber-200">
            <div class="flex items-center space-x-2">
                <span class="text-base">⚠️</span>
                <span><strong>Sessão desconectada:</strong> Faça login para despachar propostas e monitorar oportunidades com precisão.</span>
            </div>
            <button onclick="openLoginModal()" class="bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold px-3 py-1 rounded-lg transition text-[11px]">
                Conectar Conta
            </button>
        </div>

        <!-- Toast de Feedback Interativo -->
        <div id="toast-banner" class="hidden fixed bottom-5 right-5 z-50 max-w-md bg-slate-900 border border-indigo-500/40 text-slate-100 text-xs px-4 py-3 rounded-xl shadow-2xl flex items-center space-x-2.5">
            <span id="toast-icon">✨</span>
            <span id="toast-message"></span>
        </div>

        <!-- BARRA RADAR AO VIVO (Card 8.2) -->
        <div class="bg-slate-900/90 border border-slate-800 rounded-2xl p-4 space-y-3 shadow-sm">
            <div class="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
                <div class="space-y-1">
                    <div class="flex items-center flex-wrap gap-2">
                        <span class="inline-flex items-center space-x-1.5 text-xs font-bold text-white">
                            <span id="radar-pulse" class="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span>
                            <span>📡 Radar 99Freelas ao Vivo</span>
                        </span>
                        <span id="radar-last-scan" class="text-[11px] text-slate-400">Última varredura: carregando...</span>
                        <span id="radar-countdown" class="text-[11px] font-mono-code px-2 py-0.5 rounded bg-slate-800 text-sky-300 border border-slate-700">--s</span>
                    </div>
                    <div id="radar-summary-line" class="text-[11px] text-slate-400">
                        Carregando fontes e filtros ativos do monitor...
                    </div>
                </div>

                <div class="flex items-center flex-wrap gap-2">
                    <button id="btn-scan-now" onclick="triggerScanNow()" class="text-xs bg-indigo-600 hover:bg-indigo-500 text-white font-semibold px-3 py-1.5 rounded-lg transition shadow flex items-center space-x-1.5">
                        <span>⚡</span>
                        <span>Buscar Agora</span>
                    </button>
                    <button id="btn-reeval-feed" onclick="reEvaluateFeed()" class="text-xs bg-slate-800 hover:bg-slate-700 text-slate-200 px-3 py-1.5 rounded-lg border border-slate-700 transition">
                        🔄 Reavaliar Feed
                    </button>
                    <button onclick="switchTab('tab-filters')" class="text-xs bg-slate-800/70 hover:bg-slate-700 text-slate-300 px-3 py-1.5 rounded-lg border border-slate-700 transition">
                        🎯 Editar Busca
                    </button>
                </div>
            </div>

            <!-- Chips visuais do que o bot está buscando -->
            <div id="radar-active-chips" class="flex flex-wrap items-center gap-1.5 pt-2 border-t border-slate-800/80 text-[11px]">
                <span class="text-slate-500">Carregando critérios de busca...</span>
            </div>
        </div>

        <!-- 4 KPIs Diretos & Concisos -->
        <div class="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
            <div class="bg-slate-900/80 border border-slate-800 p-4 rounded-xl">
                <div class="flex items-center justify-between text-xs text-slate-400">
                    <span>Conexões Diárias</span>
                    <span id="kpi-connections-limit-top">⚡ Limite: 3</span>
                </div>
                <div class="mt-2 flex items-baseline space-x-2">
                    <span id="kpi-connections-used" class="text-2xl font-bold text-white">0</span>
                    <span id="kpi-connections-limit-sub" class="text-xs text-slate-400">/ 3 usadas hoje</span>
                </div>
                <div class="mt-2 w-full bg-slate-800 rounded-full h-1.5 overflow-hidden">
                    <div id="kpi-connections-bar" class="bg-indigo-500 h-1.5 rounded-full transition-all duration-500" style="width: 0%"></div>
                </div>
            </div>

            <div class="bg-slate-900/80 border border-slate-800 p-4 rounded-xl relative overflow-hidden">
                <div class="text-xs text-slate-400 flex items-center justify-between">
                    <span>Fila de Aprovação</span>
                    <span id="kpi-pending-pulse" class="hidden w-2 h-2 rounded-full bg-amber-400 animate-pulse"></span>
                </div>
                <div class="mt-2 flex items-baseline space-x-2">
                    <span id="kpi-pending-count" class="text-2xl font-bold text-amber-300">0</span>
                    <span class="text-xs text-slate-400">aguardando revisão</span>
                </div>
                <div class="text-[11px] text-slate-500 mt-1.5">Human-in-the-Loop Ativo</div>
            </div>

            <div class="bg-slate-900/80 border border-slate-800 p-4 rounded-xl">
                <div class="text-xs text-slate-400">Oportunidades Vistas</div>
                <div class="mt-2 flex items-baseline space-x-2">
                    <span id="kpi-projects-count" class="text-2xl font-bold text-white">0</span>
                    <span id="kpi-conversion-rate" class="text-xs text-emerald-400 font-medium">0% aprovados</span>
                </div>
                <div class="text-[11px] text-slate-500 mt-1.5">Filtro Sniper Ativo</div>
            </div>

            <div class="bg-slate-900/80 border border-slate-800 p-4 rounded-xl">
                <div class="text-xs text-slate-400">Faturamento Total & Pipeline</div>
                <div class="mt-2 flex items-baseline space-x-2">
                    <span id="kpi-revenue" class="text-2xl font-bold text-emerald-400">R$ 0</span>
                </div>
                <div id="kpi-pipeline" class="text-[11px] text-slate-500 mt-1.5">Pipeline: R$ 0,00</div>
            </div>
        </div>

        <!-- Navegação por Abas (Clean Tabs) -->
        <div class="border-b border-slate-800/80 flex items-center space-x-2 text-xs font-semibold overflow-x-auto pb-px">
            <button onclick="switchTab('tab-proposals')" id="nav-tab-proposals" class="px-4 py-2.5 border-b-2 border-indigo-500 text-white flex items-center space-x-2 transition">
                <span>📋 Fila de Aprovação</span>
                <span id="tab-proposals-badge" class="bg-amber-500/20 text-amber-300 text-[10px] px-1.5 py-0.2 rounded-full font-bold">0</span>
            </button>
            <button onclick="switchTab('tab-feed')" id="nav-tab-feed" class="px-4 py-2.5 border-b-2 border-transparent text-slate-400 hover:text-slate-200 transition flex items-center space-x-1.5">
                <span>📡 Feed de Projetos</span>
                <span id="tab-feed-badge" class="bg-slate-800 text-slate-300 text-[10px] px-1.5 py-0.2 rounded-full font-bold">0</span>
            </button>
            <button onclick="switchTab('tab-kanban')" id="nav-tab-kanban" class="px-4 py-2.5 border-b-2 border-transparent text-slate-400 hover:text-slate-200 transition flex items-center space-x-1.5">
                <span>📊 Quadro de Tarefas</span>
            </button>
            <button onclick="switchTab('tab-logs')" id="nav-tab-logs" class="px-4 py-2.5 border-b-2 border-transparent text-slate-400 hover:text-slate-200 transition flex items-center space-x-1.5">
                <span>🖥️ Terminal de Logs</span>
            </button>
            <button onclick="switchTab('tab-filters')" id="nav-tab-filters" class="px-4 py-2.5 border-b-2 border-transparent text-slate-400 hover:text-slate-200 transition flex items-center space-x-1.5">
                <span>🎯 Filtros de Busca</span>
            </button>
            <button onclick="switchTab('tab-chat')" id="nav-tab-chat" class="px-4 py-2.5 border-b-2 border-transparent text-slate-400 hover:text-slate-200 transition flex items-center space-x-1.5">
                <span>💬 Chat 99Freelas & IA</span>
                <span id="tab-chat-badge" class="bg-sky-500/20 text-sky-300 text-[10px] px-1.5 py-0.2 rounded-full font-bold">0</span>
            </button>
            <button onclick="switchTab('tab-analytics'); fetchConversionAnalytics();" id="nav-tab-analytics" class="px-4 py-2.5 border-b-2 border-transparent text-slate-400 hover:text-slate-200 transition flex items-center space-x-1.5">
                <span>📊 Conversão</span>
            </button>
            <button onclick="switchTab('tab-profile')" id="nav-tab-profile" class="px-4 py-2.5 border-b-2 border-transparent text-slate-400 hover:text-slate-200 transition flex items-center space-x-1.5">
                <span>👤 Meu Portfólio IA</span>
            </button>
        </div>

        <!-- Conteúdo das Abas -->

        <!-- ABA 1: CENTRAL DE PROPOSTAS (HUMAN-IN-THE-LOOP + HISTÓRICO 99F - CARD 11.3) -->
        <section id="tab-proposals" class="tab-content space-y-4">
            <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                    <h2 class="text-sm font-bold text-white">Central de Propostas</h2>
                    <p class="text-xs text-slate-400">Revise, ajuste preço/prazo com IA, acompanhe envios reais no 99Freelas e gerencie descartes sem perder controle das conexões.</p>
                </div>
                <div class="flex items-center flex-wrap gap-2">
                    <button onclick="cleanupSaturatedProposals()" title="Descarta pendentes cujo projeto já estourou a concorrência máxima" class="text-xs bg-rose-500/10 hover:bg-rose-500/20 text-rose-300 px-3 py-1.5 rounded-lg border border-rose-500/30 transition">
                        🧹 Limpar Saturadas
                    </button>
                    <button onclick="syncMyProposals99F()" id="btn-sync-my-proposals" class="text-xs bg-indigo-600/20 hover:bg-indigo-600/35 text-indigo-200 px-3 py-1.5 rounded-lg border border-indigo-500/30 transition">
                        🔄 Sincronizar 99Freelas
                    </button>
                    <button onclick="refreshProposalsCenter()" class="text-xs bg-slate-800 hover:bg-slate-700 text-slate-300 px-3 py-1.5 rounded-lg border border-slate-700 transition">
                        ↻ Atualizar
                    </button>
                </div>
            </div>

            <!-- Sub-abas da Central de Propostas -->
            <div class="flex items-center flex-wrap gap-2 border-b border-slate-800/80 pb-2 text-xs">
                <button onclick="switchProposalsSubTab('pending')" id="prop-subtab-pending" class="prop-subtab-btn px-3 py-1.5 rounded-lg bg-indigo-600/20 text-indigo-200 border border-indigo-500/40 font-semibold transition flex items-center space-x-1.5">
                    <span>⏳ Fila de Aprovação</span>
                    <span id="prop-subbadge-pending" class="bg-amber-500/20 text-amber-300 text-[10px] px-1.5 rounded-full font-bold">0</span>
                </button>
                <button onclick="switchProposalsSubTab('sent')" id="prop-subtab-sent" class="prop-subtab-btn px-3 py-1.5 rounded-lg bg-slate-900 text-slate-400 hover:text-slate-200 border border-slate-800 transition flex items-center space-x-1.5">
                    <span>🚀 Enviadas &amp; 99Freelas</span>
                    <span id="prop-subbadge-sent" class="bg-slate-800 text-slate-300 text-[10px] px-1.5 rounded-full font-bold">0</span>
                </button>
                <button onclick="switchProposalsSubTab('rejected')" id="prop-subtab-rejected" class="prop-subtab-btn px-3 py-1.5 rounded-lg bg-slate-900 text-slate-400 hover:text-slate-200 border border-slate-800 transition flex items-center space-x-1.5">
                    <span>🗑️ Descartadas</span>
                    <span id="prop-subbadge-rejected" class="bg-slate-800 text-slate-400 text-[10px] px-1.5 rounded-full font-bold">0</span>
                </button>
            </div>

            <!-- Sub-aba 1: Lista de Propostas Pendentes -->
            <div id="pending-proposals-list" class="space-y-3">
                <div class="bg-slate-900/60 border border-slate-800/80 rounded-xl p-8 text-center text-slate-500 text-xs">
                    <span class="text-2xl block mb-2">☕</span>
                    Tudo limpo! Nenhuma proposta pendente no momento. Quando o monitor identificar oportunidades com score alto, elas aparecerão aqui.
                </div>
            </div>

            <!-- Sub-aba 2: Propostas Enviadas & Status Real no 99Freelas -->
            <div id="sent-proposals-list" class="hidden space-y-3"></div>

            <!-- Sub-aba 3: Propostas Descartadas -->
            <div id="rejected-proposals-list" class="hidden space-y-3"></div>
        </section>

        <!-- ABA 2: FEED DO 99FREELAS (BUSCA INSTANTÂNEA, IMPORTAR LINK & FEED INTELIGENTE - CARD 8.2 & 11.2) -->
        <section id="tab-feed" class="tab-content hidden space-y-4">
            <!-- Barra de Descoberta Rápida: Busca Sob Demanda + Importar Link Direto -->
            <div class="grid grid-cols-1 lg:grid-cols-2 gap-3">
                <div class="bg-slate-900/80 border border-slate-800 rounded-xl p-3.5 space-y-2">
                    <div class="flex items-center justify-between">
                        <span class="text-xs font-semibold text-sky-300">🔎 Busca Instantânea no 99Freelas</span>
                        <span class="text-[10px] text-slate-500">Pesquisa ao vivo sem alterar filtros fixos</span>
                    </div>
                    <div class="flex items-center gap-2">
                        <input type="text" id="quick-search-input" onkeydown="if(event.key==='Enter') runQuickSearch99F()"
                            placeholder="Ex.: n8n, bot whatsapp, scraping, excel, fastapi..."
                            class="flex-1 bg-slate-950 border border-slate-700/80 rounded-lg px-3 py-1.5 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-sky-500">
                        <button id="btn-quick-search" onclick="runQuickSearch99F()"
                            class="text-xs bg-sky-600 hover:bg-sky-500 text-white font-semibold px-3.5 py-1.5 rounded-lg transition whitespace-nowrap shadow">
                            🔎 Buscar no 99F
                        </button>
                    </div>
                </div>

                <div class="bg-slate-900/80 border border-slate-800 rounded-xl p-3.5 space-y-2">
                    <div class="flex items-center justify-between">
                        <span class="text-xs font-semibold text-emerald-300">🔗 Importar Link de Projeto (1 Clique ➔ Proposta IA)</span>
                        <span class="text-[10px] text-slate-500">Lê briefing completo + gera proposta</span>
                    </div>
                    <div class="flex items-center gap-2">
                        <input type="url" id="import-url-input" onkeydown="if(event.key==='Enter') importProjectByUrl()"
                            placeholder="Cole https://www.99freelas.com.br/project/..."
                            class="flex-1 bg-slate-950 border border-slate-700/80 rounded-lg px-3 py-1.5 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-emerald-500">
                        <button id="btn-import-url" onclick="importProjectByUrl()"
                            class="text-xs bg-emerald-600 hover:bg-emerald-500 text-white font-semibold px-3.5 py-1.5 rounded-lg transition whitespace-nowrap shadow">
                            ⚡ Importar &amp; Propor
                        </button>
                    </div>
                </div>
            </div>

            <div class="flex items-center justify-between flex-wrap gap-3">
                <div>
                    <h2 class="text-sm font-bold text-white">Projetos Identificados no 99Freelas</h2>
                    <p class="text-xs text-slate-400">Filtre, ordene por score ou frescor, clique para ver o briefing completo ou gerar proposta com Gemini.</p>
                </div>
                <div class="flex items-center flex-wrap gap-2">
                    <input type="text" id="feed-search-input" oninput="feedPage=1; applyFeedFilters()" placeholder="🔎 Filtrar título, motivo ou tag..."
                        class="bg-slate-950 border border-slate-700/80 rounded-lg px-3 py-1.5 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-indigo-500 w-52">
                    <select id="feed-sort-select" onchange="feedPage=1; applyFeedFilters()"
                        class="bg-slate-950 border border-slate-700/80 rounded-lg px-2.5 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-indigo-500">
                        <option value="recent">🕒 Mais Recentes</option>
                        <option value="score">⭐ Maior Score</option>
                        <option value="competition">👥 Menor Concorrência</option>
                        <option value="budget">💰 Maior Orçamento</option>
                    </select>
                    <button onclick="filterProjectsTable('all', this)" class="feed-filter-btn px-2.5 py-1 rounded-md text-xs bg-slate-800 text-white font-medium">Todos</button>
                    <button onclick="filterProjectsTable('approved', this)" class="feed-filter-btn px-2.5 py-1 rounded-md text-xs text-slate-400 hover:text-white">Aprovados</button>
                    <button onclick="filterProjectsTable('rejected', this)" class="feed-filter-btn px-2.5 py-1 rounded-md text-xs text-slate-400 hover:text-white">Descartados</button>
                </div>
            </div>

            <!-- Chips Rápidos de Filtro do Feed -->
            <div class="flex items-center flex-wrap gap-1.5 text-[11px]">
                <span class="text-slate-500 mr-1">Atalhos:</span>
                <button type="button" id="chip-feed-fresh" onclick="toggleFeedChip('fresh')" class="px-2.5 py-1 rounded-full bg-slate-900 border border-slate-800 text-slate-300 hover:border-amber-500/40 transition">🔥 Recentes (&lt;2h)</button>
                <button type="button" id="chip-feed-lowcomp" onclick="toggleFeedChip('lowcomp')" class="px-2.5 py-1 rounded-full bg-slate-900 border border-slate-800 text-slate-300 hover:border-emerald-500/40 transition">👥 ≤5 propostas</button>
                <button type="button" id="chip-feed-exclusive" onclick="toggleFeedChip('exclusive')" class="px-2.5 py-1 rounded-full bg-slate-900 border border-slate-800 text-slate-300 hover:border-amber-500/40 transition">⭐ Exclusivo Pro</button>
                <button type="button" id="chip-feed-unproposed" onclick="toggleFeedChip('unproposed')" class="px-2.5 py-1 rounded-full bg-slate-900 border border-slate-800 text-slate-300 hover:border-indigo-500/40 transition">✨ Sem proposta ainda</button>
                <span id="feed-results-counter" class="ml-auto text-[11px] text-slate-500"></span>
            </div>

            <div class="bg-slate-900/80 border border-slate-800 rounded-xl overflow-hidden shadow-sm">
                <div class="overflow-x-auto">
                    <table class="w-full text-left text-xs">
                        <thead class="bg-slate-950/60 text-slate-400 font-semibold border-b border-slate-800">
                            <tr>
                                <th class="px-4 py-3">Projeto & Motivo da Triagem</th>
                                <th class="px-4 py-3">Orçamento</th>
                                <th class="px-4 py-3">Concorrência</th>
                                <th class="px-4 py-3">Score IA</th>
                                <th class="px-4 py-3">Status</th>
                                <th class="px-4 py-3 text-right">Ações</th>
                            </tr>
                        </thead>
                        <tbody id="projects-table" class="divide-y divide-slate-800/60 text-slate-300">
                            <tr>
                                <td colspan="6" class="px-4 py-6 text-center text-slate-500">Aguardando registros do monitor...</td>
                            </tr>
                        </tbody>
                    </table>
                </div>
                <!-- Paginação do Feed -->
                <div id="feed-pagination-bar" class="hidden flex items-center justify-between px-4 py-2.5 bg-slate-950/50 border-t border-slate-800 text-xs text-slate-400">
                    <span id="feed-page-info">Página 1 de 1</span>
                    <div class="flex items-center space-x-2">
                        <button type="button" id="btn-feed-prev" onclick="changeFeedPage(-1)" class="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 disabled:opacity-40 transition">◀ Anterior</button>
                        <button type="button" id="btn-feed-next" onclick="changeFeedPage(1)" class="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 disabled:opacity-40 transition">Próxima ▶</button>
                    </div>
                </div>
            </div>
        </section>

        <!-- ABA 3: QUADRO KANBAN -->
        <section id="tab-kanban" class="tab-content hidden space-y-4">
            <div class="flex items-center justify-between">
                <div>
                    <h2 class="text-sm font-bold text-white">Quadro de Execução e Tarefas (Kanban)</h2>
                    <p class="text-xs text-slate-400">Acompanhamento ágil das entregas de projetos aceitos.</p>
                </div>
                <button onclick="promptNewTask()" class="text-xs bg-indigo-600 hover:bg-indigo-500 text-white px-3 py-1.5 rounded-lg transition font-semibold">
                    + Nova Tarefa
                </button>
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                <div class="bg-slate-900/60 border border-slate-800 rounded-xl p-3">
                    <div class="flex items-center justify-between text-xs font-semibold text-slate-300 mb-3 pb-2 border-b border-slate-800">
                        <span>A Fazer</span>
                        <span id="badge-todo" class="bg-slate-800 px-2 py-0.5 rounded text-[10px]">0</span>
                    </div>
                    <div id="col-todo" class="space-y-2 min-h-[200px]"></div>
                </div>

                <div class="bg-slate-900/60 border border-slate-800 rounded-xl p-3">
                    <div class="flex items-center justify-between text-xs font-semibold text-sky-300 mb-3 pb-2 border-b border-slate-800">
                        <span>Em Andamento</span>
                        <span id="badge-inprogress" class="bg-sky-950/60 text-sky-400 px-2 py-0.5 rounded text-[10px]">0</span>
                    </div>
                    <div id="col-inprogress" class="space-y-2 min-h-[200px]"></div>
                </div>

                <div class="bg-slate-900/60 border border-slate-800 rounded-xl p-3">
                    <div class="flex items-center justify-between text-xs font-semibold text-purple-300 mb-3 pb-2 border-b border-slate-800">
                        <span>Revisão</span>
                        <span id="badge-review" class="bg-purple-950/60 text-purple-400 px-2 py-0.5 rounded text-[10px]">0</span>
                    </div>
                    <div id="col-review" class="space-y-2 min-h-[200px]"></div>
                </div>

                <div class="bg-slate-900/60 border border-slate-800 rounded-xl p-3">
                    <div class="flex items-center justify-between text-xs font-semibold text-emerald-300 mb-3 pb-2 border-b border-slate-800">
                        <span>Concluído</span>
                        <span id="badge-done" class="bg-emerald-950/60 text-emerald-400 px-2 py-0.5 rounded text-[10px]">0</span>
                    </div>
                    <div id="col-done" class="space-y-2 min-h-[200px]"></div>
                </div>
            </div>
        </section>

        <!-- ABA 4: TERMINAL DE LOGS -->
        <section id="tab-logs" class="tab-content hidden space-y-3">
            <div class="flex items-center justify-between">
                <div>
                    <h2 class="text-sm font-bold text-white">Terminal de Logs ao Vivo</h2>
                    <p class="text-xs text-slate-400">Eventos de rede, scraping e triagem em tempo real.</p>
                </div>
                <div class="flex items-center space-x-3 text-xs">
                    <label class="flex items-center space-x-1.5 text-slate-400 cursor-pointer">
                        <input type="checkbox" id="chk-autoscroll" checked class="rounded bg-slate-900 border-slate-700">
                        <span>Auto-scroll</span>
                    </label>
                    <button onclick="clearTerminalLogs()" class="bg-slate-800 hover:bg-slate-700 text-slate-300 px-2.5 py-1 rounded border border-slate-700 transition">
                        Limpar
                    </button>
                </div>
            </div>

            <div class="bg-slate-950 border border-slate-800/80 rounded-xl p-4 font-mono-code text-xs h-[420px] overflow-y-auto space-y-1 shadow-inner" id="terminal-console">
                <div class="text-slate-500">// Terminal pronto. Logs do monitor aparecerão aqui...</div>
            </div>
        </section>

        <!-- ABA 5: CHAT REAL DO 99FREELAS (INBOX 2 COLUNAS) + PLAYGROUND IA -->
        <section id="tab-chat" class="tab-content hidden space-y-4">
            <!-- Barra superior compacta -->
            <div class="flex items-center justify-between flex-wrap gap-2">
                <div class="flex items-center gap-2.5">
                    <h2 class="text-sm font-bold text-white">💬 Caixa de Entrada 99Freelas</h2>
                    <span id="chat-inbox-stats" class="text-[11px] text-slate-400 bg-slate-900 border border-slate-800 px-2.5 py-0.5 rounded-full">0 conversas</span>
                </div>
                <div class="flex items-center flex-wrap gap-2">
                    <button onclick="toggleFollowupRadar()" id="btn-toggle-followup" class="text-xs bg-amber-500/15 hover:bg-amber-500/25 text-amber-200 font-medium px-3 py-1.5 rounded-lg border border-amber-500/30 transition flex items-center space-x-1.5">
                        <span>🔁 Radar Follow-up</span>
                        <span id="followup-radar-badge" class="bg-amber-500/30 text-amber-100 text-[10px] px-1.5 rounded-full font-bold">0</span>
                    </button>
                    <button onclick="toggleChatPlayground()" id="btn-toggle-playground" class="text-xs bg-slate-800 hover:bg-slate-700 text-slate-300 font-medium px-3 py-1.5 rounded-lg border border-slate-700 transition">
                        🧪 Simulador IA
                    </button>
                    <button id="btn-sync-chat" onclick="syncFreelasChat()" class="text-xs bg-sky-600 hover:bg-sky-500 text-white font-semibold px-3.5 py-1.5 rounded-lg transition shadow">
                        🔄 Sincronizar
                    </button>
                </div>
            </div>

            <!-- Radar de Follow-up 24h/48h (Card 12.2) -->
            <div id="followup-radar-panel" class="hidden bg-slate-900/90 border border-amber-500/30 rounded-xl p-4 space-y-3">
                <div class="flex items-center justify-between flex-wrap gap-2">
                    <div>
                        <h3 class="text-xs font-bold text-amber-200">🔁 Radar de Follow-up Inteligente (Conversas Paradas)</h3>
                        <p class="text-[11px] text-slate-400" id="followup-radar-subtitle">Reative clientes que pararam de responder há ≥ 24h com mensagens curtas e humanas (anti-spam ativo).</p>
                    </div>
                    <div class="flex items-center gap-2">
                        <button onclick="fetchFollowups()" class="text-[11px] bg-slate-800 hover:bg-slate-700 text-slate-200 px-2.5 py-1 rounded-lg border border-slate-700 transition">↻ Atualizar</button>
                        <button onclick="toggleFollowupRadar()" class="text-xs text-slate-400 hover:text-white px-2 py-1">✕</button>
                    </div>
                </div>
                <div id="followup-radar-list" class="space-y-2.5"></div>
            </div>

            <!-- Simulador / Playground IA (Oculto por padrão para não poluir o chat) -->
            <div id="chat-playground-panel" class="hidden bg-slate-900/90 border border-purple-900/40 rounded-xl p-4 space-y-3">
                <div class="flex items-center justify-between">
                    <div>
                        <h3 class="text-xs font-bold text-purple-200">🧪 Simulador de Respostas IA (Playground)</h3>
                        <p class="text-[11px] text-slate-400">Teste objeções de clientes sem enviar nada no 99Freelas.</p>
                    </div>
                    <button onclick="toggleChatPlayground()" class="text-xs text-slate-400 hover:text-white px-2 py-1">✕ Fechar</button>
                </div>
                <div class="flex flex-wrap gap-1.5">
                    <button onclick="fillChatMessage('Você faz um teste grátis para eu ver seu código?')" class="text-[10px] bg-slate-800 hover:bg-slate-700 text-slate-300 px-2 py-0.5 rounded">Teste Grátis</button>
                    <button onclick="fillChatMessage('Consegue dar um desconto no valor da proposta?')" class="text-[10px] bg-slate-800 hover:bg-slate-700 text-slate-300 px-2 py-0.5 rounded">Desconto</button>
                    <button onclick="fillChatMessage('Como funciona sua garantia de entrega?')" class="text-[10px] bg-slate-800 hover:bg-slate-700 text-slate-300 px-2 py-0.5 rounded">Garantia</button>
                </div>
                <div class="flex gap-2">
                    <textarea id="ai-chat-input" rows="2" class="flex-1 bg-slate-950 border border-slate-800 rounded-lg p-2.5 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-purple-500" placeholder="Ex: Você faz um teste grátis antes de fecharmos?"></textarea>
                    <button onclick="sendTestChatMessage()" id="btn-send-test-chat" class="bg-purple-600 hover:bg-purple-500 text-white font-semibold text-xs px-4 rounded-lg transition shadow shrink-0">
                        ✨ Simular
                    </button>
                </div>
                <div id="ai-chat-response-box" class="hidden bg-slate-950 border border-purple-900/40 rounded-lg p-3 space-y-1.5">
                    <div class="flex items-center justify-between">
                        <span class="text-[11px] font-semibold text-purple-300">Resposta Sugerida:</span>
                        <span id="ai-response-badge" class="bg-purple-500/20 text-purple-300 text-[10px] px-2 py-0.5 rounded font-mono">Gemini IA</span>
                    </div>
                    <div id="ai-chat-response-text" class="text-xs text-slate-200 leading-relaxed whitespace-pre-wrap"></div>
                </div>
            </div>

            <!-- Inbox Master-Detail 2 Colunas -->
            <div class="bg-slate-900/80 border border-slate-800 rounded-xl overflow-hidden grid grid-cols-1 lg:grid-cols-12 h-[580px] shadow-lg">
                <!-- Coluna Esquerda: Lista Compacta de Conversas -->
                <div class="lg:col-span-4 border-b lg:border-b-0 lg:border-r border-slate-800 flex flex-col min-h-0">
                    <div class="p-3 border-b border-slate-800 space-y-2 bg-slate-900/95">
                        <input id="chat-search-input" type="text" oninput="renderRealConversations()" placeholder="🔍 Buscar cliente ou projeto..."
                            class="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-1.5 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-sky-500">
                        <div class="flex items-center gap-1.5">
                            <button onclick="setChatFilter('all')" id="chat-flt-all" class="chat-flt-btn flex-1 text-[11px] font-medium py-1 rounded-md bg-sky-600 text-white transition">Todas</button>
                            <button onclick="setChatFilter('unread')" id="chat-flt-unread" class="chat-flt-btn flex-1 text-[11px] font-medium py-1 rounded-md bg-slate-800 text-slate-400 hover:text-white transition">Não lidas</button>
                            <button onclick="setChatFilter('client')" id="chat-flt-client" class="chat-flt-btn flex-1 text-[11px] font-medium py-1 rounded-md bg-slate-800 text-slate-400 hover:text-white transition">Cliente</button>
                        </div>
                    </div>
                    <div id="real-chat-list" class="flex-1 overflow-y-auto divide-y divide-slate-800/60">
                        <div class="p-6 text-center text-slate-500 text-xs">
                            Clique em <strong>🔄 Sincronizar</strong> para carregar suas conversas.
                        </div>
                    </div>
                </div>

                <!-- Coluna Direita: Thread de Mensagens + Barra de Resposta Fixa -->
                <div class="lg:col-span-8 flex flex-col min-h-0 bg-slate-950/60">
                    <!-- Header da conversa ativa -->
                    <div id="chat-thread-header" class="px-4 py-3 border-b border-slate-800 bg-slate-900/90 flex items-center justify-between gap-2">
                        <div class="min-w-0">
                            <div class="text-xs font-semibold text-slate-300 truncate">Nenhuma conversa selecionada</div>
                            <div class="text-[11px] text-slate-500 truncate">Escolha uma conversa na lista ao lado</div>
                        </div>
                    </div>

                    <!-- Área de bolhas cronológicas -->
                    <div id="chat-thread-messages" class="flex-1 overflow-y-auto p-4 space-y-3">
                        <div class="h-full flex flex-col items-center justify-center text-center text-slate-500 space-y-2 px-6">
                            <div class="text-2xl opacity-50">💬</div>
                            <p class="text-xs">Selecione uma conversa à esquerda para ver o histórico limpo em bolhas e responder sem poluição.</p>
                        </div>
                    </div>

                    <!-- Barra fixa inferior de resposta -->
                    <div id="chat-composer-bar" class="border-t border-slate-800 p-3 bg-slate-900/95 space-y-2">
                        <textarea id="chat-composer-input" rows="2" disabled
                            oninput="saveActiveChatDraft()"
                            onkeydown="handleChatComposerKey(event)"
                            placeholder="Selecione uma conversa para responder..."
                            class="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-sky-500 resize-none disabled:opacity-50"></textarea>
                        <div class="flex items-center justify-between flex-wrap gap-2">
                            <div class="flex items-center flex-wrap gap-1.5">
                                <button id="btn-chat-suggest" onclick="suggestActiveChatReply()" disabled
                                    class="text-[11px] bg-purple-600/20 hover:bg-purple-600/35 disabled:opacity-40 text-purple-200 border border-purple-500/30 px-2.5 py-1.5 rounded-lg font-medium transition">
                                    ✨ Sugerir IA
                                </button>
                                <button id="btn-chat-miniscope" onclick="triggerClosingHelper('mini_scope')" disabled title="Gera um resumo claro de entregas, prazo e garantia para fechar o contrato"
                                    class="text-[11px] bg-indigo-600/20 hover:bg-indigo-600/35 disabled:opacity-40 text-indigo-200 border border-indigo-500/30 px-2.5 py-1.5 rounded-lg font-medium transition">
                                    📋 Mini-Escopo
                                </button>
                                <button id="btn-chat-extrascope" onclick="triggerClosingHelper('extra_scope')" disabled title="Gera resposta educada de No-Free-Work orçando um pedido extra à parte"
                                    class="text-[11px] bg-amber-600/20 hover:bg-amber-600/35 disabled:opacity-40 text-amber-200 border border-amber-500/30 px-2.5 py-1.5 rounded-lg font-medium transition">
                                    🛡️ Orçar Extra
                                </button>
                            </div>
                            <div class="flex items-center gap-2">
                                <span class="hidden sm:inline text-[10px] text-slate-500">Ctrl+Enter envia</span>
                                <button id="btn-chat-send" onclick="sendActiveChatReply()" disabled
                                    class="text-xs bg-emerald-600 hover:bg-emerald-500 disabled:opacity-40 text-white font-semibold px-4 py-1.5 rounded-lg transition shadow">
                                    📤 Enviar
                                </button>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </section>

        <!-- ABA 6: FILTROS DE BUSCA (CARD 6.3 & CARD 8.2) -->
        <section id="tab-filters" class="tab-content hidden space-y-4">
            <div class="flex items-center justify-between flex-wrap gap-2">
                <div>
                    <h2 class="text-sm font-bold text-white">Controle Granular de Varredura e Filtros</h2>
                    <p class="text-xs text-slate-400">Defina categorias, termos buscados direto no 99Freelas, ordenação e limites sem gastar conexões à toa.</p>
                </div>
                <div class="flex items-center space-x-2">
                    <button onclick="saveSearchConfig(false)" class="text-xs bg-slate-800 hover:bg-slate-700 text-slate-200 font-semibold px-3.5 py-2 rounded-lg border border-slate-700 transition">
                        💾 Salvar Filtros
                    </button>
                    <button onclick="saveSearchConfig(true)" class="text-xs bg-indigo-600 hover:bg-indigo-500 text-white font-semibold px-4 py-2 rounded-lg transition shadow">
                        💾 Salvar & 🔄 Reavaliar Feed
                    </button>
                </div>
            </div>

            <!-- Presets 1-Clique de Busca (Card 11.2) -->
            <div class="bg-slate-900/60 border border-slate-800 rounded-xl p-3.5 flex items-center flex-wrap gap-2 text-xs">
                <span class="text-slate-400 font-semibold mr-1">⚡ Presets Rápidos (1 clique):</span>
                <button type="button" onclick="applySearchPreset('python')" class="px-2.5 py-1 rounded-lg bg-indigo-500/15 hover:bg-indigo-500/30 text-indigo-200 border border-indigo-500/30 transition">🐍 Python &amp; Automação</button>
                <button type="button" onclick="applySearchPreset('bots_ia')" class="px-2.5 py-1 rounded-lg bg-purple-500/15 hover:bg-purple-500/30 text-purple-200 border border-purple-500/30 transition">🤖 Bots, WhatsApp &amp; IA</button>
                <button type="button" onclick="applySearchPreset('scraping')" class="px-2.5 py-1 rounded-lg bg-sky-500/15 hover:bg-sky-500/30 text-sky-200 border border-sky-500/30 transition">🕷️ Scraping, APIs &amp; Dados</button>
                <button type="button" onclick="applySearchPreset('quickwins')" class="px-2.5 py-1 rounded-lg bg-emerald-500/15 hover:bg-emerald-500/30 text-emerald-200 border border-emerald-500/30 transition">⚡ Quick Wins (≤8 prop.)</button>
            </div>

            <!-- Estratégia de Precificação IA (Card 12.1) -->
            <div class="bg-slate-900/80 border border-slate-800 rounded-xl p-4 space-y-3">
                <div class="flex items-center justify-between flex-wrap gap-2">
                    <div>
                        <h3 class="text-xs font-bold text-emerald-300">💰 Estratégia de Precificação Inteligente (Gemini + Modos)</h3>
                        <p class="text-[11px] text-slate-400">O Gemini estima horas e prazo reais do escopo e aplica o posicionamento escolhido abaixo.</p>
                    </div>
                    <div class="flex items-center gap-2 text-xs">
                        <span class="text-[11px] text-slate-400">Janela Follow-up (h):</span>
                        <input type="number" min="4" max="168" id="filter-followup-hours" value="24" class="w-16 bg-slate-950 border border-slate-700 rounded-md px-2 py-1 text-xs text-slate-100 text-center">
                    </div>
                </div>
                <div class="grid grid-cols-1 sm:grid-cols-3 gap-2.5 text-xs">
                    <button type="button" id="strat-btn-conquista" onclick="setPricingStrategy('conquista')" class="pricing-strat-btn text-left p-3 rounded-xl border border-slate-800 bg-slate-950/70 hover:border-emerald-500/50 transition space-y-1">
                        <div class="font-bold text-emerald-300">🎯 Conquista (Conta Nova)</div>
                        <div class="text-[11px] text-slate-400">Desconto 30% + prazos enxutos para fechar as primeiras 5⭐ rápido.</div>
                    </button>
                    <button type="button" id="strat-btn-equilibrado" onclick="setPricingStrategy('equilibrado')" class="pricing-strat-btn text-left p-3 rounded-xl border border-slate-800 bg-slate-950/70 hover:border-indigo-500/50 transition space-y-1">
                        <div class="font-bold text-indigo-300">⚖️ Equilibrado</div>
                        <div class="text-[11px] text-slate-400">Desconto 15% combinando boa taxa de resposta e margem saudável.</div>
                    </button>
                    <button type="button" id="strat-btn-premium" onclick="setPricingStrategy('premium')" class="pricing-strat-btn text-left p-3 rounded-xl border border-slate-800 bg-slate-950/70 hover:border-amber-500/50 transition space-y-1">
                        <div class="font-bold text-amber-300">💎 Margem Cheia (Premium)</div>
                        <div class="text-[11px] text-slate-400">Valor cheio de mercado (0% desconto) focado em ticket médio maior.</div>
                    </button>
                </div>
            </div>

            <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                <!-- Painel 1: Tags Prioritárias, Categorias e Termos de Busca -->
                <div class="bg-slate-900/80 border border-slate-800 rounded-xl p-5 space-y-4">
                    <div>
                        <div class="flex items-center justify-between mb-1">
                            <label class="text-xs font-semibold text-sky-300">🔎 Buscas Diretas no 99Freelas (?q=...)</label>
                            <span class="text-[10px] text-slate-500">Separadas por vírgula</span>
                        </div>
                        <p class="text-[11px] text-slate-400 mb-2">O bot pesquisa cada termo diretamente na barra de busca do 99Freelas (ótimo para achar freelas com poucas propostas!).</p>
                        <input type="text" id="filter-search-queries" placeholder="python, automacao, api, scraping, bot" class="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-sky-500 font-mono-code">
                    </div>

                    <div>
                        <div class="flex items-center justify-between mb-1">
                            <label class="text-xs font-semibold text-slate-300">📁 Categorias do 99Freelas Monitoradas</label>
                            <span class="text-[10px] text-slate-500">Clique nos atalhos ou digite</span>
                        </div>
                        <div class="flex flex-wrap gap-1.5 mb-2">
                            <button type="button" onclick="toggleCategoryPreset('web-mobile-e-software')" class="text-[10px] bg-indigo-500/15 hover:bg-indigo-500/30 text-indigo-300 border border-indigo-500/30 px-2 py-0.5 rounded-full transition">+ Web, Mobile e Software</button>
                            <button type="button" onclick="toggleCategoryPreset('engenharia-e-arquitetura')" class="text-[10px] bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700 px-2 py-0.5 rounded-full transition">+ Engenharia</button>
                            <button type="button" onclick="toggleCategoryPreset('administracao-e-contabilidade')" class="text-[10px] bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700 px-2 py-0.5 rounded-full transition">+ Administração & Dados</button>
                            <button type="button" onclick="toggleCategoryPreset('vendas-e-marketing')" class="text-[10px] bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700 px-2 py-0.5 rounded-full transition">+ Marketing/Automação</button>
                        </div>
                        <input type="text" id="filter-categories" class="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-indigo-500 font-mono-code">
                    </div>

                    <div>
                        <div class="flex items-center justify-between mb-1">
                            <label class="text-xs font-semibold text-emerald-300">🎯 Tags Positivas (Bônus Sniper)</label>
                            <span class="text-[10px] text-slate-500">Separadas por vírgula</span>
                        </div>
                        <p class="text-[11px] text-slate-400 mb-2">Projetos com estes termos recebem pontuação máxima e prioridade imediata.</p>
                        <textarea id="filter-target-keywords" rows="3" class="w-full bg-slate-950 border border-slate-800 rounded-lg p-2.5 text-xs text-slate-200 focus:outline-none focus:border-emerald-500 font-mono-code"></textarea>
                    </div>
                </div>

                <!-- Painel 2: Blacklist, Ordenação e Limites -->
                <div class="bg-slate-900/80 border border-slate-800 rounded-xl p-5 space-y-4">
                    <div>
                        <div class="flex items-center justify-between mb-1">
                            <label class="text-xs font-semibold text-rose-300">🚫 Blacklist de Palavras Proibidas</label>
                            <span class="text-[10px] text-slate-500">Descarte Imediato</span>
                        </div>
                        <p class="text-[11px] text-slate-400 mb-2">Projetos com qualquer um destes termos são rejeitados sem gastar IA nem conexões.</p>
                        <textarea id="filter-blacklist-keywords" rows="3" class="w-full bg-slate-950 border border-slate-800 rounded-lg p-2.5 text-xs text-slate-200 focus:outline-none focus:border-rose-500 font-mono-code"></textarea>
                    </div>

                    <div class="grid grid-cols-2 gap-3">
                        <div>
                            <label class="block text-xs font-semibold text-slate-300 mb-1">Ordenação no 99Freelas</label>
                            <select id="filter-sort-order" class="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-indigo-500">
                                <option value="mais-recentes">🕒 Mais Recentes (Recomendado)</option>
                                <option value="relevancia">⭐ Relevância</option>
                            </select>
                        </div>
                        <div>
                            <label class="block text-xs font-semibold text-slate-300 mb-1">Páginas por Categoria</label>
                            <input type="number" min="1" max="5" id="filter-pages-to-scan" class="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-indigo-500">
                            <span class="text-[10px] text-slate-500">1 a 5 páginas (10 itens/pág)</span>
                        </div>
                    </div>

                    <div class="grid grid-cols-3 gap-3">
                        <div>
                            <label class="block text-xs font-semibold text-slate-300 mb-1">Concorrência Máx.</label>
                            <input type="number" id="filter-max-proposals" class="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-indigo-500">
                            <span class="text-[10px] text-slate-500">Descarte se > X prop.</span>
                        </div>
                        <div>
                            <label class="block text-xs font-semibold text-slate-300 mb-1">Orçamento Mín. (R$)</label>
                            <input type="number" id="filter-min-budget" class="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-indigo-500">
                            <span class="text-[10px] text-slate-500">Piso mínimo viável</span>
                        </div>
                        <div>
                            <label class="block text-xs font-semibold text-amber-300 mb-1">Propostas/Dia</label>
                            <input type="number" min="1" max="100" id="filter-max-connections" class="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-amber-500">
                            <span class="text-[10px] text-slate-500">Suba no Plano Pro!</span>
                        </div>
                    </div>

                    <div class="bg-emerald-950/30 border border-emerald-500/30 rounded-lg p-3.5 space-y-2">
                        <div class="flex items-center justify-between gap-2 flex-wrap">
                            <label class="flex items-center gap-2 cursor-pointer">
                                <input type="checkbox" id="filter-auto-submit-enabled" class="rounded bg-slate-900 border-emerald-600 text-emerald-500 focus:ring-emerald-500">
                                <span class="text-xs font-bold text-emerald-300">⚡ Auto-Envio Direto para Notas Altas</span>
                            </label>
                            <div class="flex items-center gap-1.5">
                                <span class="text-[11px] text-slate-400">Score mínimo:</span>
                                <input type="number" min="70" max="100" id="filter-auto-submit-min-score" value="90"
                                    class="w-16 bg-slate-950 border border-emerald-700/50 rounded-md px-2 py-1 text-xs text-emerald-200 text-center font-bold focus:outline-none focus:border-emerald-400">
                                <span class="text-[11px] text-emerald-300 font-semibold">%</span>
                            </div>
                        </div>
                        <p class="text-[11px] text-slate-400 leading-relaxed">
                            Projetos validados pelo Gemini IA com nota igual ou acima do mínimo são enviados direto no 99Freelas e enviam apenas a confirmação no Telegram. Abaixo disso, seguem para sua aprovação manual.
                        </p>
                    </div>
                </div>
            </div>
        </section>

        <!-- ABA 7: ANALYTICS DE CONVERSÃO (Card 12.4) -->
        <section id="tab-analytics" class="tab-content hidden space-y-4">
            <div class="flex items-center justify-between flex-wrap gap-2">
                <div>
                    <h2 class="text-sm font-bold text-white">📊 Analytics de Conversão &amp; Funil Real</h2>
                    <p class="text-xs text-slate-400">Descubra qual estilo de proposta, concorrência, faixa de preço e stack gera mais respostas no chat.</p>
                </div>
                <div class="flex items-center gap-2">
                    <button onclick="fetchConversionAnalytics()" class="text-xs bg-slate-800 hover:bg-slate-700 text-slate-200 px-3 py-1.5 rounded-lg border border-slate-700 transition">
                        ↻ Atualizar Funil
                    </button>
                    <button id="btn-analytics-diagnose" onclick="runConversionDiagnosis()" class="text-xs bg-purple-600 hover:bg-purple-500 text-white font-semibold px-4 py-1.5 rounded-lg transition shadow">
                        🤖 Gerar Diagnóstico IA
                    </button>
                </div>
            </div>

            <!-- KPIs do Funil -->
            <div class="grid grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                <div class="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
                    <div class="text-slate-400">Propostas Enviadas</div>
                    <div id="an-sent" class="text-2xl font-bold text-white mt-1">0</div>
                    <div id="an-avg-ticket" class="text-[11px] text-slate-500 mt-1">Ticket médio: R$ 0</div>
                </div>
                <div class="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
                    <div class="text-slate-400">Respostas no Chat</div>
                    <div id="an-replied" class="text-2xl font-bold text-sky-400 mt-1">0</div>
                    <div id="an-reply-rate" class="text-[11px] text-sky-300 mt-1">Taxa de resposta: 0%</div>
                </div>
                <div class="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
                    <div class="text-slate-400">Contratos Fechados</div>
                    <div id="an-accepted" class="text-2xl font-bold text-emerald-400 mt-1">0</div>
                    <div id="an-win-rate" class="text-[11px] text-emerald-300 mt-1">Taxa de fechamento: 0%</div>
                </div>
                <div class="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
                    <div class="text-slate-400">Faturamento Fechado</div>
                    <div id="an-revenue" class="text-2xl font-bold text-emerald-400 mt-1">R$ 0</div>
                    <div id="an-approval-rate" class="text-[11px] text-slate-500 mt-1">Aprovação Sniper: 0%</div>
                </div>
            </div>

            <!-- Diagnóstico IA / Insights -->
            <div class="bg-purple-950/20 border border-purple-500/30 rounded-xl p-4 space-y-2 text-xs">
                <div class="flex items-center justify-between">
                    <span class="font-bold text-purple-200">🤖 Diagnóstico &amp; Próximas Ações</span>
                    <span id="an-diag-badge" class="text-[10px] text-purple-300/80">Resumo automático</span>
                </div>
                <div id="an-diagnosis-box" class="text-slate-200 whitespace-pre-wrap leading-relaxed text-xs">
                    Carregando métricas de conversão...
                </div>
            </div>

            <!-- Quebras Comparativas -->
            <div class="grid grid-cols-1 lg:grid-cols-2 gap-4 text-xs">
                <div class="bg-slate-900/80 border border-slate-800 rounded-xl p-4 space-y-2">
                    <h3 class="font-bold text-slate-200">👥 Por Concorrência no Envio</h3>
                    <div id="an-table-comp" class="space-y-1.5 text-[11px]"></div>
                </div>
                <div class="bg-slate-900/80 border border-slate-800 rounded-xl p-4 space-y-2">
                    <h3 class="font-bold text-slate-200">✍️ Por Estilo de Proposta</h3>
                    <div id="an-table-style" class="space-y-1.5 text-[11px]"></div>
                </div>
                <div class="bg-slate-900/80 border border-slate-800 rounded-xl p-4 space-y-2">
                    <h3 class="font-bold text-slate-200">💰 Por Faixa de Preço</h3>
                    <div id="an-table-price" class="space-y-1.5 text-[11px]"></div>
                </div>
                <div class="bg-slate-900/80 border border-slate-800 rounded-xl p-4 space-y-2">
                    <h3 class="font-bold text-slate-200">🎯 Por Tag / Stack &amp; Horário</h3>
                    <div id="an-table-tags" class="space-y-1.5 text-[11px]"></div>
                </div>
            </div>
        </section>

        <!-- ABA 8: MEU PERFIL & PORTFÓLIO PARA O GEMINI (Card 10.2) -->
        <section id="tab-profile" class="tab-content hidden space-y-4">
            <div class="flex items-center justify-between flex-wrap gap-2">
                <div>
                    <h2 class="text-sm font-bold text-white">👤 Meu Perfil & Portfólio (Cérebro do Gemini)</h2>
                    <p class="text-xs text-slate-400">O Gemini usa estes dados reais para avaliar compatibilidade e citar seus cases verdadeiros em cada proposta.</p>
                </div>
                <button onclick="saveFreelancerProfile()" class="text-xs bg-indigo-600 hover:bg-indigo-500 text-white font-semibold px-4 py-2 rounded-lg transition shadow">
                    💾 Salvar Perfil & Portfólio
                </button>
            </div>

            <div class="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                <div class="bg-slate-900/80 border border-slate-800 rounded-xl p-5 space-y-3">
                    <div>
                        <label class="block font-semibold text-slate-300 mb-1">Seu Nome / Assinatura</label>
                        <input type="text" id="prof-name" class="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-100 focus:outline-none focus:border-indigo-500">
                    </div>
                    <div>
                        <label class="block font-semibold text-slate-300 mb-1">Título / Especialidade Principal</label>
                        <input type="text" id="prof-headline" class="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-100 focus:outline-none focus:border-indigo-500">
                    </div>
                    <div>
                        <label class="block font-semibold text-slate-300 mb-1">Principais Skills / Stack</label>
                        <textarea id="prof-skills" rows="2" class="w-full bg-slate-950 border border-slate-800 rounded-lg p-2.5 text-slate-100 focus:outline-none focus:border-indigo-500"></textarea>
                    </div>
                    <div>
                        <label class="block font-semibold text-slate-300 mb-1">Link GitHub / Portfólio</label>
                        <input type="text" id="prof-github" class="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-100 font-mono-code focus:outline-none focus:border-indigo-500">
                    </div>
                </div>

                <div class="bg-slate-900/80 border border-slate-800 rounded-xl p-5 space-y-3">
                    <div>
                        <label class="block font-semibold text-emerald-300 mb-1">🏆 Cases Reais / Projetos Já Feitos</label>
                        <textarea id="prof-cases" rows="4" placeholder="- Projeto X com resultado Y..." class="w-full bg-slate-950 border border-slate-800 rounded-lg p-2.5 text-slate-100 focus:outline-none focus:border-emerald-500"></textarea>
                    </div>
                    <div>
                        <label class="block font-semibold text-slate-300 mb-1">Resumo Profissional (Bio)</label>
                        <textarea id="prof-bio" rows="2" class="w-full bg-slate-950 border border-slate-800 rounded-lg p-2.5 text-slate-100 focus:outline-none focus:border-indigo-500"></textarea>
                    </div>
                    <div class="grid grid-cols-2 gap-3">
                        <div>
                            <label class="block font-semibold text-slate-300 mb-1">Diferenciais</label>
                            <input type="text" id="prof-differentials" class="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-100 focus:outline-none focus:border-indigo-500">
                        </div>
                        <div>
                            <label class="block font-semibold text-slate-300 mb-1">Tom de Voz</label>
                            <input type="text" id="prof-tone" class="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-100 focus:outline-none focus:border-indigo-500">
                        </div>
                    </div>
                </div>
            </div>
        </section>
    </main>

    <!-- MODAL: VER / EDITAR PROPOSTA PENDENTE (TURBINADO - CARD 11.3) -->
    <div id="modal-proposal" class="hidden fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
        <div class="bg-slate-900 border border-slate-800 w-full max-w-3xl max-h-[92vh] overflow-y-auto rounded-2xl p-6 space-y-4 shadow-2xl">
            <div class="flex items-start justify-between border-b border-slate-800 pb-3 gap-3">
                <div class="space-y-0.5">
                    <div class="flex items-center flex-wrap gap-2">
                        <h3 class="text-sm font-bold text-white" id="modal-prop-title">Revisar Proposta</h3>
                        <a id="modal-prop-link" href="#" target="_blank" class="hidden text-xs text-indigo-400 hover:text-indigo-300 font-semibold">Abrir 99F ↗</a>
                    </div>
                    <p class="text-xs text-slate-400" id="modal-prop-client">Cliente: Carregando...</p>
                </div>
                <button onclick="closeProposalModal()" class="text-slate-400 hover:text-white text-lg">✕</button>
            </div>

            <!-- Alerta de Concorrência Atualizada -->
            <div id="modal-prop-comp-alert" class="hidden bg-amber-500/10 border border-amber-500/30 rounded-xl px-3.5 py-2.5 text-xs text-amber-200 flex items-center space-x-2">
                <span>⚠️</span>
                <span id="modal-prop-comp-alert-text"></span>
            </div>

            <!-- Resumo / Briefing do Projeto (Recolhível) -->
            <details class="bg-slate-950/70 border border-slate-800 rounded-xl p-3 text-xs group" open>
                <summary class="cursor-pointer font-semibold text-slate-300 flex items-center justify-between select-none">
                    <span>📄 Briefing do Projeto &amp; Gancho IA</span>
                    <span id="modal-prop-budget-badge" class="text-[11px] font-normal text-emerald-300">Orçamento: A combinar</span>
                </summary>
                <div class="mt-2.5 space-y-2 border-t border-slate-800/80 pt-2.5">
                    <div id="modal-prop-skills" class="flex flex-wrap gap-1"></div>
                    <div id="modal-prop-ai-angle" class="hidden text-[11px] text-purple-300 bg-purple-500/10 border border-purple-500/20 rounded-lg px-2.5 py-1.5"></div>
                    <div id="modal-prop-briefing" class="text-slate-300 whitespace-pre-wrap max-h-36 overflow-y-auto leading-relaxed text-[11px]">
                        Sem briefing detalhado.
                    </div>
                </div>
            </details>

            <!-- Preço e Prazo Editáveis -->
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                <div>
                    <div class="flex items-center justify-between mb-1">
                        <label class="text-slate-400">Valor Proposto (R$)</label>
                        <div class="flex items-center space-x-1">
                            <button type="button" onclick="adjustModalPrice(0.85)" class="text-[10px] bg-slate-800 hover:bg-slate-700 text-amber-300 px-1.5 py-0.5 rounded border border-slate-700 transition">-15%</button>
                            <button type="button" onclick="adjustModalPrice(1.15)" class="text-[10px] bg-slate-800 hover:bg-slate-700 text-emerald-300 px-1.5 py-0.5 rounded border border-slate-700 transition">+15%</button>
                        </div>
                    </div>
                    <input type="number" step="5" min="50" id="modal-prop-price" class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-1.5 text-slate-100 font-semibold focus:outline-none focus:border-indigo-500">
                </div>
                <div>
                    <label class="block text-slate-400 mb-1">Prazo de Entrega (dias úteis)</label>
                    <input type="number" min="1" max="180" id="modal-prop-days" class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-1.5 text-slate-100 font-semibold focus:outline-none focus:border-indigo-500">
                </div>
            </div>

            <!-- Texto da Proposta + Refino por Estilo e Instrução Livre -->
            <div class="space-y-2">
                <div class="flex items-center justify-between flex-wrap gap-2">
                    <div class="flex items-center space-x-2">
                        <label class="block text-xs text-slate-400">Texto da Proposta:</label>
                        <span id="modal-prop-char-count" class="text-[10px] font-mono-code text-slate-500">0 / 3000</span>
                    </div>
                    <div class="flex items-center flex-wrap gap-1">
                        <span class="text-[10px] text-purple-300 font-semibold mr-1">✨ Estilo Gemini:</span>
                        <button type="button" onclick="regenerateProposalWithStyle('direta')" class="text-[10px] bg-purple-500/15 hover:bg-purple-500/30 text-purple-200 border border-purple-500/30 px-2 py-0.5 rounded-md transition">⚡ Direta</button>
                        <button type="button" onclick="regenerateProposalWithStyle('tecnica')" class="text-[10px] bg-purple-500/15 hover:bg-purple-500/30 text-purple-200 border border-purple-500/30 px-2 py-0.5 rounded-md transition">🧠 Técnica</button>
                        <button type="button" onclick="regenerateProposalWithStyle('perguntas')" class="text-[10px] bg-purple-500/15 hover:bg-purple-500/30 text-purple-200 border border-purple-500/30 px-2 py-0.5 rounded-md transition">❓ Perguntas</button>
                        <button type="button" onclick="regenerateProposalWithStyle('equilibrada')" class="text-[10px] bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700 px-2 py-0.5 rounded-md transition">🎯 Equilibrada</button>
                    </div>
                </div>
                <textarea id="modal-prop-text" oninput="updateProposalCharCounter()" rows="9" class="w-full bg-slate-950 border border-slate-700 rounded-lg p-3 text-xs text-slate-100 leading-relaxed font-sans focus:outline-none focus:border-indigo-500"></textarea>

                <!-- Instrução Livre para o Gemini -->
                <div class="flex items-center gap-2 pt-0.5">
                    <input type="text" id="modal-prop-custom-instruction" onkeydown="if(event.key==='Enter') regenerateProposalWithStyle('equilibrada')"
                        placeholder="✨ Instrução livre para o Gemini (ex.: destaque entrega em 2 etapas e cite experiência com WhatsApp API)..."
                        class="flex-1 bg-slate-950 border border-purple-500/30 rounded-lg px-3 py-1.5 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-purple-400">
                    <button type="button" onclick="regenerateProposalWithStyle('equilibrada')"
                        class="text-xs bg-purple-600/25 hover:bg-purple-600/45 text-purple-200 border border-purple-500/40 font-semibold px-3 py-1.5 rounded-lg transition whitespace-nowrap">
                        ✨ Refinar IA
                    </button>
                </div>
            </div>

            <div class="flex items-center justify-between flex-wrap gap-2 pt-2 border-t border-slate-800 text-xs">
                <div class="flex items-center space-x-2">
                    <button onclick="rejectCurrentProposal()" class="text-rose-400 hover:text-rose-300 px-3 py-1.5 rounded-lg border border-rose-500/20 hover:bg-rose-500/10 transition">
                        🗑️ Descartar
                    </button>
                    <button type="button" onclick="copyCurrentProposalText()" class="bg-slate-800 hover:bg-slate-700 text-slate-200 px-3 py-1.5 rounded-lg border border-slate-700 transition">
                        📋 Copiar
                    </button>
                </div>
                <div class="flex items-center flex-wrap gap-2">
                    <button type="button" onclick="saveProposalDraft()" class="bg-indigo-600/20 hover:bg-indigo-600/35 text-indigo-200 border border-indigo-500/40 font-semibold px-3 py-1.5 rounded-lg transition">
                        💾 Salvar Rascunho
                    </button>
                    <button onclick="closeProposalModal()" class="bg-slate-800 hover:bg-slate-700 text-slate-300 px-3 py-1.5 rounded-lg transition">
                        Cancelar
                    </button>
                    <button onclick="confirmApproveProposal()" id="btn-modal-approve" class="bg-emerald-600 hover:bg-emerald-500 text-white font-semibold px-4 py-1.5 rounded-lg transition shadow flex items-center space-x-1.5">
                        <span>✅ Aprovar &amp; Enviar Agora</span>
                    </button>
                </div>
            </div>
        </div>
    </div>

    <!-- MODAL: SESSÃO / CONECTAR 99FREELAS -->
    <div id="modal-login" class="hidden fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
        <div class="bg-slate-900 border border-slate-800 w-full max-w-lg rounded-2xl p-6 space-y-4 shadow-2xl">
            <div class="flex items-center justify-between border-b border-slate-800 pb-3">
                <div class="flex items-center space-x-2">
                    <span class="text-lg">🔑</span>
                    <h3 class="text-sm font-bold text-white">Conectar Conta 99Freelas</h3>
                </div>
                <button onclick="closeLoginModal()" class="text-slate-400 hover:text-white text-lg">✕</button>
            </div>

            <div class="space-y-4 text-xs">
                <div class="bg-indigo-500/10 border border-indigo-500/20 rounded-xl p-3 text-indigo-300">
                    Insira seus cookies ou inicie o login automatizado para autorizar o bot a despachar propostas.
                </div>

                <div class="space-y-2">
                    <label class="block text-slate-300 font-semibold">Login Automático:</label>
                    <div class="flex space-x-2">
                        <button onclick="startBrowserLogin()" id="btn-start-login" class="flex-1 bg-slate-800 hover:bg-slate-700 text-slate-200 font-semibold py-2 rounded-lg transition border border-slate-700">
                            🌐 Abrir Navegador para Login
                        </button>
                        <button onclick="confirmManualLogin()" id="btn-confirm-login" title="Clique se você já concluiu o login na janela do navegador" class="bg-emerald-700 hover:bg-emerald-600 text-white font-semibold px-3 py-2 rounded-lg transition border border-emerald-600">
                            ✓ Já Loguei
                        </button>
                    </div>
                    <div id="login-status-box" class="text-slate-500 font-mono-code text-[11px]">Status: Aguardando início...</div>
                </div>

                <div class="space-y-2 pt-2 border-t border-slate-800">
                    <label class="block text-slate-300 font-semibold">Colar Cookies de Sessão (JSON ou String):</label>
                    <textarea id="cookies-input" rows="3" placeholder='{"JSESSIONID": "...", ...}' class="w-full bg-slate-950 border border-slate-700 rounded-lg p-3 text-xs font-mono-code text-slate-200 focus:outline-none focus:border-indigo-500"></textarea>
                    <button onclick="saveSessionCookies()" class="w-full bg-indigo-600 hover:bg-indigo-500 text-white font-semibold py-2 rounded-lg transition">
                        Salvar Cookies
                    </button>
                </div>
            </div>
        </div>
    </div>

    <!-- MODAL: DETALHES DO PROJETO & ANÁLISE GEMINI (Card 8.2 & 8.3) -->
    <div id="modal-project-detail" class="hidden fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
        <div class="bg-slate-900 border border-slate-800 w-full max-w-2xl max-h-[90vh] overflow-y-auto rounded-2xl p-6 space-y-4 shadow-2xl">
            <div class="flex items-start justify-between border-b border-slate-800 pb-3 gap-3">
                <div class="space-y-1">
                    <div class="flex items-center flex-wrap gap-2">
                        <span id="detail-proj-status" class="text-[10px] px-2 py-0.5 rounded-full font-semibold bg-slate-800 text-slate-300">Status</span>
                        <span id="detail-proj-score" class="text-[11px] font-bold text-purple-300 bg-purple-500/15 border border-purple-500/30 px-2 py-0.5 rounded">Score 0/100</span>
                    </div>
                    <h3 class="text-sm font-bold text-white" id="detail-proj-title">Projeto</h3>
                    <p class="text-xs text-slate-400" id="detail-proj-meta">Cliente • Concorrência • Orçamento</p>
                </div>
                <button onclick="closeProjectModal()" class="text-slate-400 hover:text-white text-lg">✕</button>
            </div>

            <div id="detail-proj-tags" class="flex flex-wrap gap-1.5"></div>

            <div class="space-y-1.5">
                <div class="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">Descrição do Projeto</div>
                <div id="detail-proj-desc" class="bg-slate-950 border border-slate-800 rounded-xl p-3.5 text-xs text-slate-200 leading-relaxed whitespace-pre-wrap max-h-48 overflow-y-auto">
                    Sem descrição salva.
                </div>
            </div>

            <div class="space-y-1.5">
                <div class="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">Motivos da Triagem & Filtros</div>
                <div id="detail-proj-reasons" class="bg-slate-950/70 border border-slate-800 rounded-xl p-3 text-xs text-slate-300 space-y-1"></div>
            </div>

            <div id="detail-proj-ai-box" class="hidden bg-purple-950/20 border border-purple-500/30 rounded-xl p-3.5 space-y-2 text-xs">
                <div class="font-semibold text-purple-300 flex items-center justify-between">
                    <span>🤖 Diagnóstico Google Gemini</span>
                    <span id="detail-proj-ai-score" class="text-[11px] font-mono-code"></span>
                </div>
                <div id="detail-proj-ai-reason" class="text-slate-200"></div>
                <div id="detail-proj-ai-angle" class="text-indigo-300 text-[11px]"></div>
                <div id="detail-proj-ai-risks" class="text-amber-300 text-[11px]"></div>
            </div>

            <div class="flex items-center justify-between flex-wrap gap-2 pt-3 border-t border-slate-800 text-xs">
                <a id="detail-proj-link" href="#" target="_blank" class="text-indigo-400 hover:text-indigo-300 font-semibold">
                    Abrir no 99Freelas ↗
                </a>
                <div class="flex items-center flex-wrap gap-2">
                    <button id="btn-detail-enrich" onclick="enrichCurrentProject()" class="bg-sky-600/20 hover:bg-sky-600/35 text-sky-200 border border-sky-500/40 font-semibold px-3 py-1.5 rounded-lg transition">
                        📄 Ler Página Completa
                    </button>
                    <button id="btn-detail-analyze-ai" onclick="analyzeCurrentProjectAI()" class="bg-purple-600/20 hover:bg-purple-600/35 text-purple-200 border border-purple-500/40 font-semibold px-3 py-1.5 rounded-lg transition">
                        🤖 Analisar com Gemini
                    </button>
                    <button id="btn-detail-create-prop" onclick="createProposalFromCurrentProject()" class="bg-emerald-600 hover:bg-emerald-500 text-white font-semibold px-3.5 py-1.5 rounded-lg transition shadow">
                        ✍️ Gerar Proposta com IA
                    </button>
                </div>
            </div>
        </div>
    </div>

    <!-- MODAL: IA GEMINI -->
    <div id="modal-ai" class="hidden fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
        <div class="bg-slate-900 border border-slate-800 w-full max-w-lg rounded-2xl p-6 space-y-4 shadow-2xl">
            <div class="flex items-center justify-between border-b border-slate-800 pb-3">
                <div class="flex items-center space-x-2">
                    <span class="text-lg">✨</span>
                    <h3 class="text-sm font-bold text-white">Configuração da IA Google Gemini</h3>
                </div>
                <button onclick="closeAIModal()" class="text-slate-400 hover:text-white text-lg">✕</button>
            </div>

            <div class="space-y-3 text-xs">
                <div id="ai-status-diag" class="bg-slate-950 border border-slate-800 rounded-xl p-3 space-y-1 text-slate-300">
                    <div>Status: <strong id="ai-diag-state">Verificando...</strong></div>
                    <div class="text-[11px] text-slate-400" id="ai-diag-detail">Carregando status da chave no servidor...</div>
                </div>

                <button id="btn-test-current-ai" onclick="testCurrentAIConnection()" class="w-full bg-emerald-600/20 hover:bg-emerald-600/35 text-emerald-300 border border-emerald-500/30 font-semibold py-2 rounded-lg transition">
                    🧪 Testar Chave Gemini Atual (Render / .env)
                </button>

                <div class="pt-2 border-t border-slate-800 space-y-3">
                    <div>
                        <label class="block text-slate-300 font-semibold mb-1">Trocar Chave de API (opcional):</label>
                        <input type="password" id="ai-key-input" placeholder="Cole outra API Key apenas se quiser sobrescrever..." class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-slate-200 focus:outline-none focus:border-purple-500">
                    </div>

                    <div>
                        <label class="block text-slate-300 font-semibold mb-1">Modelo Selecionado:</label>
                        <select id="ai-model-select" class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-slate-200 focus:outline-none focus:border-purple-500">
                            <option value="gemini-3.5-flash-lite">gemini-3.5-flash-lite (Recomendado / Ultra Rápido)</option>
                            <option value="gemini-2.5-flash">gemini-2.5-flash</option>
                            <option value="gemini-2.0-flash">gemini-2.0-flash</option>
                            <option value="gemini-1.5-flash">gemini-1.5-flash</option>
                            <option value="gemini-1.5-pro">gemini-1.5-pro</option>
                        </select>
                    </div>

                    <button onclick="saveAIConfig()" class="w-full bg-purple-600 hover:bg-purple-500 text-white font-semibold py-2 rounded-lg transition">
                        Salvar Nova Chave e Testar Conexão
                    </button>
                </div>
            </div>
        </div>
    </div>

    <!-- MODAL: TELEGRAM COPILOT (Fase 9 - Card 9.2) -->
    <div id="modal-telegram" class="hidden fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
        <div class="bg-slate-900 border border-slate-800 w-full max-w-lg rounded-2xl p-6 space-y-4 shadow-2xl">
            <div class="flex items-center justify-between border-b border-slate-800 pb-3">
                <div class="flex items-center space-x-2">
                    <span class="text-lg">✈️</span>
                    <h3 class="text-sm font-bold text-white">Telegram Copilot em Tempo Real</h3>
                </div>
                <button onclick="closeTelegramModal()" class="text-slate-400 hover:text-white text-lg">✕</button>
            </div>

            <div class="space-y-3 text-xs">
                <div class="bg-sky-500/10 border border-sky-500/20 rounded-xl p-3 text-sky-200 space-y-1">
                    <div class="font-semibold">Acompanhe buscas, logs e aprove propostas com 1 toque!</div>
                    <div class="text-[11px] text-sky-300/80">Abra seu bot no Telegram (<a href="https://t.me/Gabriel99freelasbot" target="_blank" class="underline font-semibold">@Gabriel99freelasbot</a>) e envie <strong>/start</strong> para parear seu Chat ID automaticamente.</div>
                </div>

                <div class="grid grid-cols-2 gap-2.5 bg-slate-950 border border-slate-800 rounded-xl p-3">
                    <label class="flex items-center space-x-2 cursor-pointer">
                        <input type="checkbox" id="tg-enabled" class="rounded bg-slate-900 border-slate-700">
                        <span class="text-slate-200 font-semibold">Telegram Ativo</span>
                    </label>
                    <label class="flex items-center space-x-2 cursor-pointer">
                        <input type="checkbox" id="tg-notify-proposals" class="rounded bg-slate-900 border-slate-700">
                        <span class="text-slate-300">Alertar Propostas</span>
                    </label>
                    <label class="flex items-center space-x-2 cursor-pointer">
                        <input type="checkbox" id="tg-notify-scans" class="rounded bg-slate-900 border-slate-700">
                        <span class="text-slate-300">Alertar Novos Projetos</span>
                    </label>
                    <label class="flex items-center space-x-2 cursor-pointer">
                        <input type="checkbox" id="tg-notify-hourly" class="rounded bg-slate-900 border-slate-700">
                        <span class="text-slate-300">Resumo a cada 1h</span>
                    </label>
                </div>

                <div class="grid grid-cols-2 gap-3">
                    <div>
                        <label class="block text-slate-400 mb-1">Bot Token (opcional editar)</label>
                        <input type="password" id="tg-bot-token" placeholder="Definido no Render/.env" class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-1.5 text-slate-100 font-mono-code focus:outline-none focus:border-sky-500">
                    </div>
                    <div>
                        <label class="block text-slate-400 mb-1">Seu Chat ID</label>
                        <input type="text" id="tg-chat-id" placeholder="Auto-detectado no /start" class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-1.5 text-slate-100 font-mono-code focus:outline-none focus:border-sky-500">
                    </div>
                </div>

                <div class="flex items-center justify-between flex-wrap gap-2 pt-2 border-t border-slate-800">
                    <div class="flex space-x-2">
                        <button onclick="testTelegramBot()" class="bg-slate-800 hover:bg-slate-700 text-slate-200 px-3 py-1.5 rounded-lg border border-slate-700 transition">
                            🧪 Enviar Menu Teste
                        </button>
                        <button onclick="setupTelegramWebhook()" class="bg-sky-600/20 hover:bg-sky-600/35 text-sky-300 border border-sky-500/30 px-3 py-1.5 rounded-lg transition">
                            🔗 Ativar Webhook
                        </button>
                    </div>
                    <button onclick="saveTelegramConfig()" class="bg-sky-600 hover:bg-sky-500 text-white font-semibold px-4 py-1.5 rounded-lg transition shadow">
                        Salvar Telegram
                    </button>
                </div>
            </div>
        </div>
    </div>

    <!-- MODAL: WHATSAPP COPILOT (Card 6.4 & 6.5) -->
    <div id="modal-whatsapp" class="hidden fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
        <div class="bg-slate-900 border border-slate-800 w-full max-w-lg rounded-2xl p-6 space-y-4 shadow-2xl">
            <div class="flex items-center justify-between border-b border-slate-800 pb-3">
                <div class="flex items-center space-x-2">
                    <span class="text-lg">📱</span>
                    <h3 class="text-sm font-bold text-white">WhatsApp Copilot & Webhook</h3>
                </div>
                <button onclick="closeWhatsAppModal()" class="text-slate-400 hover:text-white text-lg">✕</button>
            </div>

            <div class="space-y-4 text-xs">
                <div class="bg-emerald-500/10 border border-emerald-500/20 rounded-xl p-3 text-emerald-300 space-y-1">
                    <div class="font-semibold">Aprovação de Propostas & Ponte de Chat pelo WhatsApp</div>
                    <div class="text-[11px] text-emerald-400/80">Receba notificações de projetos qualificados e responda com <strong>SIM &lt;id&gt;</strong> para enviar no 99Freelas sem precisar acessar o computador.</div>
                </div>

                <div class="flex items-center justify-between p-3 bg-slate-950 rounded-xl border border-slate-800">
                    <div>
                        <div class="font-semibold text-slate-200">Ativar Integração WhatsApp</div>
                        <div class="text-[11px] text-slate-500">Habilita disparos de alertas e leitura de comandos</div>
                    </div>
                    <label class="relative inline-flex items-center cursor-pointer">
                        <input type="checkbox" id="whatsapp-enabled-toggle" class="sr-only peer">
                        <div class="w-9 h-5 bg-slate-800 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-emerald-600"></div>
                    </label>
                </div>

                <div class="space-y-3">
                    <div>
                        <label class="block text-slate-400 mb-1">API URL (Evolution API / Z-API / Gateway)</label>
                        <input type="text" id="whatsapp-api-url" placeholder="http://localhost:8080" class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-1.5 text-slate-100 font-mono-code focus:outline-none focus:border-emerald-500">
                    </div>
                    <div>
                        <label class="block text-slate-400 mb-1">API Key / Token de Acesso</label>
                        <input type="password" id="whatsapp-api-key" placeholder="Sua chave de autenticação do gateway" class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-1.5 text-slate-100 font-mono-code focus:outline-none focus:border-emerald-500">
                    </div>
                    <div class="grid grid-cols-2 gap-3">
                        <div>
                            <label class="block text-slate-400 mb-1">Instância</label>
                            <input type="text" id="whatsapp-instance" placeholder="bot-99freelas" class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-1.5 text-slate-100 font-mono-code focus:outline-none focus:border-emerald-500">
                        </div>
                        <div>
                            <label class="block text-slate-400 mb-1">Seu WhatsApp (DDI+DDD+Num)</label>
                            <input type="text" id="whatsapp-phone" placeholder="5511999999999" class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-1.5 text-slate-100 font-mono-code focus:outline-none focus:border-emerald-500">
                        </div>
                    </div>
                </div>

                <div class="p-3 bg-slate-950 rounded-xl border border-slate-800 space-y-1">
                    <span class="font-semibold text-slate-300 block">URL de Webhook para Receber Comandos:</span>
                    <code id="whatsapp-webhook-url" class="block font-mono-code text-[11px] text-indigo-400 select-all break-all">/api/webhook/whatsapp</code>
                    <span class="text-[10px] text-slate-500 block">Configure esta URL na sua instância para receber <strong>SIM &lt;id&gt;</strong> e <strong>/r &lt;msg&gt;</strong>.</span>
                </div>

                <div class="flex items-center justify-between pt-2 border-t border-slate-800">
                    <div class="flex space-x-2">
                        <button onclick="testWhatsAppMessage()" class="bg-slate-800 hover:bg-slate-700 text-slate-300 px-3 py-1.5 rounded-lg transition text-xs">
                            🧪 Enviar Teste
                        </button>
                        <button onclick="triggerHourlyReport()" class="bg-slate-800 hover:bg-slate-700 text-slate-300 px-3 py-1.5 rounded-lg transition text-xs">
                            ⏱️ Relatório Agora
                        </button>
                    </div>
                    <button onclick="saveWhatsAppConfig()" class="bg-emerald-600 hover:bg-emerald-500 text-white font-semibold px-4 py-1.5 rounded-lg transition shadow text-xs">
                        Salvar WhatsApp
                    </button>
                </div>
            </div>
        </div>
    </div>

    <!-- Scripts JavaScript do Dashboard -->
    <script>
        let allProjects = [];
        let pendingProposals = [];
        let sentProposals = [];
        let rejectedProposals = [];
        let trackedMyProposals = [];
        let currentProposalsSubTab = 'pending';
        let currentModalProposal = null;
        let currentDetailProjectId = null;
        let currentFeedFilter = 'all';
        let feedChips = { fresh: false, lowcomp: false, exclusive: false, unproposed: false };
        let feedPage = 1;
        const FEED_PER_PAGE = 25;
        let lastLogCount = 0;
        let toastTimeout = null;

        function showToast(message, type = 'info') {
            const el = document.getElementById('toast-banner');
            const icon = document.getElementById('toast-icon');
            const msg = document.getElementById('toast-message');
            if (!el || !msg) return;
            const styles = {
                success: ['✅', 'border-emerald-500/40 text-emerald-100'],
                error: ['❌', 'border-rose-500/40 text-rose-100'],
                warning: ['⚠️', 'border-amber-500/40 text-amber-100'],
                info: ['✨', 'border-indigo-500/40 text-slate-100'],
            };
            const [ic, cls] = styles[type] || styles.info;
            icon.textContent = ic;
            msg.textContent = message;
            el.className = `fixed bottom-5 right-5 z-50 max-w-md bg-slate-900 border ${cls} text-xs px-4 py-3 rounded-xl shadow-2xl flex items-center space-x-2.5`;
            if (toastTimeout) clearTimeout(toastTimeout);
            toastTimeout = setTimeout(() => el.classList.add('hidden'), 4500);
        }

        function switchTab(tabId) {
            document.querySelectorAll('.tab-content').forEach(el => el.classList.add('hidden'));
            document.getElementById(tabId).classList.remove('hidden');

            document.querySelectorAll('[id^="nav-tab-"]').forEach(btn => {
                btn.className = "px-4 py-2.5 border-b-2 border-transparent text-slate-400 hover:text-slate-200 transition flex items-center space-x-1.5";
            });
            const activeBtn = document.getElementById('nav-' + tabId);
            if (activeBtn) {
                activeBtn.className = "px-4 py-2.5 border-b-2 border-indigo-500 text-white flex items-center space-x-1.5 transition";
            }
        }

        async function fetchData() {
            try {
                // KPIs
                const metrics = await fetch('/api/metrics').then(r => r.json());
                const usedConn = metrics.connections_used_today || 0;
                const maxConn = Math.max(1, usedConn + (metrics.connections_remaining_today ?? 3));
                document.getElementById('kpi-connections-used').textContent = usedConn;
                const limTop = document.getElementById('kpi-connections-limit-top');
                const limSub = document.getElementById('kpi-connections-limit-sub');
                if (limTop) limTop.textContent = `⚡ Limite: ${maxConn}`;
                if (limSub) limSub.textContent = `/ ${maxConn} usadas hoje`;
                const pct = Math.min(100, (usedConn / maxConn) * 100);
                document.getElementById('kpi-connections-bar').style.width = pct + '%';

                const seenCount = metrics.projects_seen_count ?? 0;
                const approvedCount = metrics.projects_approved_count ?? 0;
                const approvalRate = metrics.approval_rate_percent ?? 0;
                document.getElementById('kpi-projects-count').textContent = seenCount;
                document.getElementById('kpi-conversion-rate').textContent = `${approvedCount} aprovados (${approvalRate}%)`;

                document.getElementById('kpi-revenue').textContent = 'R$ ' + (metrics.total_revenue_earned || 0).toLocaleString('pt-BR', {minimumFractionDigits: 2});
                document.getElementById('kpi-pipeline').textContent = 'Pipeline: R$ ' + (metrics.pipeline_value || 0).toLocaleString('pt-BR', {minimumFractionDigits: 2});

                // Central de Propostas (Pendentes + Histórico + 99Freelas)
                await refreshProposalsCenter();

                // Feed de Projetos
                allProjects = await fetch('/api/projects').then(r => r.json());
                const feedBadge = document.getElementById('tab-feed-badge');
                if (feedBadge) feedBadge.textContent = allProjects.length;
                applyFeedFilters();

                // Kanban
                const kanban = await fetch('/api/kanban').then(r => r.json());
                renderKanban(kanban);

                // Checa Sessão 99Freelas, Gemini IA e Chat Real
                const sess = await fetch('/api/auth/status').then(r => r.json());
                updateSessionBadge(sess);
                await fetchAIStatus();
                await fetchRealConversations();
                await fetchFollowups();
            } catch (err) {
                console.error("Erro na busca de dados:", err);
            }
        }

        let allConversations = [];
        let activeConversationId = null;
        let chatFilterMode = 'all';
        const chatDrafts = {};
        const chatThreadCache = {};

        function toggleChatPlayground() {
            const panel = document.getElementById('chat-playground-panel');
            if (!panel) return;
            panel.classList.toggle('hidden');
        }

        function setChatFilter(mode) {
            chatFilterMode = mode;
            ['all', 'unread', 'client'].forEach(m => {
                const btn = document.getElementById('chat-flt-' + m);
                if (!btn) return;
                if (m === mode) {
                    btn.className = 'chat-flt-btn flex-1 text-[11px] font-medium py-1 rounded-md bg-sky-600 text-white transition';
                } else {
                    btn.className = 'chat-flt-btn flex-1 text-[11px] font-medium py-1 rounded-md bg-slate-800 text-slate-400 hover:text-white transition';
                }
            });
            renderRealConversations();
        }

        function formatChatTime(tsMs) {
            if (!tsMs) return '';
            try {
                const d = new Date(Number(tsMs));
                if (isNaN(d.getTime())) return '';
                const now = new Date();
                const sameDay = d.toDateString() === now.toDateString();
                if (sameDay) {
                    return d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
                }
                return d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' }) + ' ' +
                       d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
            } catch (_) {
                return '';
            }
        }

        function getInitials(name) {
            const parts = String(name || 'CL').trim().split(/\\s+/).filter(Boolean);
            if (!parts.length) return 'CL';
            return (parts[0][0] + (parts[1] ? parts[1][0] : (parts[0][1] || ''))).toUpperCase();
        }

        async function fetchRealConversations() {
            try {
                const convs = await fetch('/api/chat/conversations').then(r => r.json());
                allConversations = Array.isArray(convs) ? convs : [];
                renderRealConversations();
                if (!activeConversationId && allConversations.length > 0) {
                    selectConversation(String(allConversations[0].conversation_id || ''));
                }
            } catch (e) {
                console.error("Erro ao carregar conversas:", e);
            }
        }

        async function syncFreelasChat() {
            const btn = document.getElementById('btn-sync-chat');
            if (btn) { btn.disabled = true; btn.textContent = '⏳ Sincronizando...'; }
            showToast('🔄 Buscando conversas recentes no 99Freelas...', 'info');
            try {
                const res = await fetch('/api/chat/sync', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}' }).then(r => r.json());
                allConversations = Array.isArray(res.conversations) ? res.conversations : [];
                renderRealConversations();
                if (activeConversationId) {
                    await loadConversationThread(activeConversationId, true);
                } else if (allConversations.length > 0) {
                    await selectConversation(String(allConversations[0].conversation_id || ''));
                }
                showToast(res.message || 'Chat sincronizado!', 'success');
            } catch (e) {
                showToast('Erro ao sincronizar chat: ' + e.message, 'error');
            } finally {
                if (btn) { btn.disabled = false; btn.textContent = '🔄 Sincronizar'; }
            }
        }

        function renderRealConversations(convsOverride) {
            if (Array.isArray(convsOverride)) {
                allConversations = convsOverride;
            }
            const box = document.getElementById('real-chat-list');
            const badge = document.getElementById('tab-chat-badge');
            const stats = document.getElementById('chat-inbox-stats');
            const unreadCount = allConversations.filter(c => !c.read && !c.sent_by_me).length;

            if (badge) badge.textContent = unreadCount > 0 ? `${unreadCount} 🔴` : String(allConversations.length);
            if (stats) {
                stats.textContent = unreadCount > 0
                    ? `${allConversations.length} conversas • ${unreadCount} não lida(s)`
                    : `${allConversations.length} conversas`;
            }
            if (!box) return;

            const q = (document.getElementById('chat-search-input')?.value || '').trim().toLowerCase();
            const filtered = allConversations.filter(c => {
                const isUnread = !c.read && !c.sent_by_me;
                if (chatFilterMode === 'unread' && !isUnread) return false;
                if (chatFilterMode === 'client' && c.sent_by_me) return false;
                if (q) {
                    const hay = `${c.sender_name || ''} ${c.project_title || ''} ${c.last_text || ''}`.toLowerCase();
                    if (!hay.includes(q)) return false;
                }
                return true;
            });

            if (!filtered.length) {
                box.innerHTML = '<div class="p-6 text-center text-slate-500 text-xs">Nenhuma conversa encontrada com esse filtro.</div>';
                return;
            }

            box.innerHTML = filtered.map(c => {
                const cid = String(c.conversation_id || '');
                const isActive = cid === activeConversationId;
                const isUnread = !c.read && !c.sent_by_me;
                const initials = escapeHtml(getInitials(c.sender_name || 'Cliente'));
                const timeStr = formatChatTime(c.timestamp_ms);
                const prefix = c.sent_by_me ? 'Você: ' : '';
                const snippet = String(c.last_text || '').replace(/\\s+/g, ' ').trim();
                const activeCls = isActive
                    ? 'bg-indigo-600/15 border-l-2 border-l-indigo-400'
                    : 'hover:bg-slate-800/60 border-l-2 border-l-transparent';

                return `
                    <button type="button" onclick="selectConversation('${escapeHtml(cid)}')"
                        class="w-full text-left px-3 py-2.5 transition flex items-start gap-2.5 ${activeCls}">
                        <div class="relative shrink-0 w-8 h-8 rounded-full ${isUnread ? 'bg-rose-500/20 text-rose-200 border border-rose-500/40' : 'bg-slate-800 text-slate-300 border border-slate-700'} flex items-center justify-center text-[11px] font-bold mt-0.5">
                            ${initials}
                            ${isUnread ? '<span class="absolute -top-0.5 -right-0.5 w-2.5 h-2.5 rounded-full bg-rose-500 ring-2 ring-slate-900"></span>' : ''}
                        </div>
                        <div class="min-w-0 flex-1 space-y-0.5">
                            <div class="flex items-center justify-between gap-1.5">
                                <span class="text-xs font-semibold ${isUnread ? 'text-white' : 'text-slate-200'} truncate">${escapeHtml(c.sender_name || 'Cliente')}</span>
                                <span class="text-[10px] text-slate-500 shrink-0">${escapeHtml(timeStr)}</span>
                            </div>
                            <div class="text-[11px] text-sky-400/90 truncate">${escapeHtml(c.project_title || 'Projeto 99Freelas')}</div>
                            <div class="text-[11px] ${isUnread ? 'text-slate-200 font-medium' : 'text-slate-400'} truncate">${escapeHtml(prefix + snippet)}</div>
                        </div>
                    </button>
                `;
            }).join('');
        }

        function saveActiveChatDraft() {
            if (!activeConversationId) return;
            const inp = document.getElementById('chat-composer-input');
            if (inp) chatDrafts[activeConversationId] = inp.value;
        }

        function handleChatComposerKey(ev) {
            if ((ev.ctrlKey || ev.metaKey) && ev.key === 'Enter') {
                ev.preventDefault();
                sendActiveChatReply();
            }
        }

        async function selectConversation(convId) {
            if (!convId) return;
            activeConversationId = String(convId);
            renderRealConversations();

            const conv = allConversations.find(c => String(c.conversation_id) === activeConversationId) || { conversation_id: activeConversationId };
            renderChatHeader(conv);

            // Habilita composer e restaura rascunho ou sugestão salva
            const inp = document.getElementById('chat-composer-input');
            const btnSuggest = document.getElementById('btn-chat-suggest');
            const btnSend = document.getElementById('btn-chat-send');
            if (inp) {
                inp.disabled = false;
                inp.placeholder = `Responder para ${conv.sender_name || 'Cliente'}...`;
                inp.value = (chatDrafts[activeConversationId] !== undefined)
                    ? chatDrafts[activeConversationId]
                    : (conv.suggested_reply || '');
            }
            if (btnSuggest) btnSuggest.disabled = false;
            if (btnSend) btnSend.disabled = false;
            const btnMini = document.getElementById('btn-chat-miniscope');
            const btnExtra = document.getElementById('btn-chat-extrascope');
            if (btnMini) btnMini.disabled = false;
            if (btnExtra) btnExtra.disabled = false;

            if (chatThreadCache[activeConversationId]) {
                renderChatThread(chatThreadCache[activeConversationId]);
            } else {
                const msgBox = document.getElementById('chat-thread-messages');
                if (msgBox) {
                    msgBox.innerHTML = '<div class="h-full flex items-center justify-center text-xs text-slate-500">⏳ Carregando histórico da conversa...</div>';
                }
            }
            await loadConversationThread(activeConversationId, false);
        }

        function renderChatHeader(conv) {
            const header = document.getElementById('chat-thread-header');
            if (!header) return;
            const cid = escapeHtml(String(conv.conversation_id || ''));
            const chatUrl = conv.chat_url || `https://www.99freelas.com.br/talk/${cid}`;
            header.innerHTML = `
                <div class="flex items-center gap-2.5 min-w-0">
                    <div class="w-8 h-8 rounded-full bg-indigo-500/20 border border-indigo-500/40 text-indigo-200 flex items-center justify-center text-[11px] font-bold shrink-0">
                        ${escapeHtml(getInitials(conv.sender_name || 'Cliente'))}
                    </div>
                    <div class="min-w-0">
                        <div class="text-xs font-bold text-white truncate">${escapeHtml(conv.sender_name || 'Cliente')} <span class="text-[10px] font-normal text-slate-500">#${cid}</span></div>
                        <div class="text-[11px] text-sky-400 truncate">${escapeHtml(conv.project_title || 'Projeto 99Freelas')}</div>
                    </div>
                </div>
                <div class="flex items-center gap-2 shrink-0">
                    <button type="button" onclick="loadConversationThread('${cid}', true)" class="text-[11px] bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700 px-2.5 py-1 rounded-lg transition">🔄 Atualizar</button>
                    <a href="${escapeHtml(chatUrl)}" target="_blank" class="text-[11px] bg-indigo-600/20 hover:bg-indigo-600/35 text-indigo-300 border border-indigo-500/30 px-2.5 py-1 rounded-lg font-medium transition">99F ↗</a>
                </div>
            `;
        }

        async function loadConversationThread(convId, showFeedback) {
            if (!convId) return;
            try {
                const data = await fetch('/api/chat/messages?conversation_id=' + encodeURIComponent(convId)).then(r => r.json());
                const msgs = Array.isArray(data.messages) ? data.messages : [];
                chatThreadCache[String(convId)] = msgs;
                if (String(convId) === activeConversationId) {
                    if (data.conversation && data.conversation.conversation_id) {
                        renderChatHeader(data.conversation);
                    }
                    renderChatThread(msgs);
                }
                if (showFeedback) showToast('Histórico atualizado!', 'success');
            } catch (e) {
                console.error('Erro ao carregar thread:', e);
                if (showFeedback) showToast('Erro ao carregar histórico: ' + e.message, 'error');
            }
        }

        function renderChatThread(messages) {
            const box = document.getElementById('chat-thread-messages');
            if (!box) return;
            if (!messages || !messages.length) {
                box.innerHTML = '<div class="h-full flex items-center justify-center text-xs text-slate-500">Nenhuma mensagem nesta conversa ainda.</div>';
                return;
            }
            box.innerHTML = messages.map(m => {
                const mine = Boolean(m.is_from_me);
                const t = formatChatTime(m.timestamp_ms);
                const align = mine ? 'justify-end' : 'justify-start';
                const bubbleCls = mine
                    ? 'bg-indigo-600/90 text-white rounded-2xl rounded-br-sm border border-indigo-500/40'
                    : 'bg-slate-900 text-slate-100 rounded-2xl rounded-bl-sm border border-slate-800';
                const metaColor = mine ? 'text-indigo-200/80' : 'text-slate-400';
                const senderLabel = mine ? 'Você' : (m.sender_name || 'Cliente');
                return `
                    <div class="flex ${align}">
                        <div class="max-w-[82%] px-3.5 py-2.5 shadow-sm ${bubbleCls}">
                            <div class="flex items-center justify-between gap-3 mb-1">
                                <span class="text-[10px] font-semibold ${metaColor}">${escapeHtml(senderLabel)}</span>
                                ${t ? `<span class="text-[10px] ${metaColor}">${escapeHtml(t)}</span>` : ''}
                            </div>
                            <div class="text-xs leading-relaxed whitespace-pre-wrap break-words">${escapeHtml(m.text || '')}</div>
                        </div>
                    </div>
                `;
            }).join('');
            box.scrollTop = box.scrollHeight;
        }

        async function suggestActiveChatReply() {
            if (!activeConversationId) return;
            const btn = document.getElementById('btn-chat-suggest');
            if (btn) { btn.disabled = true; btn.textContent = '✨ Gerando...'; }
            showToast('✨ Gemini elaborando resposta consultiva...', 'info');
            try {
                const res = await fetch('/api/chat/suggest', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({conversation_id: activeConversationId})
                }).then(r => r.json());
                if (res.success) {
                    const inp = document.getElementById('chat-composer-input');
                    if (inp) {
                        inp.value = res.reply;
                        chatDrafts[activeConversationId] = res.reply;
                        inp.focus();
                    }
                    showToast(res.used_gemini ? '✨ Resposta sugerida pelo Gemini!' : '🤖 Resposta sugerida (fallback).', 'success');
                } else {
                    showToast(res.error || 'Erro ao gerar sugestão.', 'error');
                }
            } catch (e) {
                showToast('Erro: ' + e.message, 'error');
            } finally {
                if (btn) { btn.disabled = false; btn.textContent = '✨ Sugerir com Gemini'; }
            }
        }

        async function sendActiveChatReply() {
            if (!activeConversationId) return;
            const inp = document.getElementById('chat-composer-input');
            const text = (inp?.value || '').trim();
            if (!text) return showToast('Digite uma mensagem antes de enviar.', 'warning');
            if (!confirm('Confirmar envio desta mensagem no chat do 99Freelas?')) return;
            const btn = document.getElementById('btn-chat-send');
            if (btn) { btn.disabled = true; btn.textContent = '⏳ Enviando...'; }
            try {
                const res = await fetch('/api/chat/reply', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({conversation_id: activeConversationId, text: text})
                }).then(r => r.json());
                showToast(res.message || (res.success ? 'Enviado!' : 'Erro ao enviar'), res.success ? 'success' : 'error');
                if (res.success) {
                    if (inp) inp.value = '';
                    chatDrafts[activeConversationId] = '';
                    const cached = chatThreadCache[activeConversationId] || [];
                    cached.push({
                        id: 'local-' + Date.now(),
                        sender_name: 'Você',
                        text: text,
                        is_from_me: true,
                        timestamp_ms: Date.now()
                    });
                    chatThreadCache[activeConversationId] = cached;
                    renderChatThread(cached);
                    await fetchRealConversations();
                    await loadConversationThread(activeConversationId, false);
                }
            } catch (e) {
                showToast('Erro ao enviar mensagem: ' + e.message, 'error');
            } finally {
                if (btn) { btn.disabled = false; btn.textContent = '📤 Enviar'; }
            }
        }

        async function refreshProposalsCenter() {
            await fetchPendingProposals();
            try {
                const [sentHist, rejHist, tracked] = await Promise.all([
                    fetch('/api/proposals/history?status=sent').then(r => r.json()).catch(() => []),
                    fetch('/api/proposals/history?status=rejected').then(r => r.json()).catch(() => []),
                    fetch('/api/my-proposals').then(r => r.json()).catch(() => []),
                ]);
                sentProposals = Array.isArray(sentHist) ? sentHist : [];
                rejectedProposals = Array.isArray(rejHist) ? rejHist : [];
                trackedMyProposals = Array.isArray(tracked) ? tracked : [];
                renderSentProposals();
                renderRejectedProposals();
            } catch (e) {
                console.error("Erro ao carregar histórico de propostas:", e);
            }
        }

        function switchProposalsSubTab(subTab) {
            currentProposalsSubTab = subTab;
            const lists = {
                pending: document.getElementById('pending-proposals-list'),
                sent: document.getElementById('sent-proposals-list'),
                rejected: document.getElementById('rejected-proposals-list'),
            };
            Object.entries(lists).forEach(([k, el]) => {
                if (!el) return;
                if (k === subTab) el.classList.remove('hidden');
                else el.classList.add('hidden');
            });
            document.querySelectorAll('.prop-subtab-btn').forEach(btn => {
                btn.className = "prop-subtab-btn px-3 py-1.5 rounded-lg bg-slate-900 text-slate-400 hover:text-slate-200 border border-slate-800 transition flex items-center space-x-1.5";
            });
            const activeBtn = document.getElementById('prop-subtab-' + subTab);
            if (activeBtn) {
                activeBtn.className = "prop-subtab-btn px-3 py-1.5 rounded-lg bg-indigo-600/20 text-indigo-200 border border-indigo-500/40 font-semibold transition flex items-center space-x-1.5";
            }
        }

        async function syncMyProposals99F() {
            const btn = document.getElementById('btn-sync-my-proposals');
            if (btn) { btn.disabled = true; btn.textContent = '⏳ Sincronizando...'; }
            try {
                const res = await fetch('/api/my-proposals/sync', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}' }).then(r => r.json());
                showToast(res.message || 'Sincronização concluída!', res.success ? 'success' : 'error');
                await refreshProposalsCenter();
                switchProposalsSubTab('sent');
            } catch (e) {
                showToast('Erro ao sincronizar /my-proposals: ' + e.message, 'error');
            } finally {
                if (btn) { btn.disabled = false; btn.textContent = '🔄 Sincronizar 99Freelas'; }
            }
        }

        async function cleanupSaturatedProposals() {
            if (!confirm("Descartar automaticamente todas as propostas pendentes cujos projetos já passaram do limite máximo de concorrência?")) return;
            try {
                const res = await fetch('/api/proposals/cleanup-saturated', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: '{}'
                }).then(r => r.json());
                showToast(res.message || 'Limpeza concluída!', res.removed_count > 0 ? 'success' : 'info');
                await fetchData();
            } catch (e) {
                showToast('Erro ao limpar propostas saturadas: ' + e.message, 'error');
            }
        }

        function renderSentProposals() {
            const container = document.getElementById('sent-proposals-list');
            const badge = document.getElementById('prop-subbadge-sent');
            const totalSent = Math.max(trackedMyProposals.length, sentProposals.length);
            if (badge) badge.textContent = totalSent;
            if (!container) return;

            const parts = [];
            if (trackedMyProposals.length > 0) {
                parts.push(`
                    <div class="space-y-2">
                        <div class="text-[11px] font-semibold text-indigo-300 uppercase tracking-wider">📡 Status Real no 99Freelas (/my-proposals)</div>
                        ${trackedMyProposals.map(it => {
                            const st = it.status_label || 'Enviada';
                            const low = st.toLowerCase();
                            const badgeCls = (low.includes('aceit') || low.includes('andamento'))
                                ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                                : ((low.includes('rejeit') || low.includes('recus') || low.includes('cancel'))
                                    ? 'bg-rose-500/15 text-rose-300 border-rose-500/30'
                                    : 'bg-sky-500/15 text-sky-300 border-sky-500/30');
                            return `
                                <div class="bg-slate-900 border border-slate-800 rounded-xl p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                                    <div class="space-y-1">
                                        <div class="flex items-center flex-wrap gap-2">
                                            <span class="text-[10px] px-2 py-0.5 rounded-full border font-semibold ${badgeCls}">${escapeHtml(st)}</span>
                                            <a href="${escapeHtml(it.project_url || '#')}" target="_blank" class="text-xs font-semibold text-slate-100 hover:text-indigo-300 transition">${escapeHtml(it.project_title || 'Projeto')} ↗</a>
                                        </div>
                                        <div class="text-[11px] text-slate-400 flex items-center flex-wrap gap-3">
                                            <span>💰 Oferta: <strong class="text-emerald-400">R$ ${Number(it.offer_value || 0).toFixed(2)}</strong></span>
                                            ${it.delivery_text ? `<span>⏱️ ${escapeHtml(it.delivery_text)}</span>` : ''}
                                            ${it.sent_date ? `<span>📅 ${escapeHtml(it.sent_date)}</span>` : ''}
                                        </div>
                                    </div>
                                    <div class="flex items-center gap-2">
                                        ${it.chat_url ? `<a href="${escapeHtml(it.chat_url)}" target="_blank" class="text-[11px] bg-sky-600/20 hover:bg-sky-600/35 text-sky-200 border border-sky-500/30 px-2.5 py-1 rounded-lg transition">💬 Chat (${it.messages_count || 0})</a>` : ''}
                                        <a href="${escapeHtml(it.project_url || '#')}" target="_blank" class="text-[11px] bg-slate-800 hover:bg-slate-700 text-slate-200 px-2.5 py-1 rounded-lg transition">Ver Anúncio ↗</a>
                                    </div>
                                </div>
                            `;
                        }).join('')}
                    </div>
                `);
            }

            if (sentProposals.length > 0) {
                parts.push(`
                    <div class="space-y-2 pt-1">
                        <div class="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">🚀 Histórico Local Enviado pelo Bot</div>
                        ${sentProposals.map(p => `
                            <div class="bg-slate-900/80 border border-slate-800/80 rounded-xl p-3.5 space-y-2">
                                <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                                    <div class="flex items-center flex-wrap gap-2">
                                        <span class="text-[10px] px-2 py-0.5 rounded-full border font-semibold ${p.simulated ? 'bg-amber-500/15 text-amber-300 border-amber-500/30' : 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'}">${p.simulated ? '🧪 DRY-RUN' : '🚀 LIVE'}</span>
                                        ${p.auto_submitted ? '<span class="text-[10px] px-1.5 py-0.5 rounded bg-purple-500/15 text-purple-300 border border-purple-500/30">⚡ AUTO</span>' : ''}
                                        <span class="text-xs font-semibold text-slate-100">${escapeHtml(p.project_title || 'Projeto')}</span>
                                        ${p.project_url ? `<a href="${escapeHtml(p.project_url)}" target="_blank" class="text-xs text-indigo-400 hover:text-indigo-300">↗</a>` : ''}
                                    </div>
                                    <div class="text-[11px] text-slate-400">
                                        <strong class="text-emerald-400">R$ ${Number(p.price || 0).toFixed(2)}</strong> • ${p.delivery_days || 2}d
                                    </div>
                                </div>
                                <div class="text-[11px] text-slate-400 line-clamp-2">${escapeHtml(p.proposal_text || '')}</div>
                            </div>
                        `).join('')}
                    </div>
                `);
            }

            if (parts.length === 0) {
                container.innerHTML = `
                    <div class="bg-slate-900/60 border border-slate-800/80 rounded-xl p-8 text-center text-slate-500 text-xs">
                        <span class="text-2xl block mb-2">🚀</span>
                        Nenhuma proposta enviada registrada ainda. Clique em <strong>🔄 Sincronizar 99Freelas</strong> para puxar seu histórico de <code>/my-proposals</code>!
                    </div>
                `;
            } else {
                container.innerHTML = parts.join('');
            }
        }

        function renderRejectedProposals() {
            const container = document.getElementById('rejected-proposals-list');
            const badge = document.getElementById('prop-subbadge-rejected');
            if (badge) badge.textContent = rejectedProposals.length;
            if (!container) return;
            if (rejectedProposals.length === 0) {
                container.innerHTML = `
                    <div class="bg-slate-900/60 border border-slate-800/80 rounded-xl p-8 text-center text-slate-500 text-xs">
                        Nenhuma proposta descartada no histórico.
                    </div>
                `;
                return;
            }
            container.innerHTML = rejectedProposals.slice(0, 40).map(p => `
                <div class="bg-slate-900/70 border border-slate-800/80 rounded-xl p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div class="space-y-1">
                        <div class="flex items-center gap-2">
                            <span class="text-[10px] bg-rose-500/10 text-rose-300 border border-rose-500/20 px-2 py-0.5 rounded-full">Descartada</span>
                            <span class="text-xs font-semibold text-slate-200">${escapeHtml(p.project_title || 'Projeto')}</span>
                            ${p.project_url ? `<a href="${escapeHtml(p.project_url)}" target="_blank" class="text-xs text-indigo-400 hover:text-indigo-300">↗</a>` : ''}
                        </div>
                        <div class="text-[11px] text-slate-400">
                            ${escapeHtml(p.rejection_reason || 'Descartada manualmente')} • R$ ${Number(p.price || 0).toFixed(2)} (${p.delivery_days || 2}d)
                        </div>
                    </div>
                    <button onclick="createProposalFromProject('${escapeHtml(String(p.project_id || ''))}')" class="text-[11px] bg-emerald-600/20 hover:bg-emerald-600/35 text-emerald-200 border border-emerald-500/30 px-3 py-1 rounded-lg transition whitespace-nowrap">
                        ✍️ Gerar Novamente
                    </button>
                </div>
            `).join('');
        }

        async function fetchPendingProposals() {
            try {
                pendingProposals = await fetch('/api/proposals/pending').then(r => r.json());
                renderPendingProposals(pendingProposals);
            } catch (e) {
                console.error("Erro ao buscar propostas pendentes:", e);
            }
        }

        function renderPendingProposals(proposals) {
            const container = document.getElementById('pending-proposals-list');
            const kpiCount = document.getElementById('kpi-pending-count');
            const tabBadge = document.getElementById('tab-proposals-badge');
            const subBadge = document.getElementById('prop-subbadge-pending');
            const pulse = document.getElementById('kpi-pending-pulse');

            kpiCount.textContent = proposals.length;
            tabBadge.textContent = proposals.length;
            if (subBadge) subBadge.textContent = proposals.length;

            if (proposals.length > 0) {
                pulse.classList.remove('hidden');
            } else {
                pulse.classList.add('hidden');
            }

            if (proposals.length === 0) {
                container.innerHTML = `
                    <div class="bg-slate-900/60 border border-slate-800/80 rounded-xl p-8 text-center text-slate-500 text-xs">
                        <span class="text-2xl block mb-2">☕</span>
                        Tudo limpo! Nenhuma proposta pendente no momento. Quando o monitor identificar oportunidades com score alto, elas aparecerão aqui.
                    </div>
                `;
                return;
            }

            container.innerHTML = proposals.map(p => {
                const deltaWarn = (p.proposals_delta && p.proposals_delta > 0)
                    ? `<span class="bg-amber-500/15 text-amber-300 border border-amber-500/30 text-[10px] px-1.5 py-0.5 rounded font-semibold">⚠️ +${p.proposals_delta} novas prop.</span>`
                    : '';
                return `
                <div class="bg-slate-900 border border-slate-800/90 hover:border-slate-700/80 p-4 rounded-xl shadow-sm transition space-y-3">
                    <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                        <div class="space-y-1">
                            <div class="flex items-center flex-wrap gap-2">
                                <span class="bg-purple-500/10 text-purple-300 font-bold px-2 py-0.5 rounded text-[11px] border border-purple-500/20">
                                    Score ${p.score ? Number(p.score).toFixed(0) : '85'}/100
                                </span>
                                ${p.is_exclusive ? '<span class="bg-amber-500/20 text-amber-300 border border-amber-500/40 text-[10px] px-1.5 py-0.5 rounded font-semibold">⭐ Pro</span>' : ''}
                                ${formatFreshness(p.published_at)}
                                ${deltaWarn}
                                <h3 class="font-semibold text-sm text-slate-100">${escapeHtml(p.project_title || 'Projeto 99Freelas')}</h3>
                                ${p.project_url ? `<a href="${p.project_url}" target="_blank" class="text-xs text-indigo-400 hover:text-indigo-300">↗</a>` : ''}
                            </div>
                            <div class="text-[11px] text-slate-400 flex items-center flex-wrap gap-x-3 gap-y-1">
                                <span>Cliente: <strong>${escapeHtml(p.client_name || 'Cliente')}</strong></span>
                                ${formatClientQualityBadge(p)}
                                <span>•</span>
                                <span>Orçamento: <strong>${formatBudget(p)}</strong></span>
                                <span>•</span>
                                <span>Concorrência: <strong>${p.proposals_count || 0} propostas</strong></span>
                                <span>•</span>
                                <span>Sua Oferta: <strong class="text-emerald-400">R$ ${(p.price ? Number(p.price).toFixed(2) : '0.00')}</strong> (${p.delivery_days || 1} dias)</span>
                            </div>
                        </div>
                        <div class="flex items-center space-x-2 self-end sm:self-auto">
                            <button onclick="openProposalModal(${p.id})" class="text-xs bg-slate-800 hover:bg-slate-700 text-slate-200 px-3 py-1.5 rounded-lg border border-slate-700 transition">
                                ✏️ Revisar / Editar
                            </button>
                            <button onclick="quickApproveProposal(${p.id})" class="text-xs bg-emerald-600 hover:bg-emerald-500 text-white font-semibold px-3.5 py-1.5 rounded-lg transition shadow">
                                ✅ Aprovar &amp; Enviar
                            </button>
                            <button onclick="quickRejectProposal(${p.id})" title="Descartar sem gastar conexão" class="text-xs bg-slate-800/60 hover:bg-rose-500/20 text-slate-400 hover:text-rose-300 px-2.5 py-1.5 rounded-lg transition">
                                ✕
                            </button>
                        </div>
                    </div>

                    <div class="bg-slate-950/60 border border-slate-800/60 rounded-lg p-3 text-xs text-slate-300 line-clamp-2 leading-relaxed font-sans">
                        ${escapeHtml(p.proposal_text || '')}
                    </div>
                </div>
            `;
            }).join('');
        }

        async function quickApproveProposal(propId) {
            if (!confirm("Confirmar envio da proposta? Uma conexão será debitada da cota diária.")) return;
            try {
                const res = await fetch('/api/proposals/approve', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({proposal_id: propId})
                }).then(r => r.json());

                if (res.success) {
                    showToast("🚀 " + res.message, 'success');
                    fetchData();
                } else {
                    showToast("Erro: " + (res.message || res.error || "Falha ao enviar proposta."), 'error');
                }
            } catch (e) {
                alert("Erro ao aprovar proposta: " + e.message);
            }
        }

        async function quickRejectProposal(propId) {
            if (!confirm("Descartar esta proposta? Nenhuma conexão será gasta.")) return;
            try {
                const res = await fetch('/api/proposals/reject', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({proposal_id: propId})
                }).then(r => r.json());

                if (res.success) {
                    fetchData();
                }
            } catch (e) {
                alert("Erro ao descartar: " + e.message);
            }
        }

        function updateProposalCharCounter() {
            const ta = document.getElementById('modal-prop-text');
            const counter = document.getElementById('modal-prop-char-count');
            if (!ta || !counter) return;
            const len = ta.value.length;
            counter.textContent = `${len} / 3000`;
            counter.className = len > 2800
                ? 'text-[10px] font-mono-code text-rose-400 font-bold'
                : 'text-[10px] font-mono-code text-slate-500';
        }

        function adjustModalPrice(factor) {
            const el = document.getElementById('modal-prop-price');
            if (!el) return;
            const cur = parseFloat(el.value) || 100;
            const next = Math.max(50, Math.round((cur * factor) / 5) * 5);
            el.value = next;
        }

        async function copyCurrentProposalText() {
            const text = document.getElementById('modal-prop-text')?.value || '';
            if (!text) return;
            try {
                await navigator.clipboard.writeText(text);
                showToast('📋 Texto da proposta copiado para a área de transferência!', 'success');
            } catch (e) {
                showToast('Não foi possível copiar automaticamente.', 'warning');
            }
        }

        function openProposalModal(propId) {
            const p = pendingProposals.find(item => item.id == propId);
            if (!p) return;
            currentModalProposal = p;

            document.getElementById('modal-prop-title').textContent = p.project_title || 'Revisar Proposta';
            document.getElementById('modal-prop-client').textContent = `Cliente: ${p.client_name || 'Não informado'} • Concorrência: ${p.proposals_count || 0} propostas • Score: ${Number(p.score || 0).toFixed(0)}/100`;

            const linkEl = document.getElementById('modal-prop-link');
            if (linkEl) {
                if (p.project_url) { linkEl.href = p.project_url; linkEl.classList.remove('hidden'); }
                else { linkEl.classList.add('hidden'); }
            }

            // Alerta de concorrência atualizada
            const alertBox = document.getElementById('modal-prop-comp-alert');
            const alertTxt = document.getElementById('modal-prop-comp-alert-text');
            if (alertBox && alertTxt) {
                if (p.proposals_delta && p.proposals_delta > 0) {
                    alertBox.classList.remove('hidden');
                    alertTxt.textContent = `Atenção: a concorrência subiu de ${p.initial_proposals_count} para ${p.proposals_count} propostas (+${p.proposals_delta}) desde que entrou na fila!`;
                } else {
                    alertBox.classList.add('hidden');
                }
            }

            // Briefing do projeto no modal
            const budgetBadge = document.getElementById('modal-prop-budget-badge');
            if (budgetBadge) budgetBadge.textContent = `Orçamento: ${formatBudget(p)}`;
            const briefingEl = document.getElementById('modal-prop-briefing');
            if (briefingEl) briefingEl.textContent = p.project_description || 'Sem descrição detalhada salva.';
            const skillsEl = document.getElementById('modal-prop-skills');
            if (skillsEl) {
                const sks = [...new Set([...(p.skills_required || []), ...(p.matched_tags || [])])].slice(0, 8);
                skillsEl.innerHTML = sks.map(s => `<span class="bg-slate-800 text-slate-300 border border-slate-700 text-[10px] px-1.5 py-0.5 rounded">${escapeHtml(s)}</span>`).join('');
            }
            const angleEl = document.getElementById('modal-prop-ai-angle');
            if (angleEl) {
                const angle = p.ai_analysis && p.ai_analysis.technical_angle;
                if (angle) {
                    angleEl.classList.remove('hidden');
                    angleEl.textContent = `💡 Gancho IA: ${angle}`;
                } else {
                    angleEl.classList.add('hidden');
                }
            }

            document.getElementById('modal-prop-price').value = p.price || 0;
            document.getElementById('modal-prop-days').value = p.delivery_days || 2;
            document.getElementById('modal-prop-text').value = p.proposal_text || '';
            const customEl = document.getElementById('modal-prop-custom-instruction');
            if (customEl) customEl.value = '';
            updateProposalCharCounter();

            document.getElementById('modal-proposal').classList.remove('hidden');
        }

        function closeProposalModal() {
            document.getElementById('modal-proposal').classList.add('hidden');
            currentModalProposal = null;
        }

        async function saveProposalDraft() {
            if (!currentModalProposal) return;
            const price = parseFloat(document.getElementById('modal-prop-price').value);
            const days = parseInt(document.getElementById('modal-prop-days').value, 10) || 2;
            const text = document.getElementById('modal-prop-text').value.trim();
            if (!text) {
                showToast("O texto da proposta não pode ficar vazio!", 'warning');
                return;
            }
            try {
                const res = await fetch('/api/proposals/save-draft', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        proposal_id: currentModalProposal.id,
                        price: price,
                        delivery_days: days,
                        edited_text: text,
                    })
                }).then(r => r.json());
                if (res.success) {
                    currentModalProposal.price = price;
                    currentModalProposal.delivery_days = days;
                    currentModalProposal.proposal_text = text;
                    showToast("💾 Rascunho salvo! Nenhuma conexão foi gasta.", 'success');
                    fetchPendingProposals();
                } else {
                    showToast(res.error || 'Erro ao salvar rascunho.', 'error');
                }
            } catch (e) {
                showToast('Erro de comunicação: ' + e.message, 'error');
            }
        }

        async function confirmApproveProposal() {
            if (!currentModalProposal) return;
            const price = parseFloat(document.getElementById('modal-prop-price').value);
            const days = parseInt(document.getElementById('modal-prop-days').value, 10) || 2;
            const text = document.getElementById('modal-prop-text').value.trim();

            if (!text) {
                alert("O texto da proposta não pode ficar vazio!");
                return;
            }

            const btn = document.getElementById('btn-modal-approve');
            btn.disabled = true;
            btn.innerHTML = `<span>⏳ Despachando...</span>`;

            try {
                const res = await fetch('/api/proposals/approve', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        proposal_id: currentModalProposal.id,
                        price: price,
                        delivery_days: days,
                        edited_text: text
                    })
                }).then(r => r.json());

                if (res.success) {
                    closeProposalModal();
                    showToast("🎉 " + res.message, 'success');
                    fetchData();
                } else {
                    showToast("Erro: " + (res.message || res.error || "Falha ao enviar proposta."), 'error');
                }
            } catch (e) {
                alert("Erro ao aprovar proposta: " + e.message);
            } finally {
                btn.disabled = false;
                btn.innerHTML = `<span>✅ Aprovar &amp; Enviar Agora</span>`;
            }
        }

        async function rejectCurrentProposal() {
            if (!currentModalProposal) return;
            await quickRejectProposal(currentModalProposal.id);
            closeProposalModal();
        }

        async function regenerateProposalWithStyle(style) {
            if (!currentModalProposal) return;
            const textarea = document.getElementById('modal-prop-text');
            const price = parseFloat(document.getElementById('modal-prop-price').value) || currentModalProposal.price;
            const days = parseInt(document.getElementById('modal-prop-days').value, 10) || currentModalProposal.delivery_days || 2;
            const customInstruction = (document.getElementById('modal-prop-custom-instruction')?.value || '').trim();
            const prevText = textarea.value;
            textarea.disabled = true;
            showToast(
                customInstruction
                    ? `✨ Gemini refinando proposta com sua instrução...`
                    : `✨ Gemini reescrevendo proposta no estilo '${style}'...`,
                'info'
            );
            try {
                const res = await fetch('/api/proposals/regenerate', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        proposal_id: currentModalProposal.id,
                        style: style,
                        price: price,
                        delivery_days: days,
                        custom_instruction: customInstruction,
                    })
                }).then(r => r.json());
                if (res.success && res.proposal_text) {
                    textarea.value = res.proposal_text;
                    currentModalProposal.proposal_text = res.proposal_text;
                    currentModalProposal.price = price;
                    currentModalProposal.delivery_days = days;
                    updateProposalCharCounter();
                    showToast(res.used_gemini ? `✨ Proposta refinada com Gemini (${style})!` : `⚠️ Gemini indisponível, aplicado template (${res.ai_error || 'fallback'}).`, res.used_gemini ? 'success' : 'warning');
                    fetchPendingProposals();
                } else {
                    textarea.value = prevText;
                    showToast(res.error || 'Falha ao regenerar proposta.', 'error');
                }
            } catch (e) {
                textarea.value = prevText;
                showToast('Erro de comunicação: ' + e.message, 'error');
            } finally {
                textarea.disabled = false;
            }
        }

        function formatFreshness(publishedAt) {
            if (!publishedAt) return '';
            const ts = Date.parse(publishedAt);
            if (isNaN(ts)) return '';
            const diffMin = Math.max(0, Math.floor((Date.now() - ts) / 60000));
            if (diffMin <= 30) return `<span class="bg-amber-500/15 text-amber-300 border border-amber-500/30 text-[10px] px-1.5 py-0.2 rounded font-semibold">🔥 há ${diffMin}m</span>`;
            if (diffMin < 120) return `<span class="bg-sky-500/10 text-sky-300 border border-sky-500/20 text-[10px] px-1.5 py-0.2 rounded">⚡ há ${diffMin}m</span>`;
            const hrs = Math.floor(diffMin / 60);
            if (hrs < 48) return `<span class="text-[10px] text-slate-500">🕒 há ${hrs}h</span>`;
            return `<span class="text-[10px] text-slate-500">🕒 há ${Math.floor(hrs / 24)}d</span>`;
        }

        function formatBudget(p) {
            const min = p.budget_min ? Number(p.budget_min) : null;
            const max = p.budget_max ? Number(p.budget_max) : null;
            if (min && max && min !== max) return `R$ ${min.toFixed(0)} - ${max.toFixed(0)}`;
            if (min || max) return `R$ ${(min || max).toFixed(0)}`;
            return 'A combinar';
        }

        async function runQuickSearch99F() {
            const input = document.getElementById('quick-search-input');
            const btn = document.getElementById('btn-quick-search');
            const query = (input?.value || '').trim();
            if (!query) {
                showToast('Digite um termo para pesquisar no 99Freelas (ex.: n8n, python, scraping).', 'warning');
                return;
            }
            if (btn) { btn.disabled = true; btn.textContent = '⏳ Buscando...'; }
            showToast(`🔎 Pesquisando '${query}' direto no 99Freelas...`, 'info');
            try {
                const res = await fetch('/api/projects/quick-search', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({ query: query, max_pages: 1 })
                }).then(r => r.json());
                if (res.success) {
                    await fetchData();
                    const feedFilterInput = document.getElementById('feed-search-input');
                    if (feedFilterInput) feedFilterInput.value = query;
                    feedPage = 1;
                    applyFeedFilters();
                    showToast(`✅ ${res.message}`, 'success');
                } else {
                    showToast(res.error || res.message || 'Falha na busca.', 'error');
                }
            } catch (e) {
                showToast('Erro na busca rápida: ' + e.message, 'error');
            } finally {
                if (btn) { btn.disabled = false; btn.textContent = '🔎 Buscar no 99F'; }
            }
        }

        async function importProjectByUrl() {
            const input = document.getElementById('import-url-input');
            const btn = document.getElementById('btn-import-url');
            const url = (input?.value || '').trim();
            if (!url || !url.includes('99freelas.com.br')) {
                showToast('Cole um link válido de projeto do 99Freelas.', 'warning');
                return;
            }
            if (btn) { btn.disabled = true; btn.textContent = '⏳ Lendo...'; }
            showToast('🔗 Lendo página completa do 99Freelas e redigindo proposta com Gemini...', 'info');
            try {
                const res = await fetch('/api/projects/import-url', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({ url: url, generate_proposal: true, style: 'equilibrada' })
                }).then(r => r.json());
                if (res.success) {
                    if (input) input.value = '';
                    await fetchData();
                    showToast(`🎉 ${res.message}`, 'success');
                    if (res.proposal_id) {
                        switchTab('tab-proposals');
                        switchProposalsSubTab('pending');
                        openProposalModal(res.proposal_id);
                    }
                } else {
                    showToast(res.error || 'Falha ao importar projeto.', 'error');
                }
            } catch (e) {
                showToast('Erro ao importar URL: ' + e.message, 'error');
            } finally {
                if (btn) { btn.disabled = false; btn.textContent = '⚡ Importar & Propor'; }
            }
        }

        function toggleFeedChip(chipName) {
            feedChips[chipName] = !feedChips[chipName];
            const el = document.getElementById('chip-feed-' + chipName);
            if (el) {
                if (feedChips[chipName]) {
                    el.className = "px-2.5 py-1 rounded-full bg-indigo-600/25 border border-indigo-400/60 text-indigo-100 font-semibold transition";
                } else {
                    el.className = "px-2.5 py-1 rounded-full bg-slate-900 border border-slate-800 text-slate-300 hover:border-slate-600 transition";
                }
            }
            feedPage = 1;
            applyFeedFilters();
        }

        function changeFeedPage(delta) {
            feedPage = Math.max(1, feedPage + delta);
            applyFeedFilters();
        }

        function renderProjectsTable(projects) {
            const tbody = document.getElementById('projects-table');
            const counterEl = document.getElementById('feed-results-counter');
            const pagBar = document.getElementById('feed-pagination-bar');
            const pageInfo = document.getElementById('feed-page-info');
            const btnPrev = document.getElementById('btn-feed-prev');
            const btnNext = document.getElementById('btn-feed-next');

            if (counterEl) counterEl.textContent = `${projects.length} projeto(s) encontrado(s)`;

            if (projects.length === 0) {
                tbody.innerHTML = '<tr><td colspan="6" class="px-4 py-8 text-center text-slate-500">Nenhum projeto encontrado para este filtro. Use a <strong>🔎 Busca Instantânea</strong> acima ou clique em <strong>⚡ Buscar Agora</strong>!</td></tr>';
                if (pagBar) pagBar.classList.add('hidden');
                return;
            }

            const totalPages = Math.max(1, Math.ceil(projects.length / FEED_PER_PAGE));
            if (feedPage > totalPages) feedPage = totalPages;
            const start = (feedPage - 1) * FEED_PER_PAGE;
            const pageItems = projects.slice(start, start + FEED_PER_PAGE);

            if (pagBar) {
                if (totalPages > 1) {
                    pagBar.classList.remove('hidden');
                    if (pageInfo) pageInfo.textContent = `Página ${feedPage} de ${totalPages} (${projects.length} projetos)`;
                    if (btnPrev) btnPrev.disabled = feedPage <= 1;
                    if (btnNext) btnNext.disabled = feedPage >= totalPages;
                } else {
                    pagBar.classList.add('hidden');
                }
            }

            tbody.innerHTML = pageItems.map(p => {
                const isSent = p.status === 'proposal_sent';
                const isApproved = p.status === 'approved' || isSent;
                const statusBadge = isSent
                    ? '<span class="bg-indigo-500/15 text-indigo-300 text-[10px] px-2 py-0.5 rounded-full border border-indigo-500/30 font-medium">Enviada</span>'
                    : (isApproved
                        ? '<span class="bg-emerald-500/10 text-emerald-400 text-[10px] px-2 py-0.5 rounded-full border border-emerald-500/20 font-medium">Aprovado</span>'
                        : '<span class="bg-rose-500/10 text-rose-400 text-[10px] px-2 py-0.5 rounded-full border border-rose-500/20">Descartado</span>');

                const propCount = Number(p.proposals_count || 0);
                const propColor = propCount <= 5 ? 'text-emerald-400 font-semibold' : (propCount <= 15 ? 'text-amber-300' : 'text-slate-500');
                const tagsHtml = (p.matched_tags || []).slice(0, 4).map(t =>
                    `<span class="bg-emerald-500/10 text-emerald-300 border border-emerald-500/20 text-[10px] px-1.5 py-0.2 rounded">${escapeHtml(t)}</span>`
                ).join(' ');
                const hasAi = !!p.ai_analysis;
                const pidAttr = escapeHtml(String(p.id || ''));

                return `
                    <tr class="hover:bg-slate-800/40 transition">
                        <td class="px-4 py-3 max-w-md">
                            <button type="button" onclick="openProjectModal('${pidAttr}')" class="text-left group block w-full">
                                <div class="font-medium text-slate-100 group-hover:text-indigo-300 transition line-clamp-1">${escapeHtml(p.title)}</div>
                                <div class="text-[11px] text-slate-500 flex items-center flex-wrap gap-1.5 mt-0.5">
                                    <span>👤 ${escapeHtml(p.client_name || 'Cliente')}</span>
                                    ${formatClientQualityBadge(p)}
                                    ${p.is_exclusive ? '<span class="bg-amber-500/20 text-amber-300 border border-amber-500/40 text-[10px] px-1.5 py-0.2 rounded font-semibold">⭐ Exclusivo Pro</span>' : ''}
                                    ${formatFreshness(p.published_at)}
                                    ${tagsHtml}
                                </div>
                                ${p.reasons ? `<div class="text-[11px] text-slate-400 line-clamp-1 mt-1" title="${escapeHtml(p.reasons)}">↳ ${escapeHtml(p.reasons)}</div>` : ''}
                            </button>
                        </td>
                        <td class="px-4 py-3 text-slate-300 whitespace-nowrap">${formatBudget(p)}</td>
                        <td class="px-4 py-3 whitespace-nowrap ${propColor}">${propCount} prop.</td>
                        <td class="px-4 py-3 whitespace-nowrap">
                            <div class="font-semibold ${p.score >= 70 ? 'text-emerald-400' : (p.score >= 50 ? 'text-amber-300' : 'text-slate-400')}">
                                ${p.score ? Number(p.score).toFixed(0) : '0'}/100
                            </div>
                            ${hasAi ? '<span class="text-[10px] text-purple-300">🤖 Gemini</span>' : ''}
                        </td>
                        <td class="px-4 py-3 whitespace-nowrap">${statusBadge}</td>
                        <td class="px-4 py-3 text-right whitespace-nowrap space-x-1">
                            <button onclick="openProjectModal('${pidAttr}')" title="Ver detalhes e análise" class="text-[11px] bg-slate-800 hover:bg-slate-700 text-slate-200 px-2 py-1 rounded border border-slate-700 transition">🔍</button>
                            <button onclick="analyzeProjectAI('${pidAttr}')" title="Analisar com Gemini agora" class="text-[11px] bg-purple-600/20 hover:bg-purple-600/40 text-purple-200 px-2 py-1 rounded border border-purple-500/30 transition">🤖 IA</button>
                            <button onclick="createProposalFromProject('${pidAttr}')" title="Gerar proposta com IA e mandar para Fila" class="text-[11px] bg-emerald-600/20 hover:bg-emerald-600/40 text-emerald-200 px-2 py-1 rounded border border-emerald-500/30 transition">✍️</button>
                            <a href="${p.url}" target="_blank" title="Abrir anúncio no 99Freelas" class="inline-block text-[11px] text-indigo-400 hover:text-indigo-300 px-1.5 py-1">↗</a>
                        </td>
                    </tr>
                `;
            }).join('');
        }

        function applyFeedFilters() {
            const q = (document.getElementById('feed-search-input')?.value || '').trim().toLowerCase();
            const sortBy = document.getElementById('feed-sort-select')?.value || 'recent';
            let filtered = [...allProjects];

            if (currentFeedFilter === 'approved') {
                filtered = filtered.filter(p => p.status === 'approved' || p.status === 'proposal_sent');
            } else if (currentFeedFilter === 'rejected') {
                filtered = filtered.filter(p => p.status === 'rejected');
            }

            if (feedChips.fresh) {
                const nowMs = Date.now();
                filtered = filtered.filter(p => {
                    const ts = Date.parse(p.published_at || p.first_seen_at || '');
                    return !isNaN(ts) && (nowMs - ts) <= 7200 * 1000;
                });
            }
            if (feedChips.lowcomp) {
                filtered = filtered.filter(p => Number(p.proposals_count || 0) <= 5);
            }
            if (feedChips.exclusive) {
                filtered = filtered.filter(p => !!p.is_exclusive);
            }
            if (feedChips.unproposed) {
                const pendingIds = new Set(pendingProposals.map(x => String(x.project_id)));
                filtered = filtered.filter(p => p.status !== 'proposal_sent' && !pendingIds.has(String(p.id)));
            }

            if (q) {
                filtered = filtered.filter(p => {
                    const hay = `${p.title || ''} ${p.description || ''} ${p.reasons || ''} ${p.client_name || ''} ${(p.matched_tags || []).join(' ')} ${(p.skills_required || []).join(' ')}`.toLowerCase();
                    return hay.includes(q);
                });
            }

            if (sortBy === 'score') {
                filtered.sort((a, b) => Number(b.score || 0) - Number(a.score || 0));
            } else if (sortBy === 'competition') {
                filtered.sort((a, b) => Number(a.proposals_count || 0) - Number(b.proposals_count || 0));
            } else if (sortBy === 'budget') {
                const bVal = p => Number(p.budget_max || p.budget_min || 0);
                filtered.sort((a, b) => bVal(b) - bVal(a));
            } else if (sortBy === 'recent') {
                const tVal = p => Date.parse(p.published_at || p.first_seen_at || '') || 0;
                filtered.sort((a, b) => tVal(b) - tVal(a));
            }

            renderProjectsTable(filtered);
        }

        function filterProjectsTable(type, btn) {
            currentFeedFilter = type;
            feedPage = 1;
            document.querySelectorAll('.feed-filter-btn').forEach(b => {
                b.className = "feed-filter-btn px-2.5 py-1 rounded-md text-xs text-slate-400 hover:text-white";
            });
            const targetBtn = btn || (typeof event !== 'undefined' ? event.target : null);
            if (targetBtn) {
                targetBtn.className = "feed-filter-btn px-2.5 py-1 rounded-md text-xs bg-slate-800 text-white font-medium";
            }
            applyFeedFilters();
        }

        function formatClientQualityBadge(p) {
            if (!p) return '';
            const cq = p.client_quality || {};
            const pub = Number(cq.projects_published ?? p.client_projects_published ?? 0);
            const awd = Number(cq.projects_awarded ?? p.client_projects_awarded ?? 0);
            const rate = Number(cq.hiring_rate ?? p.client_hiring_rate ?? (pub > 0 ? Math.round((awd / pub) * 100) : 0));
            const rating = cq.rating ?? p.client_rating;
            const lastSeen = String(cq.last_seen || p.client_last_seen || '').trim();
            let tier = cq.tier || '';
            let label = cq.label || '';

            if (!tier) {
                const onlineRecent = /agora|online|minuto|hoje|1\\s*hora|2\\s*hora|1h|2h/i.test(lastSeen);
                if (pub >= 3 && rate < 20) {
                    tier = 'risco';
                    label = `⚠️ Baixa contratação (${Math.round(rate)}%)`;
                } else if (pub >= 2 && awd === 0) {
                    tier = 'alerta';
                    label = `🟡 ${pub} pub. / 0 pagos`;
                } else if ((pub >= 3 && rate >= 50) || awd >= 3) {
                    tier = 'ouro';
                    label = `💎 Bom pagador (${Math.round(rate)}%)`;
                } else if (awd >= 1 && rate >= 20) {
                    tier = 'confiavel';
                    label = `✅ Contrata (${Math.round(rate)}%)`;
                } else if (onlineRecent) {
                    tier = 'ativo';
                    label = '🟢 Online recente';
                } else {
                    tier = 'novo';
                    label = '🆕 Cliente novo';
                }
            }

            const styles = {
                ouro: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35',
                confiavel: 'bg-teal-500/15 text-teal-300 border-teal-500/30',
                ativo: 'bg-sky-500/15 text-sky-300 border-sky-500/30',
                alerta: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
                risco: 'bg-rose-500/15 text-rose-300 border-rose-500/35',
                novo: 'bg-slate-800/80 text-slate-400 border-slate-700/70',
            };
            const cls = styles[tier] || styles.novo;
            const tipParts = [];
            if (pub > 0) tipParts.push(`${awd}/${pub} projetos pagos (${Math.round(rate)}%)`);
            if (rating) tipParts.push(`Avaliação ${Number(rating).toFixed(1)}/5`);
            if (lastSeen) tipParts.push(`Último acesso: ${lastSeen}`);
            const tip = tipParts.length ? ` title="${escapeHtml(tipParts.join(' • '))}"` : '';

            const extra = [];
            if (rating && Number(rating) > 0) {
                extra.push(`<span class="text-[10px] text-amber-300">⭐ ${Number(rating).toFixed(1)}</span>`);
            }
            if (lastSeen && tier !== 'ativo') {
                const isRec = /agora|online|minuto|hoje|1\\s*hora|2\\s*hora|1h|2h/i.test(lastSeen);
                if (isRec) {
                    extra.push(`<span class="text-[10px] text-emerald-300" title="Último acesso do cliente">🟢 ${escapeHtml(lastSeen)}</span>`);
                }
            }
            return `<span class="${cls} border text-[10px] px-1.5 py-0.2 rounded font-medium"${tip}>${escapeHtml(label)}</span>${extra.length ? ' ' + extra.join(' ') : ''}`;
        }

        function openProjectModal(projectId) {
            const p = allProjects.find(item => String(item.id) === String(projectId));
            if (!p) return;
            currentDetailProjectId = String(p.id);

            document.getElementById('detail-proj-title').textContent = p.title || 'Projeto 99Freelas';
            const cqSummary = (p.client_quality && p.client_quality.summary) ? ` • ${p.client_quality.summary}` : '';
            document.getElementById('detail-proj-meta').textContent = `Cliente: ${p.client_name || 'Cliente'}${cqSummary} • Concorrência: ${p.proposals_count || 0} propostas • Orçamento: ${formatBudget(p)}`;
            document.getElementById('detail-proj-score').textContent = `Score ${p.score ? Number(p.score).toFixed(0) : '0'}/100`;
            document.getElementById('detail-proj-link').href = p.url || '#';
            document.getElementById('detail-proj-desc').textContent = p.description || 'Descrição completa indisponível (clique em Abrir no 99Freelas ou faça uma nova busca).';

            const stEl = document.getElementById('detail-proj-status');
            if (p.status === 'approved' || p.status === 'proposal_sent') {
                stEl.className = 'text-[10px] px-2 py-0.5 rounded-full font-semibold bg-emerald-500/15 text-emerald-300 border border-emerald-500/30';
                stEl.textContent = p.status === 'proposal_sent' ? 'Proposta Enviada' : 'Aprovado';
            } else {
                stEl.className = 'text-[10px] px-2 py-0.5 rounded-full font-semibold bg-rose-500/15 text-rose-300 border border-rose-500/30';
                stEl.textContent = 'Descartado';
            }

            const tagsEl = document.getElementById('detail-proj-tags');
            tagsEl.innerHTML = (p.matched_tags || []).length
                ? (p.matched_tags || []).map(t => `<span class="bg-emerald-500/10 text-emerald-300 border border-emerald-500/20 text-[11px] px-2 py-0.5 rounded-full">🎯 ${escapeHtml(t)}</span>`).join('')
                : '<span class="text-[11px] text-slate-500">Nenhuma tag sniper detectada automaticamente.</span>';

            const reasonsEl = document.getElementById('detail-proj-reasons');
            const reasonItems = (p.reasons || '').split(';').map(s => s.trim()).filter(Boolean);
            const warnItems = (p.warnings || []).filter(Boolean);
            reasonsEl.innerHTML = [
                ...reasonItems.map(r => `<div>• ${escapeHtml(r)}</div>`),
                ...warnItems.map(w => `<div class="text-amber-300">⚠️ ${escapeHtml(w)}</div>`),
            ].join('') || '<div class="text-slate-500">Sem observações registradas.</div>';

            const aiBox = document.getElementById('detail-proj-ai-box');
            if (p.ai_analysis && typeof p.ai_analysis === 'object') {
                aiBox.classList.remove('hidden');
                document.getElementById('detail-proj-ai-score').textContent = `Score IA: ${p.ai_analysis.score ?? '-'}/100 • ${p.ai_analysis.accepted ? 'Recomenda' : 'Não recomenda'}`;
                document.getElementById('detail-proj-ai-reason').textContent = p.ai_analysis.reason || '';
                document.getElementById('detail-proj-ai-angle').textContent = p.ai_analysis.technical_angle ? `💡 Gancho técnico: ${p.ai_analysis.technical_angle}` : '';
                const risks = Array.isArray(p.ai_analysis.risks) ? p.ai_analysis.risks : [];
                document.getElementById('detail-proj-ai-risks').textContent = risks.length ? `⚠️ Riscos: ${risks.join(' | ')}` : '';
            } else {
                aiBox.classList.add('hidden');
            }

            document.getElementById('modal-project-detail').classList.remove('hidden');
        }

        function closeProjectModal() {
            document.getElementById('modal-project-detail').classList.add('hidden');
            currentDetailProjectId = null;
        }

        async function analyzeProjectAI(projectId) {
            showToast('🤖 Consultando Google Gemini para analisar este projeto...', 'info');
            try {
                const res = await fetch('/api/projects/analyze-ai', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({project_id: projectId})
                }).then(r => r.json());
                if (res.success && res.project) {
                    await fetchData();
                    openProjectModal(projectId);
                    if (res.ai_analysis) {
                        showToast(`🤖 Gemini analisou! Novo score: ${Number(res.project.score).toFixed(0)}/100`, 'success');
                    } else {
                        showToast(`⚠️ Gemini não retornou análise: ${res.ai_error || 'verifique a chave'}`, 'warning');
                    }
                } else {
                    showToast(res.error || 'Erro ao analisar projeto.', 'error');
                }
            } catch (e) {
                showToast('Erro de comunicação: ' + e.message, 'error');
            }
        }

        async function analyzeCurrentProjectAI() {
            if (!currentDetailProjectId) return;
            await analyzeProjectAI(currentDetailProjectId);
        }

        async function enrichCurrentProject() {
            if (!currentDetailProjectId) return;
            showToast('📄 Lendo página completa do projeto no 99Freelas...', 'info');
            try {
                const res = await fetch('/api/projects/enrich', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({project_id: currentDetailProjectId})
                }).then(r => r.json());
                if (res.success && res.project) {
                    await fetchData();
                    openProjectModal(currentDetailProjectId);
                    showToast('✅ Briefing completo e detalhes carregados!', 'success');
                } else {
                    showToast(res.error || 'Falha ao enriquecer projeto.', 'error');
                }
            } catch (e) {
                showToast('Erro: ' + e.message, 'error');
            }
        }

        async function fetchFreelancerProfile() {
            try {
                const prof = await fetch('/api/profile').then(r => r.json());
                const setVal = (id, v) => { const el = document.getElementById(id); if (el) el.value = v || ''; };
                setVal('prof-name', prof.name);
                setVal('prof-headline', prof.headline);
                setVal('prof-skills', prof.skills);
                setVal('prof-github', prof.github_url);
                setVal('prof-cases', prof.portfolio_cases);
                setVal('prof-bio', prof.bio);
                setVal('prof-differentials', prof.differentials);
                setVal('prof-tone', prof.tone_of_voice);
            } catch (e) {
                console.error("Erro ao carregar perfil:", e);
            }
        }

        async function saveFreelancerProfile() {
            const getVal = (id) => (document.getElementById(id)?.value || '').trim();
            try {
                const res = await fetch('/api/profile', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        name: getVal('prof-name'),
                        headline: getVal('prof-headline'),
                        skills: getVal('prof-skills'),
                        github_url: getVal('prof-github'),
                        portfolio_cases: getVal('prof-cases'),
                        bio: getVal('prof-bio'),
                        differentials: getVal('prof-differentials'),
                        tone_of_voice: getVal('prof-tone'),
                    })
                }).then(r => r.json());
                showToast(res.message || 'Perfil salvo!', res.success ? 'success' : 'error');
            } catch (e) {
                showToast('Erro ao salvar perfil: ' + e.message, 'error');
            }
        }

        async function createProposalFromProject(projectId) {
            showToast('✍️ Gerando proposta personalizada com Gemini IA...', 'info');
            try {
                const res = await fetch('/api/projects/create-proposal', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({project_id: projectId, style: 'equilibrada'})
                }).then(r => r.json());
                if (res.success) {
                    closeProjectModal();
                    await fetchData();
                    switchTab('tab-proposals');
                    switchProposalsSubTab('pending');
                    showToast(res.message || 'Proposta criada na Fila de Aprovação!', 'success');
                    if (res.proposal_id) {
                        openProposalModal(res.proposal_id);
                    }
                } else {
                    showToast(res.error || 'Erro ao gerar proposta.', 'error');
                }
            } catch (e) {
                showToast('Erro ao gerar proposta: ' + e.message, 'error');
            }
        }

        async function createProposalFromCurrentProject() {
            if (!currentDetailProjectId) return;
            await createProposalFromProject(currentDetailProjectId);
        }

        function renderKanban(columns) {
            renderColumn('col-todo', 'badge-todo', columns['a_fazer'] || [], 'todo');
            renderColumn('col-inprogress', 'badge-inprogress', columns['em_andamento'] || [], 'inprogress');
            renderColumn('col-review', 'badge-review', columns['revisao_homologacao'] || [], 'review');
            renderColumn('col-done', 'badge-done', columns['concluido'] || [], 'done');
        }

        function renderColumn(colId, badgeId, tasks, type) {
            const container = document.getElementById(colId);
            document.getElementById(badgeId).textContent = tasks.length;
            if (tasks.length === 0) {
                container.innerHTML = '<div class="text-[11px] text-slate-600 text-center py-4">Vazio</div>';
                return;
            }
            container.innerHTML = tasks.map(t => `
                <div class="bg-slate-800/60 border border-slate-700/50 p-2.5 rounded-lg text-xs space-y-1">
                    <div class="font-medium text-slate-200">${escapeHtml(t.title)}</div>
                    <div class="flex items-center justify-between text-[10px] text-slate-500 pt-1">
                        <span>#${t.id.slice(0,6)}</span>
                        <div class="space-x-1">
                            ${type !== 'todo' ? `<button onclick="moveTask('${t.id}', '${prevStatus(type)}')" class="hover:text-white">◀</button>` : ''}
                            ${type !== 'done' ? `<button onclick="moveTask('${t.id}', '${nextStatus(type)}')" class="hover:text-white">▶</button>` : ''}
                        </div>
                    </div>
                </div>
            `).join('');
        }

        function prevStatus(t) { return t === 'inprogress' ? 'a_fazer' : (t === 'review' ? 'em_andamento' : 'revisao_homologacao'); }
        function nextStatus(t) { return t === 'todo' ? 'em_andamento' : (t === 'inprogress' ? 'revisao_homologacao' : 'concluido'); }

        async function moveTask(id, st) {
            await fetch('/api/kanban/move', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({task_id: id, new_status: st})
            });
            fetchData();
        }

        async function promptNewTask() {
            const title = prompt("Título da Tarefa:");
            if (!title) return;
            await fetch('/api/kanban/task', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({title: title, description: "", project_id: "custom"})
            });
            fetchData();
        }

        // Monitor, Radar ao Vivo e Logs
        async function fetchMonitorState() {
            try {
                const st = await fetch('/api/monitor/status').then(r => r.json());
                const badge = document.getElementById('badge-monitor');
                const modeBadge = document.getElementById('badge-mode');
                const btn = document.getElementById('btn-toggle-monitor');
                const icon = document.getElementById('icon-monitor');
                const lbl = document.getElementById('label-monitor');
                const pulse = document.getElementById('radar-pulse');

                if (st.running) {
                    badge.className = "px-2 py-0.5 rounded-full text-[11px] font-medium bg-emerald-500/10 text-emerald-400 border border-emerald-500/20";
                    badge.textContent = "🟢 Monitor Ativo";
                    btn.className = "text-xs font-semibold px-3 py-1.5 rounded-lg border transition shadow-sm bg-amber-600 hover:bg-amber-500 text-white border-amber-500/30 flex items-center space-x-1.5";
                    icon.textContent = "⏸";
                    lbl.textContent = "Pausar Monitor";
                    if (pulse) pulse.className = "w-2 h-2 rounded-full bg-emerald-400 animate-pulse";
                } else {
                    badge.className = "px-2 py-0.5 rounded-full text-[11px] font-medium bg-slate-800 text-slate-400 border border-slate-700";
                    badge.textContent = "⏸️ Monitor Pausado";
                    btn.className = "text-xs font-semibold px-3 py-1.5 rounded-lg border transition shadow-sm bg-emerald-600 hover:bg-emerald-500 text-white border-emerald-500/30 flex items-center space-x-1.5";
                    icon.textContent = "▶";
                    lbl.textContent = "Ligar Monitor";
                    if (pulse) pulse.className = "w-2 h-2 rounded-full bg-slate-600";
                }

                if (modeBadge) {
                    window._currentDryRun = !!st.proposal_dry_run;
                    if (st.proposal_dry_run) {
                        modeBadge.className = "px-2 py-0.5 rounded-full text-[11px] font-medium bg-amber-500/10 hover:bg-amber-500/20 text-amber-300 border border-amber-500/20 transition cursor-pointer";
                        modeBadge.textContent = "🧪 DRY-RUN";
                    } else {
                        modeBadge.className = "px-2 py-0.5 rounded-full text-[11px] font-medium bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-300 border border-emerald-500/30 font-semibold transition cursor-pointer";
                        modeBadge.textContent = "🚀 LIVE";
                    }
                }

                // Atualiza Barra Radar ao Vivo (Card 8.2)
                const lastScanEl = document.getElementById('radar-last-scan');
                const countdownEl = document.getElementById('radar-countdown');
                const summaryEl = document.getElementById('radar-summary-line');
                const chipsEl = document.getElementById('radar-active-chips');

                if (lastScanEl) lastScanEl.textContent = `Última varredura: ${st.last_scan || 'aguardando...'} (Ciclos: ${st.cycles_completed || 0})`;
                if (countdownEl) {
                    countdownEl.textContent = st.scan_in_progress
                        ? 'Varrendo...'
                        : (st.running ? `Próxima em ${st.next_scan_in_seconds ?? st.interval_seconds ?? 60}s` : 'Pausado');
                }

                const s = st.last_scan_summary || {};
                if (summaryEl) {
                    if (s.urls_scanned) {
                        summaryEl.textContent = `Último ciclo (${s.cycle_label || 'Auto'}): ${s.urls_scanned} fontes varridas • ${s.total_found || 0} projetos encontrados • ${s.new_found || 0} novos (${s.approved_count || 0} aprovados, ${s.rejected_count || 0} descartados).`;
                    } else {
                        summaryEl.textContent = 'Pronto para varrer o 99Freelas. Clique em ⚡ Buscar Agora para rodar um scan imediato.';
                    }
                }

                const cfg = st.search_config || {};
                if (chipsEl) {
                    const chips = [];
                    (cfg.categories || []).forEach(c => chips.push(`<span class="bg-indigo-500/15 text-indigo-300 border border-indigo-500/30 px-2 py-0.5 rounded-full">📁 ${escapeHtml(c)}</span>`));
                    (cfg.search_queries || []).forEach(q => chips.push(`<span class="bg-sky-500/15 text-sky-300 border border-sky-500/30 px-2 py-0.5 rounded-full">🔎 q=${escapeHtml(q)}</span>`));
                    chips.push(`<span class="bg-slate-800 text-slate-300 border border-slate-700 px-2 py-0.5 rounded-full">🕒 ${cfg.sort_order === 'relevancia' ? 'Relevância' : 'Mais Recentes'}</span>`);
                    chips.push(`<span class="bg-slate-800 text-slate-300 border border-slate-700 px-2 py-0.5 rounded-full">📄 ${cfg.pages_to_scan || 2} pág.</span>`);
                    chips.push(`<span class="bg-slate-800 text-slate-300 border border-slate-700 px-2 py-0.5 rounded-full">👥 ≤ ${cfg.max_proposals || 15} prop.</span>`);
                    chips.push(`<span class="bg-slate-800 text-slate-300 border border-slate-700 px-2 py-0.5 rounded-full">💰 ≥ R$ ${cfg.min_budget || 100}</span>`);
                    chipsEl.innerHTML = chips.join('');
                }

                // Logs
                const logsRes = await fetch('/api/monitor/logs').then(r => r.json());
                renderLogs(logsRes.logs || []);
            } catch (e) {
                console.error("Erro ao checar monitor:", e);
            }
        }

        async function triggerScanNow() {
            const btn1 = document.getElementById('btn-scan-now');
            const btn2 = document.getElementById('btn-scan-now-top');
            if (btn1) { btn1.disabled = true; btn1.innerHTML = '<span>⏳</span><span>Varrendo...</span>'; }
            if (btn2) { btn2.disabled = true; }
            showToast('⚡ Varrendo 99Freelas agora nas categorias e buscas configuradas...', 'info');
            try {
                const res = await fetch('/api/monitor/scan-now', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}' }).then(r => r.json());
                await fetchMonitorState();
                await fetchData();
                showToast(res.message || 'Varredura concluída!', res.success ? 'success' : 'warning');
            } catch (e) {
                showToast('Erro ao executar varredura: ' + e.message, 'error');
            } finally {
                if (btn1) { btn1.disabled = false; btn1.innerHTML = '<span>⚡</span><span>Buscar Agora</span>'; }
                if (btn2) { btn2.disabled = false; }
            }
        }

        async function reEvaluateFeed() {
            const btn = document.getElementById('btn-reeval-feed');
            if (btn) { btn.disabled = true; btn.textContent = '⏳ Reavaliando...'; }
            showToast('🔄 Reavaliando todos os projetos do feed com os filtros atuais...', 'info');
            try {
                const res = await fetch('/api/projects/re-evaluate', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({use_ai: false})
                }).then(r => r.json());
                await fetchData();
                await fetchMonitorState();
                showToast(res.message || 'Feed reavaliado!', res.success ? 'success' : 'error');
            } catch (e) {
                showToast('Erro ao reavaliar feed: ' + e.message, 'error');
            } finally {
                if (btn) { btn.disabled = false; btn.textContent = '🔄 Reavaliar Feed'; }
            }
        }

        function renderLogs(logs) {
            if (logs.length === lastLogCount) return;
            lastLogCount = logs.length;
            const consoleEl = document.getElementById('terminal-console');

            if (logs.length === 0) {
                consoleEl.innerHTML = '<div class="text-slate-500">// Aguardando registros do monitor...</div>';
                return;
            }

            consoleEl.innerHTML = logs.map(line => {
                let colorClass = "text-slate-300";
                if (line.includes("APROVADO") || line.includes("SUCESSO") || line.includes("AUTENTICAÇÃO")) {
                    colorClass = "text-emerald-400 font-semibold";
                } else if (line.includes("Descartado")) {
                    colorClass = "text-slate-500";
                } else if (line.includes("⚠️")) {
                    colorClass = "text-amber-400";
                } else if (line.includes("❌")) {
                    colorClass = "text-rose-400";
                } else if (line.includes("📡") || line.includes("🔎")) {
                    colorClass = "text-sky-300";
                }
                return `<div class="${colorClass}">${escapeHtml(line)}</div>`;
            }).join('');

            if (document.getElementById('chk-autoscroll').checked) {
                consoleEl.scrollTop = consoleEl.scrollHeight;
            }
        }

        async function toggleMonitor() {
            const st = await fetch('/api/monitor/status').then(r => r.json());
            const endpoint = st.running ? '/api/monitor/stop' : '/api/monitor/start';
            await fetch(endpoint, { method: 'POST' });
            fetchMonitorState();
        }

        async function toggleSubmissionMode() {
            const currentlyDry = !!window._currentDryRun;
            const nextDry = !currentlyDry;
            const msg = nextDry
                ? "Mudar para modo DRY-RUN (apenas simulação, sem enviar propostas reais)?"
                : "Ativar modo LIVE (ENVIO REAL)? Quando você clicar em 'Aprovar & Enviar', a proposta será enviada DE VERDADE no 99Freelas!";
            if (!confirm(msg)) return;
            try {
                const res = await fetch('/api/monitor/mode', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({dry_run: nextDry})
                }).then(r => r.json());
                await fetchMonitorState();
                showToast(res.message || 'Modo atualizado!', nextDry ? 'warning' : 'success');
            } catch (e) {
                showToast('Erro ao alterar modo: ' + e.message, 'error');
            }
        }

        async function clearTerminalLogs() {
            await fetch('/api/monitor/clear-logs', { method: 'POST' });
            lastLogCount = 0;
            document.getElementById('terminal-console').innerHTML = '<div class="text-slate-500">// Histórico limpo.</div>';
        }

        function updateSessionBadge(st) {
            const badge = document.getElementById('badge-session');
            const alert = document.getElementById('session-alert-banner');
            const isAuth = !!(st && (st.authenticated || st.session_valid));
            if (isAuth) {
                badge.className = "px-2 py-0.5 rounded-full text-[11px] font-medium bg-emerald-500/10 text-emerald-400 border border-emerald-500/20";
                badge.textContent = "🔑 99F Conectado";
                if (alert) alert.classList.add('hidden');
            } else {
                badge.className = "px-2 py-0.5 rounded-full text-[11px] font-medium bg-amber-500/10 text-amber-400 border border-amber-500/20 cursor-pointer";
                badge.textContent = "⚠️ 99F Desconectado";
                if (alert) alert.classList.remove('hidden');
            }
        }

        let loginPollTimer = null;

        async function startBrowserLogin() {
            const statusBox = document.getElementById('login-status-box');
            const btn = document.getElementById('btn-start-login');
            if (statusBox) statusBox.textContent = "⏳ Iniciando navegador...";
            if (btn) btn.disabled = true;

            try {
                const res = await fetch('/api/auth/login', { method: 'POST' }).then(r => r.json());
                if (statusBox) statusBox.textContent = "🌐 " + (res.message || "Aguardando confirmação");

                if (loginPollTimer) clearInterval(loginPollTimer);
                loginPollTimer = setInterval(async () => {
                    try {
                        const st = await fetch('/api/auth/status').then(r => r.json());
                        if (statusBox && st.status_message) {
                            statusBox.textContent = "🌐 " + st.status_message;
                        }
                        if (st.authenticated || st.session_valid) {
                            clearInterval(loginPollTimer);
                            loginPollTimer = null;
                            if (statusBox) statusBox.textContent = "✅ Sessão conectada com sucesso!";
                            if (btn) btn.disabled = false;
                            updateSessionBadge(st);
                            setTimeout(() => {
                                closeLoginModal();
                                fetchData();
                            }, 1200);
                        } else if (!st.logging_in && !st.is_logging_in) {
                            clearInterval(loginPollTimer);
                            loginPollTimer = null;
                            if (btn) btn.disabled = false;
                        }
                    } catch (e) {
                        console.error(e);
                    }
                }, 2000);
            } catch (e) {
                if (statusBox) statusBox.textContent = "❌ " + e.message;
                if (btn) btn.disabled = false;
            }
        }

        async function confirmManualLogin() {
            const statusBox = document.getElementById('login-status-box');
            if (statusBox) statusBox.textContent = "⏳ Verificando credenciais...";
            try {
                const res = await fetch('/api/auth/confirm', { method: 'POST' }).then(r => r.json());
                if (statusBox) statusBox.textContent = "🌐 " + (res.message || "Verificando...");
                setTimeout(async () => {
                    const st = await fetch('/api/auth/status').then(r => r.json());
                    updateSessionBadge(st);
                    if (st.authenticated || st.session_valid) {
                        alert("🎉 Sessão do 99Freelas confirmada com sucesso!");
                        closeLoginModal();
                        fetchData();
                    }
                }, 1000);
            } catch (e) {
                if (statusBox) statusBox.textContent = "❌ " + e.message;
            }
        }

        // Modais e IA
        function openLoginModal() { document.getElementById('modal-login').classList.remove('hidden'); }
        function closeLoginModal() { document.getElementById('modal-login').classList.add('hidden'); }
        function openAIModal() {
            document.getElementById('modal-ai').classList.remove('hidden');
            fetchAIStatus();
        }
        function closeAIModal() { document.getElementById('modal-ai').classList.add('hidden'); }

        async function fetchAIStatus() {
            try {
                const st = await fetch('/api/ai/status').then(r => r.json());
                const badge = document.getElementById('badge-ai');
                const diagState = document.getElementById('ai-diag-state');
                const diagDetail = document.getElementById('ai-diag-detail');
                const modelSel = document.getElementById('ai-model-select');

                if (st.configured) {
                    if (badge) {
                        badge.className = st.last_error
                            ? "px-2 py-0.5 rounded-full text-[11px] font-medium bg-amber-500/15 hover:bg-amber-500/25 text-amber-300 border border-amber-500/30 transition cursor-pointer"
                            : "px-2 py-0.5 rounded-full text-[11px] font-medium bg-purple-500/15 hover:bg-purple-500/25 text-purple-300 border border-purple-500/30 transition cursor-pointer";
                        badge.textContent = st.last_error ? `⚠️ Gemini (${st.model})` : `✨ Gemini (${st.model})`;
                    }
                    if (diagState) diagState.textContent = st.last_error ? 'Configurado (com alerta)' : 'Conectado / Chave Ativa';
                    if (diagDetail) {
                        const src = st.source === 'env' ? 'variável de ambiente (Render/.env)' : 'arquivo local';
                        diagDetail.textContent = st.last_error
                            ? `Modelo: ${st.model} • Origem: ${src} • Último erro: ${st.last_error}`
                            : `Modelo: ${st.model} • Origem: ${src}`;
                    }
                } else {
                    if (badge) {
                        badge.className = "px-2 py-0.5 rounded-full text-[11px] font-medium bg-slate-800 hover:bg-slate-700 text-slate-400 border border-slate-700 transition cursor-pointer";
                        badge.textContent = "✨ Gemini Off";
                    }
                    if (diagState) diagState.textContent = 'Não configurado';
                    if (diagDetail) diagDetail.textContent = 'Defina GEMINI_API_KEY no Render/.env ou informe uma chave abaixo.';
                }
                if (modelSel && st.model) {
                    const opt = Array.from(modelSel.options).find(o => o.value === st.model);
                    if (opt) modelSel.value = st.model;
                }
            } catch (e) {
                console.error("Erro ao consultar status Gemini:", e);
            }
        }

        async function testCurrentAIConnection() {
            const btn = document.getElementById('btn-test-current-ai');
            if (btn) { btn.disabled = true; btn.textContent = '⏳ Testando Google Gemini...'; }
            try {
                const res = await fetch('/api/ai/test', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}' }).then(r => r.json());
                await fetchAIStatus();
                if (res.ok) {
                    showToast(`✅ Gemini respondeu OK em ${res.latency_ms}ms (${res.model})!`, 'success');
                } else {
                    showToast(`❌ Falha no Gemini: ${res.error}`, 'error');
                }
            } catch (e) {
                showToast('Erro ao testar Gemini: ' + e.message, 'error');
            } finally {
                if (btn) { btn.disabled = false; btn.textContent = '🧪 Testar Chave Gemini Atual (Render / .env)'; }
            }
        }

        async function saveSessionCookies() {
            const raw = document.getElementById('cookies-input').value.trim();
            if (!raw) return;
            const res = await fetch('/api/auth/cookies', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({cookies: raw})
            }).then(r => r.json());
            if (res.success) {
                alert("✅ Cookies salvos com sucesso!");
                closeLoginModal();
                fetchData();
            } else {
                alert("Erro: " + res.error);
            }
        }

        async function saveAIConfig() {
            const key = document.getElementById('ai-key-input').value.trim();
            const model = document.getElementById('ai-model-select').value;
            if (!key) return alert("Informe a chave da API Gemini!");
            const res = await fetch('/api/ai/config', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({api_key: key, model: model})
            }).then(r => r.json());
            if (res.success) {
                alert("🎉 " + res.message);
                closeAIModal();
            } else {
                alert("Erro: " + res.error);
            }
        }

        function fillChatMessage(t) { document.getElementById('ai-chat-input').value = t; }

        async function sendTestChatMessage() {
            const text = document.getElementById('ai-chat-input').value.trim();
            if (!text) return;
            const btn = document.getElementById('btn-send-test-chat');
            const box = document.getElementById('ai-chat-response-box');
            const resp = document.getElementById('ai-chat-response-text');
            btn.disabled = true;
            btn.textContent = "Pensando...";
            try {
                const res = await fetch('/api/ai/test-chat', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({message: text})
                }).then(r => r.json());
                box.classList.remove('hidden');
                resp.textContent = res.reply;
            } finally {
                btn.disabled = false;
                btn.textContent = "✨ Gerar Resposta Consultiva com IA";
            }
        }

        function applySearchPreset(preset) {
            const presets = {
                python: {
                    search_queries: 'python, automacao, script, api',
                    categories: 'web-mobile-e-software',
                    target_keywords: 'python, automacao, fastapi, api, script, backend, bot, scraping, dados, pandas',
                    max_proposals: 15,
                    min_budget: 120,
                    label: '🐍 Python & Automação',
                },
                bots_ia: {
                    search_queries: 'bot, whatsapp, telegram, ia, n8n, chatbot',
                    categories: 'web-mobile-e-software',
                    target_keywords: 'bot, chatbot, whatsapp, telegram, ia, llm, openai, gemini, n8n, automacao, agente',
                    max_proposals: 15,
                    min_budget: 150,
                    label: '🤖 Bots, WhatsApp & IA',
                },
                scraping: {
                    search_queries: 'scraping, crawler, playwright, planilha, integracao',
                    categories: 'web-mobile-e-software, administracao-e-contabilidade',
                    target_keywords: 'scraping, scraper, crawler, playwright, selenium, api, webhook, excel, pandas, extrair dados',
                    max_proposals: 15,
                    min_budget: 120,
                    label: '🕷️ Scraping, APIs & Dados',
                },
                quickwins: {
                    search_queries: 'ajuste, python, script, api, automacao',
                    categories: 'web-mobile-e-software',
                    target_keywords: 'python, script, automacao, ajuste, urgente, rapido, api, bot, correcao',
                    max_proposals: 8,
                    min_budget: 100,
                    label: '⚡ Quick Wins (≤8 prop.)',
                },
            };
            const p = presets[preset];
            if (!p) return;
            const setVal = (id, v) => { const el = document.getElementById(id); if (el) el.value = v; };
            setVal('filter-search-queries', p.search_queries);
            setVal('filter-categories', p.categories);
            setVal('filter-target-keywords', p.target_keywords);
            setVal('filter-max-proposals', p.max_proposals);
            setVal('filter-min-budget', p.min_budget);
            showToast(`⚡ Preset "${p.label}" preenchido! Clique em "Salvar Filtros" ou "Salvar & Reavaliar Feed" para aplicar.`, 'info');
        }

        function toggleCategoryPreset(slug) {
            const el = document.getElementById('filter-categories');
            if (!el) return;
            const current = el.value.split(',').map(s => s.trim()).filter(Boolean);
            const idx = current.indexOf(slug);
            if (idx >= 0) {
                current.splice(idx, 1);
            } else {
                current.push(slug);
            }
            el.value = current.join(', ');
        }

        async function fetchSearchConfig() {
            try {
                const cfg = await fetch('/api/search/config').then(r => r.json());
                const targetEl = document.getElementById('filter-target-keywords');
                const blackEl = document.getElementById('filter-blacklist-keywords');
                const catEl = document.getElementById('filter-categories');
                const queryEl = document.getElementById('filter-search-queries');
                const sortEl = document.getElementById('filter-sort-order');
                const pagesEl = document.getElementById('filter-pages-to-scan');
                const maxEl = document.getElementById('filter-max-proposals');
                const minEl = document.getElementById('filter-min-budget');
                const connEl = document.getElementById('filter-max-connections');
                const autoEnEl = document.getElementById('filter-auto-submit-enabled');
                const autoScEl = document.getElementById('filter-auto-submit-min-score');

                if (targetEl) targetEl.value = (cfg.target_keywords || []).join(', ');
                if (blackEl) blackEl.value = (cfg.blacklist_keywords || []).join(', ');
                if (catEl) catEl.value = (cfg.categories || []).join(', ');
                if (queryEl) queryEl.value = (cfg.search_queries || []).join(', ');
                if (sortEl) sortEl.value = cfg.sort_order || 'mais-recentes';
                if (pagesEl) pagesEl.value = cfg.pages_to_scan || 2;
                if (maxEl) maxEl.value = cfg.max_proposals || 15;
                if (minEl) minEl.value = cfg.min_budget || 100;
                if (connEl) connEl.value = cfg.max_connections_per_day || 3;
                if (autoEnEl) autoEnEl.checked = !!cfg.auto_submit_enabled;
                if (autoScEl) autoScEl.value = cfg.auto_submit_min_score ?? 90;
                const fuEl = document.getElementById('filter-followup-hours');
                if (fuEl) fuEl.value = cfg.followup_hours || 24;
                highlightPricingStrategy(cfg.pricing_strategy || 'conquista');
            } catch (e) {
                console.error("Erro ao carregar filtros:", e);
            }
        }

        async function saveSearchConfig(alsoReEvaluate = false) {
            const targets = document.getElementById('filter-target-keywords').value;
            const blacklist = document.getElementById('filter-blacklist-keywords').value;
            const categories = document.getElementById('filter-categories').value;
            const searchQueries = document.getElementById('filter-search-queries')?.value || '';
            const sortOrder = document.getElementById('filter-sort-order')?.value || 'mais-recentes';
            const pagesToScan = document.getElementById('filter-pages-to-scan')?.value || 2;
            const maxProps = document.getElementById('filter-max-proposals').value;
            const minBudget = document.getElementById('filter-min-budget').value;
            const maxConn = document.getElementById('filter-max-connections')?.value || 3;
            const autoEnabled = !!document.getElementById('filter-auto-submit-enabled')?.checked;
            const autoMinScore = document.getElementById('filter-auto-submit-min-score')?.value || 90;

            try {
                const res = await fetch('/api/search/config', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        target_keywords: targets,
                        blacklist_keywords: blacklist,
                        categories: categories,
                        search_queries: searchQueries,
                        sort_order: sortOrder,
                        pages_to_scan: pagesToScan,
                        max_proposals: maxProps,
                        min_budget: minBudget,
                        max_connections_per_day: maxConn,
                        auto_submit_enabled: autoEnabled,
                        auto_submit_min_score: autoMinScore,
                        pricing_strategy: window._activePricingStrategy || 'conquista',
                        followup_hours: document.getElementById('filter-followup-hours')?.value || 24
                    })
                }).then(r => r.json());

                if (res.success) {
                    showToast("🎉 " + res.message, 'success');
                    await fetchMonitorState();
                    if (alsoReEvaluate) {
                        await reEvaluateFeed();
                    }
                } else {
                    showToast("Erro: " + res.error, 'error');
                }
            } catch (e) {
                showToast("Erro ao salvar filtros: " + e.message, 'error');
            }
        }

        // --- Fase 12: Radar de Follow-up, Assistente de Fechamento, Estratégia & Analytics ---

        function toggleFollowupRadar() {
            const p = document.getElementById('followup-radar-panel');
            if (!p) return;
            p.classList.toggle('hidden');
            if (!p.classList.contains('hidden')) fetchFollowups();
        }

        async function fetchFollowups() {
            try {
                const res = await fetch('/api/followups').then(r => r.json());
                const items = Array.isArray(res.items) ? res.items : [];
                const badge = document.getElementById('followup-radar-badge');
                if (badge) badge.textContent = items.length;
                const sub = document.getElementById('followup-radar-subtitle');
                if (sub) sub.textContent = `Reative clientes que pararam de responder há ≥ ${res.followup_hours || 24}h com mensagens curtas e humanas (anti-spam ativo).`;
                const list = document.getElementById('followup-radar-list');
                if (!list) return;
                if (items.length === 0) {
                    list.innerHTML = '<div class="text-xs text-slate-500 text-center py-4">Tudo em dia! Nenhuma conversa parada precisando de follow-up agora.</div>';
                    return;
                }
                list.innerHTML = items.map(it => {
                    const cid = escapeHtml(String(it.conversation_id));
                    return `
                        <div class="bg-slate-950/80 border border-slate-800 rounded-xl p-3 space-y-2">
                            <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                                <div class="min-w-0">
                                    <div class="flex items-center gap-2 flex-wrap">
                                        <span class="text-[10px] px-1.5 py-0.5 rounded font-semibold ${it.priority === 'alta' ? 'bg-amber-500/20 text-amber-300 border border-amber-500/30' : 'bg-slate-800 text-slate-300'}">${it.priority === 'alta' ? '🔥' : '🕒'} ${it.hours_silent}h sem resposta</span>
                                        <strong class="text-xs text-slate-100">${escapeHtml(it.sender_name)}</strong>
                                        <span class="text-[11px] text-sky-400 truncate">${escapeHtml(it.project_title)}</span>
                                    </div>
                                    <div class="text-[11px] text-slate-500 truncate mt-0.5">Última: ${escapeHtml(it.last_text || '-')}</div>
                                </div>
                                <div class="flex items-center gap-1.5 shrink-0">
                                    <button onclick="generateFollowupUI('${cid}')" class="text-[11px] bg-purple-600/20 hover:bg-purple-600/35 text-purple-200 border border-purple-500/30 px-2.5 py-1 rounded-lg transition">✨ Gerar IA</button>
                                    <button onclick="sendFollowupUI('${cid}')" class="text-[11px] bg-emerald-600 hover:bg-emerald-500 text-white font-semibold px-2.5 py-1 rounded-lg transition">📤 Enviar</button>
                                    <button onclick="dismissFollowupUI('${cid}')" title="Ignorar por enquanto" class="text-[11px] bg-slate-800 hover:bg-rose-500/20 text-slate-400 hover:text-rose-300 px-2 py-1 rounded-lg transition">🔕</button>
                                </div>
                            </div>
                            <textarea id="fu-text-${cid}" rows="2" placeholder="Clique em ✨ Gerar IA ou escreva seu follow-up curto aqui..."
                                class="w-full bg-slate-900 border border-slate-800 rounded-lg px-2.5 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-amber-500">${escapeHtml(it.followup_draft || '')}</textarea>
                        </div>
                    `;
                }).join('');
            } catch (e) {
                console.error("Erro ao buscar follow-ups:", e);
            }
        }

        async function generateFollowupUI(convId) {
            showToast('✨ Gerando follow-up humano com Gemini...', 'info');
            try {
                const res = await fetch('/api/followups/generate', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({ conversation_id: convId })
                }).then(r => r.json());
                if (res.success) {
                    const ta = document.getElementById('fu-text-' + convId);
                    if (ta) ta.value = res.text || '';
                    showToast(res.used_gemini ? '✨ Follow-up gerado com Gemini!' : '✨ Follow-up curto preparado!', 'success');
                } else {
                    showToast(res.error || 'Erro ao gerar follow-up.', 'error');
                }
            } catch (e) {
                showToast('Erro: ' + e.message, 'error');
            }
        }

        async function sendFollowupUI(convId) {
            const ta = document.getElementById('fu-text-' + convId);
            const text = (ta?.value || '').trim();
            if (!confirm("Enviar este follow-up agora no chat do 99Freelas?")) return;
            try {
                const res = await fetch('/api/followups/send', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({ conversation_id: convId, text: text })
                }).then(r => r.json());
                showToast(res.message || 'Follow-up enviado!', res.success ? 'success' : 'error');
                if (res.success) {
                    await fetchFollowups();
                    await fetchRealConversations();
                }
            } catch (e) {
                showToast('Erro ao enviar follow-up: ' + e.message, 'error');
            }
        }

        async function dismissFollowupUI(convId) {
            try {
                await fetch('/api/followups/dismiss', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({ conversation_id: convId })
                });
                showToast('🔕 Follow-up dispensado.', 'info');
                await fetchFollowups();
            } catch (e) {
                showToast('Erro: ' + e.message, 'error');
            }
        }

        async function triggerClosingHelper(mode) {
            if (!activeConversationId) return;
            let extraDetail = '';
            let extraPrice = null;
            let extraDays = null;
            if (mode === 'extra_scope') {
                extraDetail = prompt("Qual funcionalidade extra o cliente pediu? (deixe em branco para usar a última mensagem do chat)") || '';
                const rawVal = prompt("Qual valor adicional sugerir em R$? (opcional, ex: 120)") || '';
                if (rawVal.trim()) {
                    const parsedVal = parseFloat(rawVal.replace(',', '.'));
                    if (!isNaN(parsedVal) && parsedVal > 0) extraPrice = parsedVal;
                }
            }
            const label = mode === 'mini_scope' ? '📋 Montando Mini-Escopo de fechamento...' : '🛡️ Preparando resposta No-Free-Work com aditivo...';
            showToast(label, 'info');
            try {
                const res = await fetch('/api/chat/closing-helper', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        conversation_id: activeConversationId,
                        mode: mode,
                        extra_detail: extraDetail,
                        extra_price: extraPrice,
                        extra_days: extraDays,
                    })
                }).then(r => r.json());
                if (res.success && res.reply) {
                    const inp = document.getElementById('chat-composer-input');
                    if (inp) {
                        inp.value = res.reply;
                        inp.focus();
                        chatDrafts[activeConversationId] = res.reply;
                    }
                    showToast(res.used_gemini ? '✨ Texto pronto no campo de resposta (Gemini)!' : '✨ Texto pronto no campo de resposta!', 'success');
                } else {
                    showToast(res.error || 'Não foi possível gerar sugestão.', 'error');
                }
            } catch (e) {
                showToast('Erro: ' + e.message, 'error');
            }
        }

        function highlightPricingStrategy(strategy) {
            const cur = strategy || 'conquista';
            document.querySelectorAll('.pricing-strat-btn').forEach(btn => {
                btn.className = "pricing-strat-btn text-left p-3 rounded-xl border border-slate-800 bg-slate-950/70 hover:border-slate-600 transition space-y-1";
            });
            const active = document.getElementById('strat-btn-' + cur);
            if (active) {
                active.className = "pricing-strat-btn text-left p-3 rounded-xl border-2 border-emerald-500/80 bg-emerald-950/30 transition space-y-1 shadow";
            }
            window._activePricingStrategy = cur;
        }

        async function setPricingStrategy(strategy) {
            try {
                const res = await fetch('/api/pricing/strategy', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({ strategy: strategy })
                }).then(r => r.json());
                if (res.success) {
                    highlightPricingStrategy(res.pricing_strategy);
                    showToast('💰 ' + res.message, 'success');
                } else {
                    showToast(res.error || 'Erro ao alterar estratégia.', 'error');
                }
            } catch (e) {
                showToast('Erro: ' + e.message, 'error');
            }
        }

        function renderBreakdownRows(containerId, rows) {
            const el = document.getElementById(containerId);
            if (!el) return;
            if (!rows || rows.length === 0) {
                el.innerHTML = '<div class="text-slate-500 py-2">Sem dados suficientes ainda.</div>';
                return;
            }
            el.innerHTML = rows.map(r => `
                <div class="bg-slate-950/70 border border-slate-800/80 rounded-lg px-3 py-2 flex items-center justify-between gap-2">
                    <div class="min-w-0">
                        <div class="font-medium text-slate-200 truncate">${escapeHtml(r.label)}</div>
                        <div class="text-[10px] text-slate-500">${r.sent} enviada(s) • ${r.replied} resposta(s) • médio R$ ${Number(r.avg_price || 0).toFixed(0)}</div>
                    </div>
                    <div class="text-right shrink-0">
                        <div class="font-bold ${r.reply_rate >= 25 ? 'text-emerald-400' : (r.reply_rate > 0 ? 'text-sky-300' : 'text-slate-400')}">${Number(r.reply_rate || 0).toFixed(1)}%</div>
                        <div class="text-[10px] text-slate-500">resp.</div>
                    </div>
                </div>
            `).join('');
        }

        async function fetchConversionAnalytics() {
            try {
                const rep = await fetch('/api/analytics/conversion').then(r => r.json());
                const f = rep.funnel || {};
                const b = rep.breakdowns || {};
                const setTxt = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = v; };
                setTxt('an-sent', f.proposals_sent ?? 0);
                setTxt('an-avg-ticket', `Ticket médio: R$ ${Number(f.avg_ticket_sent || 0).toFixed(0)}`);
                setTxt('an-replied', f.proposals_replied ?? 0);
                setTxt('an-reply-rate', `Taxa de resposta: ${Number(f.reply_rate || 0).toFixed(1)}%`);
                setTxt('an-accepted', f.proposals_accepted ?? 0);
                setTxt('an-win-rate', `Taxa de fechamento: ${Number(f.win_rate || 0).toFixed(1)}%`);
                setTxt('an-revenue', 'R$ ' + Number(f.total_revenue || 0).toLocaleString('pt-BR', {minimumFractionDigits: 2}));
                setTxt('an-approval-rate', `Aprovação Sniper: ${Number(f.approval_rate || 0).toFixed(1)}% (${f.projects_seen || 0} vistos)`);

                const diagBox = document.getElementById('an-diagnosis-box');
                if (diagBox && Array.isArray(rep.insights)) {
                    diagBox.textContent = rep.insights.map(i => '- ' + i).join('\\n');
                }
                renderBreakdownRows('an-table-comp', b.by_competition);
                renderBreakdownRows('an-table-style', b.by_style);
                renderBreakdownRows('an-table-price', b.by_price_tier);
                renderBreakdownRows('an-table-tags', [...(b.by_tag || []).slice(0, 4), ...(b.by_hour || []).slice(0, 2)]);
            } catch (e) {
                console.error("Erro ao carregar analytics:", e);
            }
        }

        async function runConversionDiagnosis() {
            const btn = document.getElementById('btn-analytics-diagnose');
            if (btn) { btn.disabled = true; btn.textContent = '⏳ Analisando...'; }
            try {
                const res = await fetch('/api/analytics/diagnose', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}' }).then(r => r.json());
                const diagBox = document.getElementById('an-diagnosis-box');
                const badge = document.getElementById('an-diag-badge');
                if (diagBox && res.diagnosis) diagBox.textContent = res.diagnosis;
                if (badge) badge.textContent = res.used_gemini ? '🤖 Diagnóstico Gemini IA' : '📊 Análise Estatística';
                showToast('🤖 Diagnóstico de conversão atualizado!', 'success');
            } catch (e) {
                showToast('Erro ao gerar diagnóstico: ' + e.message, 'error');
            } finally {
                if (btn) { btn.disabled = false; btn.textContent = '🤖 Gerar Diagnóstico IA'; }
            }
        }

        // WhatsApp Modal & Config (Card 6.4 & 6.6)
        function openWhatsAppModal() {
            document.getElementById('modal-whatsapp').classList.remove('hidden');
            fetchWhatsAppConfig();
        }

        function closeWhatsAppModal() {
            document.getElementById('modal-whatsapp').classList.add('hidden');
        }

        async function fetchWhatsAppConfig() {
            try {
                const cfg = await fetch('/api/whatsapp/config').then(r => r.json());
                const toggle = document.getElementById('whatsapp-enabled-toggle');
                const url = document.getElementById('whatsapp-api-url');
                const key = document.getElementById('whatsapp-api-key');
                const inst = document.getElementById('whatsapp-instance');
                const phone = document.getElementById('whatsapp-phone');
                const badge = document.getElementById('badge-whatsapp');

                if (toggle) toggle.checked = !!cfg.enabled;
                if (url) url.value = cfg.api_url || '';
                if (key) key.value = cfg.api_key || '';
                if (inst) inst.value = cfg.instance || '';
                if (phone) phone.value = cfg.phone || '';

                if (badge) {
                    if (cfg.enabled) {
                        badge.className = "px-2 py-0.5 rounded-full text-[11px] font-medium bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-300 border border-emerald-500/20 transition cursor-pointer";
                        badge.textContent = "📱 WhatsApp Ativo";
                    } else {
                        badge.className = "px-2 py-0.5 rounded-full text-[11px] font-medium bg-slate-800 hover:bg-slate-700 text-slate-400 border border-slate-700 transition cursor-pointer";
                        badge.textContent = "📱 WhatsApp";
                    }
                }
            } catch (e) {
                console.error("Erro ao carregar config WhatsApp:", e);
            }
        }

        async function saveWhatsAppConfig() {
            const enabled = document.getElementById('whatsapp-enabled-toggle').checked;
            const apiUrl = document.getElementById('whatsapp-api-url').value.trim();
            const apiKey = document.getElementById('whatsapp-api-key').value.trim();
            const instance = document.getElementById('whatsapp-instance').value.trim();
            const phone = document.getElementById('whatsapp-phone').value.trim();

            try {
                const res = await fetch('/api/whatsapp/config', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        enabled: enabled,
                        api_url: apiUrl,
                        api_key: apiKey,
                        instance: instance,
                        phone: phone
                    })
                }).then(r => r.json());

                if (res.success) {
                    alert("🎉 Configurações do WhatsApp salvas com sucesso!");
                    fetchWhatsAppConfig();
                } else {
                    alert("Erro ao salvar: " + res.error);
                }
            } catch (e) {
                alert("Erro ao comunicar com o servidor: " + e.message);
            }
        }

        async function testWhatsAppMessage() {
            const phone = document.getElementById('whatsapp-phone').value.trim();
            try {
                const res = await fetch('/api/whatsapp/test', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        phone: phone,
                        message: "🧪 Teste de Conectividade do Bot 99Freelas!\\nSeu WhatsApp Copilot está pronto para receber alertas e despachar propostas."
                    })
                }).then(r => r.json());

                alert(res.success ? "✅ " + res.message : "⚠️ " + res.message);
            } catch (e) {
                alert("Erro ao disparar teste: " + e.message);
            }
        }

        async function triggerHourlyReport() {
            try {
                const res = await fetch('/api/whatsapp/send-report', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({})
                }).then(r => r.json());

                alert(res.success ? "✅ " + res.message : "⚠️ " + res.message);
            } catch (e) {
                alert("Erro ao disparar relatório: " + e.message);
            }
        }

        function escapeHtml(s) {
            return (s || '').replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
        }

        // Telegram Modal & Config (Fase 9 - Card 9.2)
        function openTelegramModal() {
            document.getElementById('modal-telegram').classList.remove('hidden');
            fetchTelegramConfig();
        }
        function closeTelegramModal() {
            document.getElementById('modal-telegram').classList.add('hidden');
        }

        async function fetchTelegramConfig() {
            try {
                const cfg = await fetch('/api/telegram/config').then(r => r.json());
                const badge = document.getElementById('badge-telegram');
                const en = document.getElementById('tg-enabled');
                const np = document.getElementById('tg-notify-proposals');
                const ns = document.getElementById('tg-notify-scans');
                const nh = document.getElementById('tg-notify-hourly');
                const cid = document.getElementById('tg-chat-id');
                const tok = document.getElementById('tg-bot-token');

                if (en) en.checked = !!cfg.enabled;
                if (np) np.checked = cfg.notify_proposals !== false;
                if (ns) ns.checked = cfg.notify_scans !== false;
                if (nh) nh.checked = cfg.notify_hourly !== false;
                if (cid) cid.value = cfg.chat_id || '';
                if (tok && cfg.bot_token_masked) tok.placeholder = cfg.bot_token_masked;

                if (badge) {
                    if (cfg.enabled && cfg.has_token && cfg.paired) {
                        badge.className = "px-2 py-0.5 rounded-full text-[11px] font-medium bg-sky-500/15 hover:bg-sky-500/25 text-sky-300 border border-sky-500/30 transition cursor-pointer";
                        badge.textContent = "✈️ Telegram Ativo";
                    } else if (cfg.has_token) {
                        badge.className = "px-2 py-0.5 rounded-full text-[11px] font-medium bg-amber-500/10 hover:bg-amber-500/20 text-amber-300 border border-amber-500/25 transition cursor-pointer";
                        badge.textContent = "✈️ Telegram (Envie /start)";
                    } else {
                        badge.className = "px-2 py-0.5 rounded-full text-[11px] font-medium bg-slate-800 hover:bg-slate-700 text-slate-400 border border-slate-700 transition cursor-pointer";
                        badge.textContent = "✈️ Telegram";
                    }
                }
            } catch (e) {
                console.error("Erro ao carregar config Telegram:", e);
            }
        }

        async function saveTelegramConfig() {
            const payload = {
                enabled: document.getElementById('tg-enabled').checked,
                notify_proposals: document.getElementById('tg-notify-proposals').checked,
                notify_scans: document.getElementById('tg-notify-scans').checked,
                notify_hourly: document.getElementById('tg-notify-hourly').checked,
                chat_id: document.getElementById('tg-chat-id').value.trim(),
            };
            const tok = document.getElementById('tg-bot-token').value.trim();
            if (tok) payload.bot_token = tok;
            try {
                const res = await fetch('/api/telegram/config', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify(payload)
                }).then(r => r.json());
                if (res.success) {
                    showToast('✅ Configurações do Telegram salvas!', 'success');
                    fetchTelegramConfig();
                } else {
                    showToast('Erro ao salvar Telegram.', 'error');
                }
            } catch (e) {
                showToast('Erro: ' + e.message, 'error');
            }
        }

        async function testTelegramBot() {
            showToast('✈️ Enviando menu interativo para o seu Telegram...', 'info');
            try {
                const res = await fetch('/api/telegram/test', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: '{}'
                }).then(r => r.json());
                showToast(res.message || 'Teste concluído!', res.success ? 'success' : 'warning');
            } catch (e) {
                showToast('Erro ao testar Telegram: ' + e.message, 'error');
            }
        }

        async function setupTelegramWebhook() {
            showToast('🔗 Registrando Webhook oficial no Telegram...', 'info');
            try {
                const res = await fetch('/api/telegram/setup-webhook', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({webhook_url: window.location.origin + '/api/webhook/telegram'})
                }).then(r => r.json());
                showToast(res.message || 'Webhook configurado!', res.success ? 'success' : 'error');
            } catch (e) {
                showToast('Erro ao configurar webhook: ' + e.message, 'error');
            }
        }

        async function fetchCloudSyncStatus() {
            try {
                const st = await fetch('/api/cloud-sync/status').then(r => r.json());
                const badge = document.getElementById('badge-cloud');
                if (!badge) return;
                if (st.enabled) {
                    badge.className = "px-2 py-0.5 rounded-full text-[11px] font-medium bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-300 border border-emerald-500/25 transition cursor-pointer";
                    badge.textContent = "☁️ Sync Ativo";
                    badge.title = `Backup automático: ${st.backend} | Último push: ${st.last_push_at || 'aguardando'}`;
                } else {
                    badge.className = "px-2 py-0.5 rounded-full text-[11px] font-medium bg-slate-800 hover:bg-slate-700 text-slate-400 border border-slate-700 transition cursor-pointer";
                    badge.textContent = "☁️ Local";
                }
            } catch (e) {}
        }

        async function triggerCloudSync() {
            showToast('☁️ Sincronizando backup na nuvem privada...', 'info');
            try {
                const res = await fetch('/api/cloud-sync/sync', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}' }).then(r => r.json());
                showToast(res.message || 'Sincronizado!', res.success ? 'success' : 'warning');
                fetchCloudSyncStatus();
            } catch (e) {
                showToast('Erro no Cloud Sync: ' + e.message, 'error');
            }
        }

        // Init
        fetchData();
        fetchMonitorState();
        fetchSearchConfig();
        fetchWhatsAppConfig();
        fetchTelegramConfig();
        fetchFreelancerProfile();
        fetchCloudSyncStatus();
        setInterval(fetchData, 10000);
        setInterval(fetchMonitorState, 3000);
    </script>
</body>
</html>
"""
