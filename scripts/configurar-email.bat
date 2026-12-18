@echo off
rem Prepara o arquivo do e-mail (fora do repositorio) e abre a pagina da senha de app do Google.
rem Voce mesmo cola o Gmail e a senha de app no Bloco de Notas, salva e fecha.
set ARQ=%USERPROFILE%\.openjarvis\connectors\email.json
if not exist "%USERPROFILE%\.openjarvis\connectors" mkdir "%USERPROFILE%\.openjarvis\connectors"
if not exist "%ARQ%" (
  > "%ARQ%" echo {
  >> "%ARQ%" echo   "usuario": "COLE_SEU_GMAIL_AQUI@gmail.com",
  >> "%ARQ%" echo   "senha_app": "COLE A SENHA DE APP AQUI",
  >> "%ARQ%" echo   "filtro": "is:unread in:inbox"
  >> "%ARQ%" echo }
)
echo.
echo 1. Na pagina que vai abrir, crie uma senha de app com o nome "JARVIS"
echo    (precisa da verificacao em 2 etapas ligada na conta Google).
echo 2. No Bloco de Notas, troque o Gmail e cole a senha de 16 letras. Salve e feche.
echo 3. Na tela do JARVIS, aperte R para atualizar.
echo.
start "" "https://myaccount.google.com/apppasswords"
notepad "%ARQ%"
