"""IA na nuvem: Gemini (Google AI Studio), chamado direto pela API REST.

Por que REST "na mão" (urllib) e não a biblioteca do Google: o pacote da
Lambda fica pequeno e o deploy mais rápido.

Os nomes dos modelos mudam com frequência. Por isso o script que monta o
pacote (scripts/empacotar_alexa_nuvem.py) pergunta à API, no seu PC, quais
modelos a sua chave pode usar, testa e grava o escolhido em segredos.json. Se
mesmo assim um modelo sumir, aqui tenta o próximo da lista.

"Raciocínio" (thinking) desligado ou no mínimo: a Alexa só espera ~8 s, e
para responder uma pergunta curta não precisa pensar muito. Cada geração do
Gemini liga isso de um jeito (thinkingLevel nos 3.x, thinkingBudget nos 2.5),
então se a API recusar um jeito, tenta o outro.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

API = "https://generativelanguage.googleapis.com/v1beta"
MODELOS_RESERVA = ["gemini-flash-lite-latest", "gemini-flash-latest"]
JEITOS_DE_PENSAR = {  # do mais rápido para o mais compatível
    "level": {"thinkingLevel": "minimal"},
    "budget": {"thinkingBudget": 0},
    "none": None,
}

_funcionou: dict[str, str] = {}  # memória da Lambda "quente": modelo e jeito que deram certo


class ErroGemini(Exception):
    pass


def _chamar(chave: str, modelo: str, prompt: str, max_tokens: int, temperatura: float,
            pensar: str, timeout: float) -> str:
    config: dict = {"maxOutputTokens": max_tokens, "temperature": temperatura}
    if JEITOS_DE_PENSAR[pensar]:
        config["thinkingConfig"] = JEITOS_DE_PENSAR[pensar]
    corpo = json.dumps({"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                        "generationConfig": config}).encode()
    pedido = urllib.request.Request(
        f"{API}/models/{modelo}:generateContent", data=corpo, method="POST",
        headers={"Content-Type": "application/json", "x-goog-api-key": chave},  # chave no cabeçalho, nunca na URL
    )
    with urllib.request.urlopen(pedido, timeout=timeout) as resp:
        dados = json.loads(resp.read())
    partes = (dados.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
    # parts com "thought": true são o raciocínio: não é para falar
    return " ".join(p.get("text", "") for p in partes if not p.get("thought")).strip()


def perguntar(cfg: dict, prompt: str, max_tokens: int = 200, temperatura: float = 0.4,
              timeout: float = 5.5) -> str:
    chave = str(cfg.get("api_key", "")).strip()
    if not chave:
        raise ErroGemini("Gemini não configurado")
    modelos = [m for m in [_funcionou.get("modelo"), cfg.get("modelo"), *MODELOS_RESERVA] if m]
    modelos = list(dict.fromkeys(modelos))  # sem repetir, na ordem
    jeitos = list(dict.fromkeys([_funcionou.get("pensar") or cfg.get("pensar") or "level", "level", "budget", "none"]))
    ultimo_erro = "sem resposta"
    for modelo in modelos:
        for pensar in jeitos:
            try:
                texto = _chamar(chave, modelo, prompt, max_tokens, temperatura, pensar, timeout)
            except urllib.error.HTTPError as erro:
                ultimo_erro = f"HTTP {erro.code}"
                if erro.code == 400:      # esse jeito de pensar não existe nesse modelo: tenta o próximo
                    continue
                if erro.code == 404:      # modelo não existe mais: próximo modelo
                    break
                raise ErroGemini(ultimo_erro) from None  # 429 (cota), 403 (chave)...: não adianta insistir
            except (urllib.error.URLError, TimeoutError, OSError) as erro:
                raise ErroGemini(type(erro).__name__) from None
            _funcionou.update(modelo=modelo, pensar=pensar)
            return texto
    raise ErroGemini(ultimo_erro)
