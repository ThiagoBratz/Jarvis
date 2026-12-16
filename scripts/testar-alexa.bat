@echo off
rem Testes da Etapa 3 (Alexa): seguranca da porta 8081, respostas e assinatura.
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
cd /d "%~dp0.."
"%LOCALAPPDATA%\OpenJarvis\src\.venv\Scripts\python.exe" "%~dp0testar_alexa.py"
pause
