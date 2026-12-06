#!/usr/bin/env bash
set -euo pipefail

APP_DIR="/opt/bot-99freelas"
REPO_URL="https://github.com/GabrielBarbosa21/bot-99freelas.git"

echo "=== [1/4] Verificando git, curl e Docker ==="
if ! command -v git >/dev/null 2>&1 || ! command -v curl >/dev/null 2>&1; then
  if command -v apt-get >/dev/null 2>&1; then
    apt-get update -y && apt-get install -y git curl ca-certificates
  elif command -v dnf >/dev/null 2>&1; then
    dnf install -y git curl ca-certificates
  elif command -v yum >/dev/null 2>&1; then
    yum install -y git curl ca-certificates
  fi
fi

if ! command -v docker >/dev/null 2>&1; then
  echo "Instalando Docker..."
  curl -fsSL https://get.docker.com | sh
  systemctl enable --now docker || service docker start || true
fi

if ! docker compose version >/dev/null 2>&1; then
  if command -v apt-get >/dev/null 2>&1; then
    apt-get update -y && apt-get install -y docker-compose-plugin
  elif command -v dnf >/dev/null 2>&1; then
    dnf install -y docker-compose-plugin
  fi
fi

echo "=== [2/4] Baixando/atualizando repositório em ${APP_DIR} ==="
if [ -d "${APP_DIR}/.git" ]; then
  git -C "${APP_DIR}" pull --ff-only origin main
else
  mkdir -p "${APP_DIR}"
  git clone "${REPO_URL}" "${APP_DIR}"
fi

mkdir -p "${APP_DIR}/data" "${APP_DIR}/logs"

echo "=== [3/4] Configurando domínio HTTPS automático (sslip.io + Caddy) ==="
PUBLIC_IP="${VPS_PUBLIC_IP:-$(curl -4 -fsS https://api.ipify.org || curl -4 -fsS https://ifconfig.me)}"
DASH_IP="$(echo "${PUBLIC_IP}" | tr '.' '-')"
DOMAIN="${VPS_DOMAIN:-${DASH_IP}.sslip.io}"

cat > "${APP_DIR}/Caddyfile" <<EOF
${DOMAIN} {
    reverse_proxy bot-99freelas:5000
}
EOF

echo "Domínio HTTPS configurado: https://${DOMAIN}"

if [ ! -f "${APP_DIR}/.env" ]; then
  if [ -f "/root/vps.env" ]; then
    mv /root/vps.env "${APP_DIR}/.env"
  elif [ -f "/root/.env" ]; then
    mv /root/.env "${APP_DIR}/.env"
  fi
fi

if [ ! -f "${APP_DIR}/.env" ]; then
  echo ""
  echo "==============================================================="
  echo "  QUASE PRONTO! Falta apenas enviar o arquivo vps.env"
  echo "  Faca upload de 'vps.env' para /opt/bot-99freelas/.env"
  echo "  (ou para /root/vps.env) e rode este comando novamente:"
  echo "    bash ${APP_DIR}/deploy/install_vps.sh"
  echo "==============================================================="
  exit 0
fi

chmod 600 "${APP_DIR}/.env"

echo "=== [4/4] Subindo containers (Bot 99Freelas + Caddy HTTPS) ==="
cd "${APP_DIR}"
docker compose -f deploy/docker-compose.vps.yml up -d --build

echo "Aguardando inicialização..."
sleep 8
docker compose -f deploy/docker-compose.vps.yml ps
echo ""
echo "Health local:"
docker exec bot_99freelas_24h curl -fsS http://127.0.0.1:5000/health || true
echo ""
echo "Painel HTTPS: https://${DOMAIN}"
