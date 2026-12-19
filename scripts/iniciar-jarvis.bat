@echo off
rem Abre o JARVIS: liga o icone da bandeja (que liga o Hub escondido, sem janela preta)
rem e abre a tela. Se ja estiver tudo ligado, so traz a tela para a frente.
rem Para ver erros numa janela: iniciar-jarvis-console.bat (log: %USERPROFILE%\.openjarvis\hub.log)
cd /d "%~dp0.."
start "" "%LOCALAPPDATA%\OpenJarvis\src\.venv\Scripts\pythonw.exe" -m hub.bandeja --abrir
