@echo off
rem Grava o seu bairro (fora do repositorio) para o zoom do escaneio do clima.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0configurar-bairro.ps1"
pause
