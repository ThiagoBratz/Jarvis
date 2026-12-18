@echo off
rem Instala no venv do OpenJarvis as bibliotecas extras do JARVIS Hub (agenda, Alexa e voz local).
rem Rode de novo depois de reinstalar/atualizar o OpenJarvis (o uv sync remove pacotes extras).
set PY=%LOCALAPPDATA%\OpenJarvis\src\.venv\Scripts\python.exe
set LOG=%USERPROFILE%\.openjarvis\instalar.txt
set UV=
for %%U in (uv.exe) do set UV=%%~$PATH:U
if not defined UV if exist "%USERPROFILE%\.local\bin\uv.exe" set UV=%USERPROFILE%\.local\bin\uv.exe
if not defined UV if exist "%LOCALAPPDATA%\OpenJarvis\bin\uv.exe" set UV=%LOCALAPPDATA%\OpenJarvis\bin\uv.exe
echo uv: %UV% > "%LOG%"
if defined UV (
  "%UV%" pip install --python "%PY%" icalendar recurring-ical-events cryptography certifi faster-whisper pystray pillow winrt-runtime winrt-Windows.Foundation winrt-Windows.Foundation.Collections winrt-Windows.Media.Control winrt-Windows.Storage.Streams >> "%LOG%" 2>&1
) else (
  "%PY%" -m pip install icalendar recurring-ical-events cryptography certifi faster-whisper pystray pillow winrt-runtime winrt-Windows.Foundation winrt-Windows.Foundation.Collections winrt-Windows.Media.Control winrt-Windows.Storage.Streams >> "%LOG%" 2>&1
)
"%PY%" -c "import icalendar, recurring_ical_events, cryptography.x509.verification, certifi; print('OK: bibliotecas da agenda e da Alexa instaladas')" >> "%LOG%" 2>&1
echo Baixando o modelo de voz (Whisper small, ~250 MB, so na primeira vez)...
"%PY%" -c "from faster_whisper import WhisperModel; WhisperModel('small', device='cpu', compute_type='int8'); print('OK: reconhecimento de voz (Whisper) pronto')" >> "%LOG%" 2>&1
type "%LOG%"
pause
