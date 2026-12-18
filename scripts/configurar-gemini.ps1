# Grava a chave do Gemini em %USERPROFILE%\.openjarvis\connectors\gemini.json
# (fora do repositorio, que e publico). Usada pela Alexa na nuvem (Etapa 3.2).
$ErrorActionPreference = 'Stop'
$pasta = Join-Path $env:USERPROFILE '.openjarvis\connectors'
$arquivo = Join-Path $pasta 'gemini.json'
New-Item -ItemType Directory -Force -Path $pasta | Out-Null
Write-Host ''
Write-Host '1. Na pagina que abriu (Google AI Studio), clique em "Create API key" (ou copie uma que ja exista).'
Write-Host '2. Volte aqui, cole a chave e aperte Enter. (Ela nao aparece enquanto voce cola: e normal.)'
Write-Host ''
$segura = Read-Host 'Chave do Gemini' -AsSecureString
$chave = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($segura)).Trim()
if (-not $chave) { Write-Host 'Nada colado. Nada foi salvo.' -ForegroundColor Yellow; exit 1 }
$json = [ordered]@{ api_key = $chave } | ConvertTo-Json
[System.IO.File]::WriteAllText($arquivo, $json, (New-Object System.Text.UTF8Encoding($false)))
Write-Host ''
Write-Host "Pronto: chave salva em $arquivo" -ForegroundColor Green
Write-Host 'Agora rode scripts\empacotar-alexa-nuvem.bat'
