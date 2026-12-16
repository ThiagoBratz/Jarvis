"""Abre a tela do JARVIS no Edge em tela cheia (modo quiosque)."""

import os
import shutil
import subprocess
import webbrowser

HOST, PORTA = "127.0.0.1", 8080  # só este PC acessa a tela
URL = f"http://{HOST}:{PORTA}"


def abrir_tela() -> None:
    edge = shutil.which("msedge") or os.path.expandvars(
        r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"
    )
    if os.path.exists(edge):
        perfil = os.path.expandvars(r"%LOCALAPPDATA%\JarvisTela")
        subprocess.Popen([
            edge, "--kiosk", URL, "--edge-kiosk-type=fullscreen",
            "--no-first-run", "--autoplay-policy=no-user-gesture-required",
            f"--user-data-dir={perfil}",
        ])
    else:
        webbrowser.open(URL)
