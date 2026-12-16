@echo off
rem Roda os testes do JARVIS (Hub, clima, agenda, noticias, briefing e segredos fora do Git).
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
cd /d "%~dp0.."
"%LOCALAPPDATA%\OpenJarvis\src\.venv\Scripts\python.exe" "%~dp0testar_tudo.py"
pause
