"""Ponte até o PC: avisa a tela do JARVIS quando o PC estiver ligado.

A Alexa agora responde da nuvem, mas o monitor continua no PC. Quando o PC
está ligado (JARVIS Hub + ngrok rodando), a Lambda manda um recado curto para
https://<seu-dominio-ngrok>/ponte e a tela mostra a cena (clima, agenda...) ou
começa o briefing do "bom dia".

Se o PC estiver desligado, o ngrok responde com erro em milissegundos (ou o
pedido estoura o tempo curto daqui) e a Alexa segue respondendo sozinha.
Isso é o "fallback gracioso": a ponte nunca derruba a resposta.

Segurança: o recado leva um token secreto (X-Jarvis-Token) que só a Lambda e
o PC conhecem. E a rota /ponte do PC só aceita meia dúzia de recados fixos:
não executa nada, só acende cenas na tela.
"""

from __future__ import annotations

import json
import urllib.request

TIMEOUT_PADRAO = 1.5


def enviar(cfg: dict, tipo: str, timeout: float = TIMEOUT_PADRAO, **dados) -> dict | None:
    """Manda o recado. Devolve a resposta do PC ({"ok": True, "tela_aberta": ...}) ou None se o PC não respondeu."""
    url, token = str(cfg.get("url", "")).strip(), str(cfg.get("token", "")).strip()
    if not url.startswith("https://") or not token:
        return None
    corpo = json.dumps({"tipo": tipo, "dados": dados}).encode()
    pedido = urllib.request.Request(url, data=corpo, method="POST", headers={
        "Content-Type": "application/json",
        "X-Jarvis-Token": token,
        "ngrok-skip-browser-warning": "1",   # sem a página de aviso do ngrok grátis
        "User-Agent": "JARVIS-Alexa/3.2",
    })
    try:
        with urllib.request.urlopen(pedido, timeout=timeout) as resp:
            resposta = json.loads(resp.read() or b"{}")
            return resposta if resposta.get("ok") else None
    except Exception:  # noqa: BLE001 - PC desligado, túnel fora, resposta estranha: tanto faz, segue sem
        return None
