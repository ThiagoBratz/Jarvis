"""Reconhecimento de voz LOCAL (o microfone da tela) com o Whisper.

Por que local: o reconhecimento de voz embutido no Edge anda instável (erros
de "network"/"not-allowed") e manda o áudio para a Microsoft. Aqui o áudio
nunca sai do PC.

Como funciona:
- A tela grava o microfone já em 16 kHz, mono, e manda os números crus
  (float32) para POST /api/ouvir
- O faster-whisper (modelo "small", em português) transforma em texto na CPU,
  em int8 (rápido e leve). A GPU fica livre para a IA do Ollama
- O modelo (~250 MB) é baixado uma vez só, na primeira vez que o Hub liga,
  e fica guardado em ~/.cache/huggingface
"""

from __future__ import annotations

import logging
import re
import threading

log = logging.getLogger("uvicorn.error")

TAXA = 16000                 # amostras por segundo que a tela manda
MAXIMO_SEGUNDOS = 30
MODELO = "small"
# Ajuda o Whisper com as palavras que mais aparecem nos comandos
DICA = "Jarvis, agenda, clima, previsão do tempo, e-mails, notícias, briefing, bom dia."

_modelo = None
_erro_carga: str | None = None
_trava = threading.Lock()


class VozIndisponivel(Exception):
    """O reconhecimento local não pode ser usado (falta instalar ou falhou ao carregar)."""


def disponivel() -> bool:
    try:
        import faster_whisper  # noqa: F401
    except ImportError:
        return False
    return True


def _carregar():
    global _modelo, _erro_carga
    if _modelo is not None:
        return _modelo
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise VozIndisponivel("Falta instalar o reconhecimento de voz: rode scripts\\instalar-dependencias.bat") from None
    try:
        log.info("Voz: carregando o Whisper '%s' (na primeira vez ele é baixado, ~250 MB)...", MODELO)
        _modelo = WhisperModel(MODELO, device="cpu", compute_type="int8", cpu_threads=4)
        _erro_carga = None
        log.info("Voz: Whisper pronto")
    except Exception as erro:  # noqa: BLE001 - sem internet na 1ª vez, disco cheio...
        _erro_carga = f"{type(erro).__name__}: {erro}"
        raise VozIndisponivel(f"Não consegui carregar o Whisper ({_erro_carga})") from None
    return _modelo


def preparar_em_segundo_plano() -> None:
    """Chamado quando o Hub liga: carrega o modelo antes do primeiro "M"."""
    if not disponivel():
        log.warning("Voz: faster-whisper não instalado (rode scripts\\instalar-dependencias.bat)")
        return

    def trabalho():
        try:
            with _trava:
                _carregar()
        except VozIndisponivel as erro:
            log.warning("Voz: %s", erro)

    threading.Thread(target=trabalho, daemon=True, name="carregar-whisper").start()


def transcrever(pcm: bytes) -> str:
    """Recebe float32 16 kHz mono (bytes) e devolve o texto em português."""
    import numpy as np

    if len(pcm) % 4:
        raise ValueError("áudio em formato inválido")
    audio = np.frombuffer(pcm, dtype=np.float32)
    if audio.size < TAXA * 0.3:          # menos de 0,3 s: não tem o que ouvir
        return ""
    audio = np.clip(audio[: TAXA * MAXIMO_SEGUNDOS], -1.0, 1.0)
    with _trava:                          # um áudio por vez (CPU)
        modelo = _carregar()
        trechos, _info = modelo.transcribe(
            audio, language="pt", beam_size=3, vad_filter=True,
            initial_prompt=DICA, condition_on_previous_text=False,
        )
        texto = " ".join(t.text.strip() for t in trechos).strip()
    texto = re.sub(r"\s+([,.!?;:])", r"\1", texto)
    # O Whisper às vezes "inventa" a própria dica quando só tem silêncio
    if texto.strip(" .").lower() == DICA.strip(" .").lower():
        return ""
    return texto
