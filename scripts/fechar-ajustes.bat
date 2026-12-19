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
git commit -m "Ajustes da tela: barra de icones, topo novo, mapa em canvas e mouse de volta" -m "Corrige a janela invisivel que bloqueava o mouse, barra de baixo so com icones (nome aparece com o mouse), topo com relogio, J.A.R.V.I.S. centralizado e data, zoom do mapa do clima desenhado em canvas (sem travar), iniciar-jarvis.bat abre pelo icone da bandeja e diagnostico do Notion." >> "%LOG%" 2>&1
git push >> "%LOG%" 2>&1
echo CODIGO_PUSH=%errorlevel% >> "%LOG%"
git log -1 --oneline >> "%LOG%" 2>&1
type "%LOG%"
:fim
