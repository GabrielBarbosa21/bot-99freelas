@echo off
title Bot 99Freelas - Parar Execucoes em Background
cd /d "%~dp0"
echo =========================================================
echo  ENCERRANDO PROCESSOS DO BOT 99FREELAS (SUPERVISOR E PAINEL)
echo =========================================================
echo.

echo Procurando processos python executando bot_99freelas...
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*bot_99freelas*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force; Write-Host ('Processo encerrado: PID ' + $_.ProcessId) }"

if exist "%~dp0data\supervisor.lock" del /f /q "%~dp0data\supervisor.lock" >nul 2>&1

echo.
echo Operacao concluida. Todos os supervisores, monitores e paineis foram encerrados.
echo.
pause
