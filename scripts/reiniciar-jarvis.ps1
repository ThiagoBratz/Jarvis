# Fecha o JARVIS Hub e a tela cheia (só os processos do JARVIS) e liga de novo.
$hub = Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
  Where-Object { $_.CommandLine -like '*-m hub*' }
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
Start-Process -FilePath (Join-Path $PSScriptRoot 'iniciar-jarvis.bat') -WorkingDirectory (Split-Path $PSScriptRoot)
