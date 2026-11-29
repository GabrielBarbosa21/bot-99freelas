# ☁️ Guia de Deploy em Produção 24/7 (Sem Quedas e Sem Perda de Dados)

Este guia ensina como colocar o **Bot 99Freelas** rodando de verdade **24 horas por dia, 7 dias por semana** na nuvem (ou de forma resiliente no Windows), evitando os 3 erros mais comuns que derrubam o bot:
1. **Hibernação (spin-down)** do plano gratuito do Render após 15 min sem requisições.
2. **Perda de histórico** ao reiniciar contêineres sem volume em `/app/data`.
3. **Sessão expirada** no 99Freelas sem alerta ou sem renovação efetiva dos cookies.

---

## 🏆 Comparativo das Melhores Opções para 24/7

| Provedor | Custo | Hiberna? | Disco Persistente | Recomendação |
|---|---|---|---|---|
| **Oracle Cloud Always Free (VPS)** | **Grátis para sempre** | ❌ Nunca | ✅ Sim (SSD local) | ⭐ Melhor opção 100% gratuita 24/7 |
| **VPS Barata (Hetzner / Lightsail)** | ~R$ 20/mês ($3.50–$4) | ❌ Nunca | ✅ Sim (SSD local) | ⭐ Mais estável e simples de manter |
| **Railway** | ~$5/mês (crédito trial) | ❌ Não | ✅ Sim (Volume em `/app/data`) | Mais rápido (deploy em 1 clique) |
| **Render Free (`render.yaml`)** | Grátis | ⚠️ **Sim (15 min)** | ❌ Efêmero | Apenas para testes (exige ping externo a cada 10 min) |

---

## 🔐 Checklist Obrigatório de Variáveis de Ambiente (Produção)

Nunca coloque senhas no código ou no `render.yaml`. Configure no `.env` do servidor ou na aba **Environment / Variables** da nuvem:

| Variável | Exemplo / Valor | Obrigatória | Descrição |
|---|---|---|---|
| `ADMIN_USERNAME` | `admin` | ✅ Sim | Usuário do Painel Web |
| `ADMIN_PASSWORD` | `SuaSenhaForte!2026` | ✅ Sim | Senha forte (mín. 8 caracteres) |
| `SESSION_SECRET` | *(32+ caracteres aleatórios)* | ✅ Sim | Chave HMAC dos cookies de login do painel |
| `DATA_DIR` | `/app/data` | ✅ Sim | Garante que `bot_data.json` e `session_cookies.json` fiquem no volume persistente |
| `SESSION_COOKIES_JSON` | `{"kmlicn":"...","JSESSIONID":"..."}` | ✅ Sim | Bootstrap inicial dos cookies do 99Freelas (depois pode renovar direto pelo Painel) |
| `PROPOSAL_DRY_RUN` | `true` (teste) / `false` (real) | ✅ Sim | Mantenha `true` para validar o ambiente; mude para `false` quando quiser enviar propostas reais |
| `GEMINI_API_KEY` | `AIza...` | Opcional | Habilita triagem semântica e respostas de chat via Google Gemini |
| `TELEGRAM_ALERT_ENABLED` | `true` | Opcional | Alertas no celular (inclusive alerta de sessão expirada) |
| `TELEGRAM_BOT_TOKEN` | `123456:ABC...` | Opcional | Token do bot no Telegram |
| `TELEGRAM_CHAT_ID` | `987654321` | Opcional | Seu Chat ID no Telegram |

---

## 🛡️ Opção 1 (Recomendada): VPS Linux com Docker (Oracle Cloud Free / Hetzner / Lightsail)

O bot roda com `restart: always` no Docker + **Watchdog interno** no monitor + **Healthcheck real** em `/health` + volume persistente `./data:/app/data`.

1. Conecte via SSH na sua VM Linux (Ubuntu 22.04/24.04) e instale Docker:
   ```bash
   sudo apt update && sudo apt install -y docker.io docker-compose-v2 git
   sudo usermod -aG docker $USER
   # Saia e entre novamente no SSH para aplicar o grupo docker
   ```
2. Clone o repositório e configure seu `.env` seguro:
   ```bash
   git clone https://github.com/GabrielBarbosa21/bot-99freelas.git
   cd bot-99freelas
   cp .env.example .env
   nano .env
   ```
   Preencha `ADMIN_USERNAME`, `ADMIN_PASSWORD`, `SESSION_SECRET`, `GEMINI_API_KEY` e `PROPOSAL_DRY_RUN`.
3. Copie seus cookies do PC local para `data/session_cookies.json` (ou cole pelo Painel Web após subir):
   ```bash
   mkdir -p data logs
   nano data/session_cookies.json
   ```
4. Suba em modo 24/7:
   ```bash
   docker compose up -d --build
   ```
5. Verifique saúde e logs em tempo real:
   ```bash
   curl http://localhost:5000/health
   docker logs -f bot_99freelas_24h
   ```

---

## 🚀 Opção 2: Railway (1 Clique com Volume Persistente)

1. Acesse **[railway.app](https://railway.app)** ➔ **New Project** ➔ **Deploy from GitHub repo** (`GabrielBarbosa21/bot-99freelas`).
2. Na aba **Volumes**, adicione um Volume montado em `/app/data` (assim o banco e cookies nunca somem em redeploys).
3. Na aba **Variables**, configure as variáveis do Checklist acima (com `DATA_DIR=/app/data`).
4. Em **Settings ➔ Networking**, clique em **Generate Domain** (porta `5000`).

---

## ⚠️ Opção 3: Render Free (Contornando a Hibernação de 15 Minutos)

O plano gratuito do Render coloca o serviço para dormir após 15 minutos sem tráfego HTTP, derrubando o monitor. Se optar pelo Render Free:
1. Suba usando o `render.yaml` do repositório e preencha no painel do Render as variáveis marcadas com `sync: false` (`ADMIN_PASSWORD`, `SESSION_SECRET`, `SESSION_COOKIES_JSON`, `GEMINI_API_KEY`).
2. Crie um monitor gratuito no **[UptimeRobot](https://uptimerobot.com)** ou **[cron-job.org](https://cron-job.org)** fazendo `GET` a cada **10 minutos** em:
   ```
   https://SEU-SERVICO.onrender.com/health
   ```
   Isso mantém o container acordado e ainda avisa por e-mail se `/health` retornar erro `503` (monitor degradado).
3. **Atenção:** o disco do Render Free é efêmero — ao fazer redeploy, `bot_data.json` reinicia. Para histórico 100% persistente, prefira VPS (Opção 1) ou Railway com Volume (Opção 2).

---

## 💻 Execução Resiliente 24/7 no Windows (Enquanto Testa Localmente)

Para manter ativo no seu PC sem quedas silenciosas:
- Execute `iniciar_bot.bat` (modo visível) ou `instalar_autostart.bat` (modo silencioso no boot/logon via **Supervisor 24/7**).
- O supervisor (`python -m bot_99freelas supervisor`) monitora `http://127.0.0.1:5000/health` a cada 30s, impede instâncias duplicadas via `data/supervisor.lock`, reinicia automaticamente em caso de crash e grava toda a saída em `logs/supervisor.log`.
- Para encerrar tudo com segurança: execute `parar_bot.bat`.
