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
git commit -m "Alinha os cards das duas colunas e o relogio com a data" -m "As colunas comecam e terminam na mesma altura, cada card ocupa um terco da coluna, e o relogio e o dia do topo ficam com o mesmo tamanho e na mesma linha." >> "%LOG%" 2>&1
git push >> "%LOG%" 2>&1
echo CODIGO_PUSH=%errorlevel% >> "%LOG%"
git log -1 --oneline >> "%LOG%" 2>&1
type "%LOG%"
:fim
