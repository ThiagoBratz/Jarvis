# Baixa o ngrok mais novo do site oficial e coloca em %USERPROFILE%\.openjarvis\bin (a copia que o JARVIS usa).
# O ngrok do winget (3.3.1) e antigo e nao entende o arquivo de configuracao gravado pelo ngrok novo.
$ErrorActionPreference = 'Stop'
$url = 'https://bin.equinox.io/c/bNyj1mQVY4c/ngrok-v3-stable-windows-amd64.zip'
$bin = Join-Path $env:USERPROFILE '.openjarvis\bin'
$destino = Join-Path $bin 'ngrok.exe'
$zip = Join-Path $env:TEMP 'ngrok-jarvis.zip'
$pasta = Join-Path $env:TEMP 'ngrok-jarvis'
try {
  New-Item -ItemType Directory -Force -Path $bin | Out-Null
  Write-Host '1/4 Baixando o ngrok do site oficial (ngrok.com)...'
  [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
  $ProgressPreference = 'SilentlyContinue'
  Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing
  Write-Host '2/4 Descompactando...'
  if (Test-Path $pasta) { Remove-Item $pasta -Recurse -Force }
  Expand-Archive -Path $zip -DestinationPath $pasta -Force
  Write-Host '3/4 Fechando o ngrok que estiver aberto e trocando o arquivo...'
  Get-Process -Name ngrok -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
  Start-Sleep -Seconds 1
  Copy-Item -Path (Join-Path $pasta 'ngrok.exe') -Destination $destino -Force
  Unblock-File -Path $destino
  Write-Host '4/4 Conferindo...'
  $versao = (& $destino version) -join ' '
  Write-Host "   $versao"
  $config = (& $destino config check 2>&1) -join ' '
  Write-Host "   $config"
  if ($versao -match '(\d+)\.(\d+)\.(\d+)' -and ([int]$Matches[1] -gt 3 -or ([int]$Matches[1] -eq 3 -and [int]$Matches[2] -ge 16))) {
    if ($config -cmatch '(^|\s)Valid configuration file') {
      Write-Host ''
      Write-Host 'TUDO CERTO. Agora rode o reiniciar-jarvis.' -ForegroundColor Green
    } else {
      Write-Host ''
      Write-Host 'O ngrok foi atualizado, mas a configuracao (authtoken) deu problema. Mande esta tela no chat.' -ForegroundColor Yellow
    }
  } else {
    Write-Host ''
    Write-Host 'A versao nao ficou nova como esperado. Mande esta tela no chat.' -ForegroundColor Yellow
  }
} catch {
  Write-Host ''
  Write-Host "ERRO: $($_.Exception.Message)" -ForegroundColor Red
  Write-Host 'Mande esta tela no chat.'
} finally {
  Remove-Item $zip -Force -ErrorAction SilentlyContinue
  Remove-Item $pasta -Recurse -Force -ErrorAction SilentlyContinue
}
