@echo off
rem Etapa 3.3: instala o que falta, cria o icone da bandeja + atalhos, liga o JARVIS
rem escondido (sem janela preta), abre a tela e roda os testes.
rem Resultados em resultados-testes\etapa33.txt
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
cd /d "%~dp0.."
if not exist resultados-testes mkdir resultados-testes
del /q resultados-testes\etapa33-fim.txt 2>nul
set PY=%LOCALAPPDATA%\OpenJarvis\src\.venv\Scripts\python.exe
set LOG=resultados-testes\etapa33.txt
echo === ETAPA 3.3 %date% %time% === > "%LOG%"
echo [1/4] Instalando pystray, pillow e winrt...
call "%~dp0instalar-extras.bat" >> "%LOG%" 2>&1
echo [2/4] Reiniciando o JARVIS escondido (sem janela preta), com o codigo novo...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0reiniciar-jarvis.ps1" -Escondido
echo [3/4] Criando o icone da bandeja e os atalhos...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0instalar-atalho.ps1"
rem espera o Hub subir (o Whisper demora um pouco)
timeout /t 35 /nobreak >nul
echo [4/4] Testes...
call "%~dp0testar-etapa33.bat" --sem-reiniciar
echo FIM > resultados-testes\etapa33-fim.txt
