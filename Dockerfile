# Imagem base leve com Python 3.12
FROM python:3.12-slim

# Evita criação de arquivos .pyc, força flush nos logs e fixa persistência em /app/data
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DOCKER=1 \
    TZ=America/Sao_Paulo \
    DATA_DIR=/app/data \
    PORT=5000 \
    HOST=0.0.0.0

WORKDIR /app

# Instala dependências do sistema (incluindo fuso horário de Brasília)
RUN DEBIAN_FRONTEND=noninteractive apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    curl \
    tzdata \
    && ln -snf /usr/share/zoneinfo/America/Sao_Paulo /etc/localtime \
    && echo "America/Sao_Paulo" > /etc/timezone \
    && rm -rf /var/lib/apt/lists/*

# Instala dependências Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copia o código da aplicação
COPY . .

# Cria diretórios para persistência de dados (bot_data.json + session_cookies.json) e logs
RUN mkdir -p /app/data /app/logs

# Expõe a porta do Painel Web
EXPOSE 5000

# Healthcheck real: valida servidor HTTP e integridade do monitor 24h (respeita PORT dinâmico do Render)
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
  CMD sh -c 'curl -fsS "http://localhost:${PORT:-5000}/health" || exit 1'

# Comando de inicialização: Inicia o painel web concorrente que aciona o monitor 24h com Watchdog
CMD ["python", "-m", "bot_99freelas", "dashboard"]
