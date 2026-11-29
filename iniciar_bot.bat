@echo off
title Bot 99Freelas - Supervisor 24/7 (Auto-Restart)
cd /d "%~dp0"
call "%~dp0_detect_python.bat"

echo =========================================================
echo  INICIANDO BOT 99FREELAS (SUPERVISOR 24/7 COM AUTO-RESTART)
echo  Python detectado: %BOT_PYTHON%
echo  Logs do Supervisor: logs\supervisor.log
echo =========================================================
echo.
"%BOT_PYTHON%" -m bot_99freelas supervisor
echo.
pause
