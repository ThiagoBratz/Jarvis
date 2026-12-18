@echo off
rem Etapa 3.3: instala no venv do OpenJarvis o que os recursos novos precisam
rem   pystray + pillow  -> icone na bandeja do Windows
rem   winrt-*           -> "tocando agora" do Spotify pelo controle de midia do Windows
chcp 65001 >nul
set PY=%LOCALAPPDATA%\OpenJarvis\src\.venv\Scripts\python.exe
set LOGX=%USERPROFILE%\.openjarvis\instalar-extras.txt
set PACOTES=pystray pillow winrt-runtime winrt-Windows.Foundation winrt-Windows.Foundation.Collections winrt-Windows.Media.Control winrt-Windows.Storage.Streams
set UV=
for %%U in (uv.exe) do set UV=%%~$PATH:U
if not defined UV if exist "%USERPROFILE%\.local\bin\uv.exe" set UV=%USERPROFILE%\.local\bin\uv.exe
if not defined UV if exist "%LOCALAPPDATA%\OpenJarvis\bin\uv.exe" set UV=%LOCALAPPDATA%\OpenJarvis\bin\uv.exe
echo uv: %UV% > "%LOGX%"
if defined UV (
  "%UV%" pip install --python "%PY%" %PACOTES% >> "%LOGX%" 2>&1
) else (
  "%PY%" -m pip install %PACOTES% >> "%LOGX%" 2>&1
)
"%PY%" -c "import pystray, PIL; print('OK: icone da bandeja (pystray + pillow)')" >> "%LOGX%" 2>&1
"%PY%" -c "from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager; from winrt.windows.storage.streams import DataReader; print('OK: controle de midia do Windows (winrt)')" >> "%LOGX%" 2>&1
type "%LOGX%"
