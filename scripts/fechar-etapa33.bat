@echo off
rem Commit da Etapa 3.3 com trava contra segredos.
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
git commit -m "Etapa 3.3: orbe interativo, agenda com escrita, Notion, Spotify e icone na bandeja" -m "Orbe maior e interativo (arrastar gira, particulas fogem do mouse, clique solta onda), cards menores que inclinam com o mouse, transicoes suaves entre as cenas do briefing, mapa do clima nitido (camadas por nivel de zoom), criar e apagar eventos no Google Agenda (API com OAuth, horario por regras e nao pela IA, confirmacao antes de apagar), widget da lista de tarefas do Notion, Spotify (tocar, pausar, pular e tocando agora pelo controle de midia do Windows) e icone na bandeja que liga com o Windows." >> "%LOG%" 2>&1
git push >> "%LOG%" 2>&1
echo CODIGO_PUSH=%errorlevel% >> "%LOG%"
git log -1 --oneline >> "%LOG%" 2>&1
type "%LOG%"
:fim
