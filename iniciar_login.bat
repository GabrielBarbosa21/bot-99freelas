@echo off
title 99Freelas - Login com Google
cd /d "%~dp0"
call "%~dp0_detect_python.bat"

echo =========================================================
echo  ABRINDO O GOOGLE CHROME PARA LOGIN NO 99FREELAS
echo  Python detectado: %BOT_PYTHON%
echo =========================================================
echo.
"%BOT_PYTHON%" -m bot_99freelas login
echo.
pause
