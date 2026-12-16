"""Recados do servidor para a tela (por exemplo, "bom dia" pedido pela Alexa).

A tela pergunta a cada 2 segundos se tem recado novo (/api/eventos). Assim o
servidor sabe também se a tela está aberta: se ela não perguntou nos últimos
segundos, está fechada.
"""

from __future__ import annotations

import threading
import time

VALIDADE_SEGUNDOS = 60  # recado não lido em 1 minuto é descartado

_trava = threading.Lock()
_eventos: list[dict] = []
_ultimo_contato = 0.0


def publicar(tipo: str, **dados) -> None:
    with _trava:
        _eventos.append({"tipo": tipo, "momento": time.time(), **dados})


def consumir() -> list[dict]:
    """Chamado pela tela: devolve os recados válidos e esvazia a fila."""
    global _ultimo_contato
    with _trava:
        _ultimo_contato = time.time()
        validos = [e for e in _eventos if time.time() - e["momento"] < VALIDADE_SEGUNDOS]
        _eventos.clear()
    return validos


def tela_aberta(segundos: float = 8) -> bool:
    return time.time() - _ultimo_contato < segundos
