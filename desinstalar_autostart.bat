@echo off
title Bot 99Freelas - Remover Inicializacao Automatica
echo =========================================================
echo  REMOVENDO INICIALIZACAO AUTOMATICA DO WINDOWS
echo =========================================================
echo.

set "STARTUP_DIR=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
set "SHORTCUT_PATH=%STARTUP_DIR%\Bot99Freelas_24h.lnk"
set "TASK_NAME=Bot99Freelas_24h_Supervisor"

if exist "%SHORTCUT_PATH%" (
    del "%SHORTCUT_PATH%"
    echo [SUCESSO] Atalho de inicializacao automatica removido!
) else (
    echo [AVISO] O atalho de inicializacao automatica nao estava presente.
)

schtasks /Delete /TN "%TASK_NAME%" /F >nul 2>&1
if not errorlevel 1 (
    echo [SUCESSO] Tarefa Agendada '%TASK_NAME%' removida!
)

echo.
pause
