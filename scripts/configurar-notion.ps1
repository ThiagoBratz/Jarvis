# Widget do Notion: guarda o token da integracao (FORA do repositorio).
$pasta = Join-Path $env:USERPROFILE '.openjarvis\connectors'
New-Item -ItemType Directory -Force -Path $pasta | Out-Null
$arq = Join-Path $pasta 'notion.json'
Write-Host ""
Write-Host "1. Na pagina que abriu: 'Nova integracao' > nome JARVIS > workspace Personal > Salvar."
Write-Host "   Copie o 'Token de integracao interna' (comeca com ntn_)."
Write-Host "2. No Notion, abra a pagina 'Lista de tarefas' > ... (canto de cima) > Conexoes > JARVIS."
Write-Host ""
Start-Process "https://www.notion.so/profile/integrations"
$token = Read-Host "Cole o token aqui e aperte Enter"
$token = $token.Trim()
if (-not $token.StartsWith('ntn_') -and -not $token.StartsWith('secret_')) { Write-Host "Isso nao parece um token do Notion (ntn_...). Nada foi salvo."; exit 1 }
$banco = 'fcd1b039b130820bb78d8159ed511043'   # Lista de tarefas (Personal)
$json = @{ token = $token; database_id = $banco } | ConvertTo-Json
[IO.File]::WriteAllText($arq, $json, (New-Object Text.UTF8Encoding $false))
Write-Host "OK: salvo em $arq. Na tela do JARVIS, aperte R."
