# Cria os atalhos do JARVIS:
#  - pasta Inicializar: o icone da bandeja liga junto com o Windows (e liga o Hub escondido)
#  - Menu Iniciar e Area de Trabalho: "JARVIS" abre a tela
# O icone aparece na "setinha" da barra de tarefas (icones ocultos). Para deixar
# sempre visivel: arraste o icone da setinha para a barra.
$repo = Split-Path $PSScriptRoot
$pyw = Join-Path $env:LOCALAPPDATA 'OpenJarvis\src\.venv\Scripts\pythonw.exe'
$ico = Join-Path $repo 'hub\static\jarvis.ico'
if (-not (Test-Path $pyw)) { Write-Host "ERRO: nao achei $pyw"; exit 1 }
$shell = New-Object -ComObject WScript.Shell
function Novo-Atalho($caminho, $argumentos, $descricao) {
  $a = $shell.CreateShortcut($caminho)
  $a.TargetPath = $pyw
  $a.Arguments = $argumentos
  $a.WorkingDirectory = $repo
  $a.IconLocation = "$ico,0"
  $a.Description = $descricao
  $a.WindowStyle = 7
  $a.Save()
  Write-Host "OK: $caminho"
}
$inicializar = [Environment]::GetFolderPath('Startup')
$menu = Join-Path ([Environment]::GetFolderPath('Programs')) 'JARVIS.lnk'
$area = Join-Path ([Environment]::GetFolderPath('Desktop')) 'JARVIS.lnk'
Novo-Atalho (Join-Path $inicializar 'JARVIS (bandeja).lnk') '-m hub.bandeja' 'Icone do JARVIS na bandeja (liga com o Windows)'
Novo-Atalho $menu '-m hub.bandeja --abrir' 'Abre a tela do JARVIS'
Novo-Atalho $area '-m hub.bandeja --abrir' 'Abre a tela do JARVIS'
# Liga o icone agora (se ainda nao estiver rodando)
$rodando = Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" | Where-Object { $_.CommandLine -like '*hub.bandeja*' }
if (-not $rodando) {
  Start-Process -FilePath $pyw -ArgumentList '-m', 'hub.bandeja' -WorkingDirectory $repo
  Write-Host "OK: icone da bandeja ligado"
} else { Write-Host "OK: icone da bandeja ja estava rodando" }
