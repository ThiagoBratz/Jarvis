@echo off
title JARVIS Hub - deixe esta janela aberta
cd /d "%~dp0.."
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
echo Iniciando o JARVIS Hub em http://127.0.0.1:8080 ...
echo (para fechar a tela cheia: Alt+F4. Para desligar o JARVIS: feche esta janela)
"%LOCALAPPDATA%\OpenJarvis\src\.venv\Scripts\python.exe" -m hub > "%USERPROFILE%\.openjarvis\hub.log" 2>&1
