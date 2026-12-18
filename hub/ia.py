"""IA local (Ollama, via OpenJarvis) compartilhada pela Alexa, pela voz da tela
e pelo resumo dos e-mails.

A GPU é pequena (GTX 1050 Ti, 4 GB), então só uma pergunta roda por vez: quem
chegar depois espera na fila (_trava).
"""

from __future__ import annotations

import re
import threading

_jarvis = None
_trava = threading.Lock()


def perguntar(prompt: str, max_tokens: int = 160, temperatura: float = 0.4) -> str:
    """Manda o texto para a IA em modo direto (sem ferramentas) e devolve a resposta crua."""
    global _jarvis
    with _trava:
        if _jarvis is None:
            from openjarvis.sdk import Jarvis

            _jarvis = Jarvis()
        # Sem "agent" = modo direto: a IA só responde texto, não usa ferramentas.
        return _jarvis.ask(prompt, context=False, max_tokens=max_tokens, temperature=temperatura)


def limpar(texto: str, limite: int = 500) -> str:
    """Tira o raciocínio (<think>), markdown e espaços sobrando; corta no fim de uma frase."""
    texto = re.sub(r"<think>.*?</think>", " ", texto or "", flags=re.S)
    texto = re.sub(r"<think>.*", " ", texto, flags=re.S)  # raciocínio cortado no meio
    texto = re.sub(r"[*#`_>|]", " ", texto)
    texto = re.sub(r"\s+", " ", texto).strip()
    texto = re.sub(r"\s+([,.!?;:])", r"\1", texto)
    if len(texto) > limite:
        corte = texto[:limite]
        texto = corte[: corte.rfind(".") + 1] or corte
    return texto


PROMPT_PERGUNTA = (
    "Você é o JARVIS, assistente pessoal do Thiago. Responda em português do Brasil, "
    "de forma informal e direta, em no máximo duas frases curtas. Responda só o que foi "
    "perguntado, sem comentar outros assuntos e sem terminar com perguntas ou ofertas de "
    "ajuda. Sem listas, sem markdown e sem emojis, "
    "porque a resposta vai ser falada. Se não souber a resposta, diga que não sabe em vez "
    "de inventar.\n\nPergunta: {pergunta}"
)


def responder_pergunta(pergunta: str) -> str:
    return limpar(perguntar(PROMPT_PERGUNTA.format(pergunta=pergunta))) or "Fiquei sem resposta pra essa."
