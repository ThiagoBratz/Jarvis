@echo off
rem Testa o conector de noticias e gera o briefing do JARVIS.
rem Resultado: %USERPROFILE%\.openjarvis\ultimo-teste.txt
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
set LOG=%USERPROFILE%\.openjarvis\ultimo-teste.txt
set PY=%LOCALAPPDATA%\OpenJarvis\src\.venv\Scripts\python.exe

echo ==== Conector de noticias ==== > "%LOG%"
"%PY%" -c "from openjarvis.connectors.news_rss import NewsRSSConnector as C; c=C(); print('Configurado:', c.is_connected()); docs=list(c.sync()); print('Noticias:', len(docs)); [print('-', d.title) for d in docs[:8]]" >> "%LOG%" 2>&1

echo. >> "%LOG%"
echo ==== Briefing ==== >> "%LOG%"
call "%LOCALAPPDATA%\OpenJarvis\bin\jarvis.cmd" digest --fresh --text-only >> "%LOG%" 2>&1

echo. >> "%LOG%"
echo ==== FIM ==== >> "%LOG%"
type "%LOG%"
pause
