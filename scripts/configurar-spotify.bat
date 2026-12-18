@echo off
rem OPCIONAL: conecta a API do Spotify para "toca <nome>" ja tocar (precisa de Spotify Premium).
rem Sem isso, o JARVIS ja toca/pausa/pula e mostra o que esta tocando.
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0.."
start "" "https://developer.spotify.com/dashboard"
"%LOCALAPPDATA%\OpenJarvis\src\.venv\Scripts\python.exe" -m hub.musica --configurar
pause
