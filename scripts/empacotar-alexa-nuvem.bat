@echo off
rem Gera dist\JARVIS_SEGREDOS.txt (chaves da Alexa na nuvem) e copia para a area de transferencia, para colar na Vercel.
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
cd /d "%~dp0.."
if not exist resultados-testes mkdir resultados-testes
"%LOCALAPPDATA%\OpenJarvis\src\.venv\Scripts\python.exe" "%~dp0empacotar_alexa_nuvem.py" > resultados-testes\empacotar.txt 2>&1
type resultados-testes\empacotar.txt
if exist dist\JARVIS_SEGREDOS.txt powershell -NoProfile -Command "Get-Content -Raw dist\JARVIS_SEGREDOS.txt | Set-Clipboard" && echo. && echo Valor de JARVIS_SEGREDOS copiado: e so colar na Vercel (Ctrl+V).
pause
