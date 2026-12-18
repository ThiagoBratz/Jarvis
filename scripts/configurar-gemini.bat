@echo off
rem Grava a chave do Gemini (fora do repositorio) para a Alexa na nuvem.
start "" "https://aistudio.google.com/apikey"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0configurar-gemini.ps1"
pause
