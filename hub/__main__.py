"""Inicia o JARVIS: Hub (tela + dados), rota da Alexa e o túnel.

Uso (de dentro da pasta do repo, com o Python do venv do OpenJarvis):
    python -m hub                 # tudo + navegador em tela cheia
    python -m hub --sem-navegador # sem abrir a tela
    python -m hub --sem-tunel     # sem ligar o ngrok

Portas (todas só em 127.0.0.1, nada aberto na rede):
    8080  Hub: tela e /api/...           -> só este PC
    8081  Alexa: só POST /alexa          -> é a única porta que o túnel expõe
"""

import asyncio
import atexit
import json
import os
import shutil
import subprocess
import sys
import threading

import uvicorn

from hub.tela import HOST, PORTA, abrir_tela

PORTA_ALEXA = 8081
PASTA = os.path.join(os.path.expanduser("~"), ".openjarvis")


def iniciar_tunel():
    """Liga o ngrok apontando só para a porta da Alexa (se estiver configurado)."""
    try:
        with open(os.path.join(PASTA, "connectors", "alexa.json"), encoding="utf-8-sig") as arq:
            dominio = json.load(arq).get("ngrok_dominio", "").strip()
    except (OSError, ValueError):
        dominio = ""
    ngrok = os.path.join(PASTA, "bin", "ngrok.exe")  # copiado por preparar-ngrok
    if not os.path.exists(ngrok):
        ngrok = shutil.which("ngrok") or ngrok
    if not dominio or not os.path.exists(ngrok):
        print("Túnel desligado (falta ngrok_dominio no alexa.json ou o ngrok).", flush=True)
        return None
    log = open(os.path.join(PASTA, "ngrok.log"), "w", encoding="utf-8")
    proc = subprocess.Popen(
        [ngrok, "http", f"--url=https://{dominio}", str(PORTA_ALEXA), "--log=stdout"],
        stdout=log, stderr=subprocess.STDOUT,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    atexit.register(proc.terminate)
    print(f"Túnel: https://{dominio}/alexa -> 127.0.0.1:{PORTA_ALEXA}", flush=True)
    return proc


async def rodar() -> None:
    hub = uvicorn.Server(uvicorn.Config("hub.app:app", host=HOST, port=PORTA, log_level="info"))
    alexa = uvicorn.Server(uvicorn.Config("hub.alexa:app", host=HOST, port=PORTA_ALEXA, log_level="info"))
    await asyncio.gather(hub.serve(), alexa.serve())


if __name__ == "__main__":
    if "--sem-tunel" not in sys.argv:
        iniciar_tunel()
    if "--sem-navegador" not in sys.argv:
        threading.Timer(3, abrir_tela).start()
    asyncio.run(rodar())
