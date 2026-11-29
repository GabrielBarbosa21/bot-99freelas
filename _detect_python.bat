@echo off
REM Detecta automaticamente o interpretador Python com pydantic instalado (resolve conflito Python 3.13 vs 3.14)
set "BOT_PYTHON="

if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" (
    "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" -c "import pydantic" >nul 2>&1
    if not errorlevel 1 set "BOT_PYTHON=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
)

if "%BOT_PYTHON%"=="" if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" -c "import pydantic" >nul 2>&1
    if not errorlevel 1 set "BOT_PYTHON=%~dp0.venv\Scripts\python.exe"
)

if "%BOT_PYTHON%"=="" (
    for /f "delims=" %%P in ('where python 2^>nul') do (
        if "%BOT_PYTHON%"=="" (
            "%%P" -c "import pydantic" >nul 2>&1
            if not errorlevel 1 set "BOT_PYTHON=%%P"
        )
    )
)

if "%BOT_PYTHON%"=="" (
    set "BOT_PYTHON=python"
)
