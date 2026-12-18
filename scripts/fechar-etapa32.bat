@echo off
rem Commit final da Etapa 3.2 (READMEs e modelo da skill sem a sensibilidade do fallback), com trava contra segredos.
chcp 65001 >nul
cd /d "%~dp0.."
if not exist resultados-testes mkdir resultados-testes
set LOG=resultados-testes\commit.txt
echo === COMMIT %date% %time% === > "%LOG%"
git add -A >> "%LOG%" 2>&1
git diff --cached --name-only > resultados-testes\staged.txt
type resultados-testes\staged.txt >> "%LOG%"
findstr /i /r "email\.json local\.json alexa\.json gemini\.json connectors \.env resultados-testes hub\.log segredos JARVIS_SEGREDOS dist/" resultados-testes\staged.txt >nul
if not errorlevel 1 (
  echo BLOQUEADO: arquivo secreto no commit, nada foi enviado >> "%LOG%"
  git reset >> "%LOG%" 2>&1
  echo BLOQUEADO: arquivo secreto no commit. Avise o Claude.
  goto fim
)
git commit -m "Etapa 3.2: documentacao da Alexa na nuvem e icones do clima" -m "README com a arquitetura nuvem + PC, guia da Alexa atualizado para a Vercel, modelo pt-BR sem a sensibilidade do fallback (so existe em ingles e alemao), icones do clima proprios em SVG animado (sol, lua, nuvens, chuva, temporal, neve, neblina) e o card de e-mail sem o null solto." >> "%LOG%" 2>&1
git push >> "%LOG%" 2>&1
echo CODIGO_PUSH=%errorlevel% >> "%LOG%"
git log -1 --oneline >> "%LOG%" 2>&1
type "%LOG%"
:fim
pause
