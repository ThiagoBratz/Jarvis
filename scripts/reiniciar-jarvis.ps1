# Fecha o JARVIS Hub e a tela cheia (só os processos do JARVIS) e liga de novo.
# -Escondido: liga o Hub sem a janela preta (usado pelo ícone da bandeja).
param([switch]$Escondido)
$repo = Split-Path $PSScriptRoot
# "-m hub" exato (o ícone da bandeja roda "-m hub.bandeja" e não deve ser fechado)
$hub = Get-CimInstance Win32_Process |
  Where-Object { ($_.Name -eq 'python.exe' -or $_.Name -eq 'pythonw.exe') -and $_.CommandLine -match '-m hub(\s|"|$)' }
$tela = Get-CimInstance Win32_Process -Filter "Name='msedge.exe'" |
  Where-Object { $_.CommandLine -like '*JarvisTela*' }
foreach ($p in @($hub) + @($tela)) {
  if ($p) { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue }
}
Get-CimInstance Win32_Process -Filter "Name='cmd.exe'" |
  Where-Object { $_.CommandLine -like '*iniciar-jarvis.bat*' } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
# O tunel (ngrok) e ligado pelo Hub; fecha junto para nao ficar duplicado
Get-Process -Name ngrok -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 2
if ($Escondido) {
  $py = Join-Path $env:LOCALAPPDATA 'OpenJarvis\src\.venv\Scripts\python.exe'
  $env:PYTHONUTF8 = '1'; $env:PYTHONIOENCODING = 'utf-8'
  Start-Process -FilePath $py -ArgumentList '-m', 'hub' -WorkingDirectory $repo -WindowStyle Hidden `
    -RedirectStandardOutput (Join-Path $env:USERPROFILE '.openjarvis\hub.log') `
    -RedirectStandardError (Join-Path $env:USERPROFILE '.openjarvis\hub-erros.log')
} else {
  Start-Process -FilePath (Join-Path $PSScriptRoot 'iniciar-jarvis.bat') -WorkingDirectory $repo
}
