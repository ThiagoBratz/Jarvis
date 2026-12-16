"""Inicia o JARVIS Hub e abre a tela em tela cheia.

Uso (de dentro da pasta do repo, com o Python do venv do OpenJarvis):
    python -m hub                 # servidor + navegador em tela cheia
    python -m hub --sem-navegador # só o servidor
"""

import os
import shutil
import subprocess
import sys
import threading
import webbrowser

import uvicorn

HOST, PORTA = "127.0.0.1", 8080  # só este PC acessa (nada exposto na rede)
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


if __name__ == "__main__":
    if "--sem-navegador" not in sys.argv:
        threading.Timer(3, abrir_tela).start()
    uvicorn.run("hub.app:app", host=HOST, port=PORTA, log_level="info")
