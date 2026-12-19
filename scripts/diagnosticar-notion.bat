@echo off
rem Mostra o que a integracao do Notion enxerga (o token NAO aparece). Resultado em resultados-testes\notion.txt
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0.."
if not exist resultados-testes mkdir resultados-testes
"%LOCALAPPDATA%\OpenJarvis\src\.venv\Scripts\python.exe" -m hub.notion_tarefas --diagnosticar > resultados-testes\notion.txt 2>&1
type resultados-testes\notion.txt
