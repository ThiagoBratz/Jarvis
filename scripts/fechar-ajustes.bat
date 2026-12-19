@echo off
rem Commit dos ajustes da tela (3.4) com trava contra segredos.
chcp 65001 >nul
cd /d "%~dp0.."
if not exist resultados-testes mkdir resultados-testes
set LOG=resultados-testes\commit.txt
echo === COMMIT %date% %time% === > "%LOG%"
git add -A >> "%LOG%" 2>&1
git diff --cached --name-only > resultados-testes\staged.txt
type resultados-testes\staged.txt >> "%LOG%"
findstr /i /r "email\.json local\.json alexa\.json gemini\.json notion\.json spotify\.json google_oauth google_token client_secret connectors \.env resultados-testes hub\.log segredos JARVIS_SEGREDOS dist/" resultados-testes\staged.txt >nul
if not errorlevel 1 (
  echo BLOQUEADO: arquivo secreto no commit, nada foi enviado >> "%LOG%"
  git reset >> "%LOG%" 2>&1
  echo BLOQUEADO: arquivo secreto no commit. Avise o Claude.
  goto fim
)
git commit -m "Widget do Notion usa a Table tasks/ ideas (Status e Priority)" -m "Entende colunas de status do Notion (Nao iniciada / Em andamento / Concluido) e as antigas (Fazer / Fazendo / Feito), ordena por andamento e prioridade, mostra a prioridade no card e na cena, e script usar-tasks-notion.bat para trocar a tabela sem mexer no token." >> "%LOG%" 2>&1
git push >> "%LOG%" 2>&1
echo CODIGO_PUSH=%errorlevel% >> "%LOG%"
git log -1 --oneline >> "%LOG%" 2>&1
type "%LOG%"
:fim
