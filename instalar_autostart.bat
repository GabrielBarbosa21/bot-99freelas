@echo off
title Bot 99Freelas - Instalar Servico 24/7 no Windows
cd /d "%~dp0"

echo =========================================================
echo  INSTALANDO INICIALIZACAO AUTOMATICA RESILIENTE (24/7)
echo =========================================================
echo.

set "SCRIPT_DIR=%~dp0"
set "VBS_TARGET=%SCRIPT_DIR%iniciar_silencioso.vbs"
set "STARTUP_DIR=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
set "SHORTCUT_PATH=%STARTUP_DIR%\Bot99Freelas_24h.lnk"
set "TASK_NAME=Bot99Freelas_24h_Supervisor"

echo [1/2] Criando atalho na pasta Startup do Windows...
powershell -NoProfile -Command "$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut('%SHORTCUT_PATH%'); $s.TargetPath = 'wscript.exe'; $s.Arguments = '\"%VBS_TARGET%\"'; $s.WorkingDirectory = '%SCRIPT_DIR%'; $s.Save()"

echo [2/2] Registrando tarefa agendada com reinicio automatico no logon...
schtasks /Create /TN "%TASK_NAME%" /TR "wscript.exe \"%VBS_TARGET%\"" /SC ONLOGON /RL LIMITED /F >nul 2>&1
if not errorlevel 1 (
    echo [SUCESSO] Tarefa Agendada '%TASK_NAME%' criada!
) else (
    echo [AVISO] Nao foi possivel criar a Tarefa Agendada (usando atalho Startup como fallback).
)

if exist "%SHORTCUT_PATH%" (
    echo.
    echo [SUCESSO] Supervisor 24/7 configurado para iniciar silenciosamente no Windows!
    echo   - Atalho: %SHORTCUT_PATH%
    echo   - Logs:   %SCRIPT_DIR%logs\supervisor.log
    echo   - Painel: http://localhost:5000
) else (
    echo [ERRO] Nao foi possivel criar o atalho na pasta de inicializacao.
)
echo.
pause
