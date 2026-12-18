@echo off
rem Etapa 3.2 (Vercel): segredos, reinicia o JARVIS (token da ponte), testes de verdade e commit + push.
rem Resultados em resultados-testes\empacotar.txt, alexa-nuvem.txt e commit.txt
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
cd /d "%~dp0.."
if not exist resultados-testes mkdir resultados-testes
del /q resultados-testes\preparar-fim.txt 2>nul
set PY=%LOCALAPPDATA%\OpenJarvis\src\.venv\Scripts\python.exe
echo [1/4] Preparando os segredos (escolhe e testa o modelo do Gemini)...
"%PY%" "%~dp0empacotar_alexa_nuvem.py" > resultados-testes\empacotar.txt 2>&1
type resultados-testes\empacotar.txt
echo.
echo [2/4] Reiniciando o JARVIS para ele ler o token da ponte...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0reiniciar-jarvis.ps1"
timeout /t 25 /nobreak >nul
echo [3/4] Testes (dados falsos, porta da Vercel e servicos de verdade)...
"%PY%" "%~dp0testar_alexa_nuvem.py" --real > resultados-testes\alexa-nuvem.txt 2>&1
set TESTES=%errorlevel%
type resultados-testes\alexa-nuvem.txt
if not "%TESTES%"=="0" (
  echo.
  echo Algum teste falhou: NADA foi enviado ao GitHub. Avise o Claude.
  goto fim
)
echo [4/4] Commit e push para o GitHub (a Vercel puxa daqui)...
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
git commit -m "Etapa 3.2: Alexa na nuvem (Vercel + Gemini)" -m "A skill passa a rodar numa funcao Python da Vercel (plano gratis) e responde com o PC desligado. Pergunta livre no Gemini, dados direto da internet, mesma conferencia de assinatura da Amazon, ponte com token para acender a tela do monitor quando o PC estiver ligado." >> "%LOG%" 2>&1
git push >> "%LOG%" 2>&1
echo CODIGO_PUSH=%errorlevel% >> "%LOG%"
git log -1 --oneline >> "%LOG%" 2>&1
type "%LOG%"
if exist dist\JARVIS_SEGREDOS.txt powershell -NoProfile -Command "Get-Content -Raw dist\JARVIS_SEGREDOS.txt | Set-Clipboard"
echo.
echo Pronto! O valor de JARVIS_SEGREDOS ja esta na area de transferencia (para colar na Vercel).
:fim
echo FIM > resultados-testes\preparar-fim.txt
pause
