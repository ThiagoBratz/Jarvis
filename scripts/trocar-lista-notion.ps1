# Troca a tabela do widget do Notion para a "Table tasks/ ideas" (pagina Tasks).
# Mexe so no database_id do notion.json: o token continua o mesmo e nao aparece na tela.
$arq = Join-Path $env:USERPROFILE ".openjarvis\connectors\notion.json"
if (-not (Test-Path $arq)) { Write-Host "Nao achei $arq (rode configurar-notion.bat)"; exit 1 }
$cfg = Get-Content $arq -Raw -Encoding UTF8 | ConvertFrom-Json
$cfg | Add-Member -NotePropertyName database_id -NotePropertyValue "4141b039b13080afb4ecf768b149725d" -Force
[IO.File]::WriteAllText($arq, ($cfg | ConvertTo-Json), (New-Object Text.UTF8Encoding $false))
Write-Host "OK: widget do Notion agora usa a Table tasks/ ideas (pagina Tasks)."
