@echo off
rem Testes da Alexa na nuvem (Etapa 3.2): dados falsos, porta da Vercel e, com --real, Gemini, clima, agenda, noticias e e-mail de verdade.
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
cd /d "%~dp0.."
if not exist resultados-testes mkdir resultados-testes
"%LOCALAPPDATA%\OpenJarvis\src\.venv\Scripts\python.exe" "%~dp0testar_alexa_nuvem.py" --real > resultados-testes\alexa-nuvem.txt 2>&1
type resultados-testes\alexa-nuvem.txt
pause
