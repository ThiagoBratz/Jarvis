@echo off
rem Reinicia o JARVIS escondido e roda os testes da Etapa 3.3 (resultado em resultados-testes\etapa33-testes.txt)
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
cd /d "%~dp0.."
if not exist resultados-testes mkdir resultados-testes
if not "%1"=="--sem-reiniciar" (
  echo Reiniciando o JARVIS...
  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0reiniciar-jarvis.ps1" -Escondido
  timeout /t 40 /nobreak >nul
)
echo Testando...
"%LOCALAPPDATA%\OpenJarvis\src\.venv\Scripts\python.exe" scripts\testar_etapa33.py > resultados-testes\etapa33-testes.txt 2>&1
type resultados-testes\etapa33-testes.txt
