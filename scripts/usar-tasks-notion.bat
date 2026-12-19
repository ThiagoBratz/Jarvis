@echo off
rem Troca o widget do Notion para a tabela da pagina Tasks e reinicia o JARVIS. Resultado do teste em resultados-testes\notion.txt
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0.."
if not exist resultados-testes mkdir resultados-testes
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0trocar-lista-notion.ps1"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0reiniciar-jarvis.ps1" -Escondido
"%LOCALAPPDATA%\OpenJarvis\src\.venv\Scripts\python.exe" -m hub.notion_tarefas --diagnosticar > resultados-testes\notion.txt 2>&1
type resultados-testes\notion.txt
