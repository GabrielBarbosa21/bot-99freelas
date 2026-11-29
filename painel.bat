@echo off
title Bot 99Freelas - Painel de Controle Web
cd /d "%~dp0"
call "%~dp0_detect_python.bat"

echo =========================================================
echo  PAINEL DE CONTROLE WEB (KANBAN, METRICAS E MONITOR 24H)
echo  Python detectado: %BOT_PYTHON%
echo =========================================================
echo.
"%BOT_PYTHON%" -m bot_99freelas dashboard
echo.
pause
