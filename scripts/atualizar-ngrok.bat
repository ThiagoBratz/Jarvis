@echo off
rem Atualiza a copia do ngrok que o JARVIS usa (baixa do site oficial).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0atualizar-ngrok.ps1"
pause
