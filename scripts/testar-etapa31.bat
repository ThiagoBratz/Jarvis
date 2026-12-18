@echo off
rem Testes da Etapa 3.1 (tela nova, e-mail, voz/comandos, noticias com imagem, mapa).
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
cd /d "%~dp0.."
"%LOCALAPPDATA%\OpenJarvis\src\.venv\Scripts\python.exe" "%~dp0testar_etapa31.py"
pause
