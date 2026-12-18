@echo off
rem Autoriza o JARVIS a criar e apagar eventos no Google Agenda (uma vez so).
rem Precisa do JSON do cliente OAuth em %USERPROFILE%\.openjarvis\connectors\google_oauth.json
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0.."
set PY=%LOCALAPPDATA%\OpenJarvis\src\.venv\Scripts\python.exe
set ARQ=%USERPROFILE%\.openjarvis\connectors\google_oauth.json
if not exist "%ARQ%" (
  rem procura o JSON baixado do Google Cloud na pasta Downloads e copia para o lugar certo
  for /f "delims=" %%F in ('dir /b /o-d "%USERPROFILE%\Downloads\client_secret_*.json" 2^>nul') do (
    if not exist "%ARQ%" copy "%USERPROFILE%\Downloads\%%F" "%ARQ%" >nul && echo Copiei %%F para %ARQ%
  )
)
if not exist "%ARQ%" (
  echo Nao achei o JSON do cliente OAuth.
  echo Siga o passo a passo do Claude no Google Cloud, baixe o JSON e rode este arquivo de novo.
  start "" "https://console.cloud.google.com/apis/credentials"
  pause
  exit /b 1
)
"%PY%" -m hub.google_agenda --autorizar
echo.
echo Reiniciando o JARVIS para ler a agenda pela API...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0reiniciar-jarvis.ps1" -Escondido
pause
