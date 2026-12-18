# Grava o seu bairro em %USERPROFILE%\.openjarvis\connectors\local.json (fora do repositorio,
# que e publico). O escaneio do clima na tela do JARVIS da zoom ate ele.
$ErrorActionPreference = 'Stop'
$pasta = Join-Path $env:USERPROFILE '.openjarvis\connectors'
$arquivo = Join-Path $pasta 'local.json'
New-Item -ItemType Directory -Force -Path $pasta | Out-Null
$atual = ''
if (Test-Path $arquivo) {
  try { $atual = (Get-Content $arquivo -Raw -Encoding UTF8 | ConvertFrom-Json).bairro } catch { $atual = '' }
}
if ($atual) { Write-Host "Bairro atual: $atual" }
$bairro = Read-Host 'Qual o seu bairro? (deixe vazio e aperte Enter para mostrar so a cidade)'
$bairro = $bairro.Trim()
if ($bairro) {
  $json = [ordered]@{ bairro = $bairro } | ConvertTo-Json
  [System.IO.File]::WriteAllText($arquivo, $json, (New-Object System.Text.UTF8Encoding($false)))
  Write-Host ''
  Write-Host "Pronto: '$bairro' salvo em $arquivo" -ForegroundColor Green
  Write-Host 'Na tela do JARVIS, aperte R e depois C para ver o escaneio.'
} else {
  if (Test-Path $arquivo) { Remove-Item $arquivo -Force }
  Write-Host ''
  Write-Host 'Sem bairro: o escaneio vai mostrar a cidade inteira.' -ForegroundColor Green
}
