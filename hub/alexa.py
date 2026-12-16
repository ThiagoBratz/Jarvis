"""Rota da Alexa: "Alexa, pede pro Jarvis ...".

Este é um app FastAPI SEPARADO do Hub, que roda em 127.0.0.1:8081. O túnel
(ngrok) aponta só para esta porta, então pela internet só existe a rota
POST /alexa. A tela, os dados (/api/...) e a documentação automática do
FastAPI continuam só no PC, na porta 8080.

Cada pedido passa por 3 conferências antes de ser respondido:
1. assinatura da Amazon (hub/verificacao.py)
2. ID da skill igual ao de ~/.openjarvis/connectors/alexa.json
3. (opcional) ID do usuário igual ao do alexa.json

Respostas:
- agenda, clima, resumo do dia: montados com os dados reais (hub/frases.py), sem IA
- "bom dia": acende o briefing na tela do monitor
- pergunta livre: vai para a IA local do OpenJarvis (sem ferramentas)
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import threading
from typing import Any

from fastapi import FastAPI, HTTPException, Request

from hub import app as hub
from hub import eventos, frases, tela, verificacao

log = logging.getLogger("uvicorn.error")  # aparece no hub.log

app = FastAPI(title="JARVIS - Alexa", docs_url=None, redoc_url=None, openapi_url=None)

VERIFICAR_ASSINATURA = True  # só os testes desligam isso, dentro do próprio processo
LIMITE_IA_SEGUNDOS = 5.5     # a Alexa desiste se a resposta demorar mais de 8 s
LIMITE_DADOS_SEGUNDOS = 4.0
TAMANHO_MAXIMO = 64 * 1024
TITULO_CARD = "J.A.R.V.I.S."

PROMPT_IA = (
    "Você é o JARVIS, assistente pessoal do Thiago. Responda em português do Brasil, "
    "de forma informal e direta, em no máximo duas frases curtas. Sem listas, sem "
    "markdown e sem emojis, porque a resposta vai ser falada pela Alexa. Se a pergunta "
    "depender da agenda, do clima ou de dados pessoais do Thiago, diga que não tem esse "
    "dado em vez de inventar.\n\nPergunta: {pergunta}"
)


def config_alexa() -> dict:
    return hub._ler_conector("alexa.json") or {}


# ------------------------------------------------------------- respostas
def resposta(texto: str, fim: bool = True, reprompt: str | None = None, card: bool = True,
             titulo: str = TITULO_CARD) -> dict:
    corpo: dict[str, Any] = {
        "outputSpeech": {"type": "PlainText", "text": texto},
        "shouldEndSession": fim,
    }
    if card:  # aparece na tela do Echo Spot e no app da Alexa
        # O Echo Spot (2024) mostra só o TÍTULO do card na tela redonda, então o
        # título leva o resumo (ex.: "30° · nuvens dispersas") e o texto vai no app.
        corpo["card"] = {"type": "Simple", "title": titulo[:40], "content": texto}
    if reprompt:
        corpo["reprompt"] = {"outputSpeech": {"type": "PlainText", "text": reprompt}}
    return {"version": "1.0", "response": corpo}


async def _com_limite(corotina, segundos: float = LIMITE_DADOS_SEGUNDOS):
    """Busca um dado do Hub; se demorar ou der erro, devolve None."""
    try:
        return await asyncio.wait_for(corotina, segundos)
    except Exception as erro:  # noqa: BLE001
        log.warning("Alexa: dado indisponível (%s)", type(erro).__name__)
        return None


def _valor_slot(intent: dict, nome: str) -> str:
    return str(((intent.get("slots") or {}).get(nome) or {}).get("value") or "").strip()


# ----------------------------------------------------------- intenções
async def agenda(intent: dict) -> dict:
    dia = "amanha" if "amanh" in _valor_slot(intent, "dia").lower() else "hoje"
    dados = await _com_limite(hub.agenda())
    if not dados:
        return resposta("Não consegui abrir sua agenda agora. Tenta de novo daqui a pouco.")
    if not dados.get("configurado"):
        return resposta("A agenda ainda não está configurada no JARVIS.")
    return resposta(frases.frase_agenda(dados, dia), titulo=frases.titulo_agenda(dados, dia))


async def clima(intent: dict) -> dict:
    dados = await _com_limite(hub.clima())
    if not dados:
        return resposta("Não consegui ver o clima agora. Tenta de novo daqui a pouco.")
    if not dados.get("configurado"):
        return resposta("O clima ainda não está configurado no JARVIS.")
    return resposta(frases.frase_clima(dados), titulo=frases.titulo_clima(dados))


async def resumo_do_dia(intent: dict) -> dict:
    c, a, n = await asyncio.gather(
        _com_limite(hub.clima()), _com_limite(hub.agenda()), _com_limite(hub.noticias())
    )
    partes = [f"{frases.saudacao()}, Thiago."]
    if c and c.get("configurado"):
        partes.append(frases.frase_clima(c))
    if a and a.get("configurado"):
        partes.append(frases.frase_agenda(a, "hoje"))
    if n:
        partes.append(frases.frase_noticias(n.get("noticias", [])))
    titulo = frases.titulo_clima(c) if c and c.get("configurado") else TITULO_CARD
    return resposta(" ".join(p for p in partes if p), titulo=titulo)


async def bom_dia(intent: dict) -> dict:
    eventos.publicar("bom_dia")
    if eventos.tela_aberta():
        return resposta(f"{frases.saudacao()}, Thiago! Começando o briefing no monitor.",
                        titulo="Briefing no monitor")
    await asyncio.to_thread(tela.abrir_tela)  # a tela abre e lê o recado ao carregar
    return resposta(f"{frases.saudacao()}, Thiago! Abrindo o JARVIS no monitor.",
                    titulo="Abrindo no monitor")


# --- pergunta livre (IA local). Uma pergunta por vez, porque a GPU é pequena.
_jarvis = None
_trava_ia = threading.Lock()
_pendente: dict | None = None  # {"pergunta": str, "tarefa": asyncio.Task}


def _perguntar_ia(pergunta: str) -> str:
    global _jarvis
    with _trava_ia:
        if _jarvis is None:
            from openjarvis.sdk import Jarvis

            _jarvis = Jarvis()
        # Sem "agent" = modo direto: a IA só responde texto, não usa ferramentas.
        return _jarvis.ask(PROMPT_IA.format(pergunta=pergunta), context=False,
                           max_tokens=160, temperature=0.4)


def limpar_texto_ia(texto: str) -> str:
    texto = re.sub(r"<think>.*?</think>", " ", texto or "", flags=re.S)
    texto = re.sub(r"[*#`_>|]", " ", texto)
    texto = re.sub(r"\s+", " ", texto).strip()
    texto = re.sub(r"\s+([,.!?;:])", r"\1", texto)
    if len(texto) > 500:
        corte = texto[:500]
        texto = corte[: corte.rfind(".") + 1] or corte
    return texto or "Fiquei sem resposta pra essa."


async def _esperar_resposta(limite: float) -> dict:
    global _pendente
    tarefa = _pendente["tarefa"]
    try:
        texto = await asyncio.wait_for(asyncio.shield(tarefa), limite)
    except asyncio.TimeoutError:
        return resposta("Ainda tô pensando. Quer que eu fale quando terminar?", fim=False,
                        reprompt="Quer a resposta? É só dizer sim.", card=False)
    except Exception as erro:  # noqa: BLE001
        log.warning("Alexa: erro na IA: %s", erro)
        _pendente = None
        return resposta("Deu erro na IA aqui no PC. Confere se o Ollama está ligado.")
    _pendente = None
    return resposta(limpar_texto_ia(texto))


# Intenções "PerguntaQuemIntent", "PerguntaOQueIntent"...: a Alexa tira a palavra
# do começo ("quem") e manda só o resto ("pintou a Mona Lisa"), então ela volta aqui.
PALAVRA_DA_PERGUNTA = {
    "PerguntaQuemIntent": "quem", "PerguntaOQueIntent": "o que", "PerguntaQualIntent": "qual",
    "PerguntaQuandoIntent": "quando", "PerguntaOndeIntent": "onde", "PerguntaComoIntent": "como",
    "PerguntaPorQueIntent": "por que", "PerguntaQuantoIntent": "quanto",
}
SOBRE_AGENDA = re.compile(r"\b(agenda|compromissos?|tenho (hoje|amanh[ãa]|pra fazer))\b", re.I)
SOBRE_CLIMA = re.compile(r"\b(o tempo|clima|chover|chuva|temperatura|frio|calor)\b", re.I)


async def pergunta(intent: dict) -> dict:
    global _pendente
    texto = _valor_slot(intent, "pergunta")
    palavra = PALAVRA_DA_PERGUNTA.get(intent.get("name", ""))
    if texto and palavra:
        texto = f"{palavra} {texto}"
    # Princípio do projeto: agenda e clima vêm dos dados, nunca da IA
    if texto and SOBRE_AGENDA.search(texto):
        return await agenda({"slots": {"dia": {"value": "amanhã" if "amanh" in texto.lower() else "hoje"}}})
    if texto and SOBRE_CLIMA.search(texto):
        return await clima(intent)
    if not texto:
        return resposta("Qual é a pergunta?", fim=False, reprompt="Pode perguntar.", card=False)
    if _pendente and not _pendente["tarefa"].done():
        return resposta("Ainda tô terminando a pergunta anterior. Diz sim pra ouvir a resposta.",
                        fim=False, reprompt="Quer a resposta? Diz sim.", card=False)
    _pendente = {"pergunta": texto, "tarefa": asyncio.create_task(asyncio.to_thread(_perguntar_ia, texto))}
    return await _esperar_resposta(LIMITE_IA_SEGUNDOS)


async def resposta_pendente(intent: dict) -> dict:
    if not _pendente:
        return resposta("Não tenho nenhuma resposta esperando.")
    return await _esperar_resposta(LIMITE_IA_SEGUNDOS)


async def nao(intent: dict) -> dict:
    return resposta("Beleza.", card=False)


async def ajuda(intent: dict) -> dict:
    return resposta(
        "Você pode pedir: o que eu tenho hoje, o que eu tenho amanhã, como tá o tempo, "
        "resumo do dia, bom dia pra ligar o monitor, ou me diz seguido de uma pergunta. "
        "O que vai ser?", fim=False, reprompt="O que você quer saber?")


async def parar(intent: dict) -> dict:
    return resposta("Falou!", card=False)


async def nao_entendi(intent: dict) -> dict:
    # Na pergunta direta ("Alexa, pede pro Jarvis quem...") a Alexa às vezes não pega a
    # frase livre. Com a sessão aberta, a segunda tentativa costuma funcionar.
    return resposta("Não peguei direito. Pode repetir a pergunta?", fim=False,
                    reprompt="Pode falar a pergunta.", card=False)


INTENCOES = {
    "AgendaIntent": agenda,
    "ClimaIntent": clima,
    "ResumoIntent": resumo_do_dia,
    "BomDiaIntent": bom_dia,
    "PerguntaIntent": pergunta,
    **{nome: pergunta for nome in PALAVRA_DA_PERGUNTA},
    "RespostaPendenteIntent": resposta_pendente,
    "AMAZON.YesIntent": resposta_pendente,
    "AMAZON.NoIntent": nao,
    "AMAZON.HelpIntent": ajuda,
    "AMAZON.StopIntent": parar,
    "AMAZON.CancelIntent": parar,
    "AMAZON.NavigateHomeIntent": parar,
    "AMAZON.FallbackIntent": nao_entendi,
}


async def responder(dados: dict) -> dict:
    pedido = dados.get("request", {})
    tipo = pedido.get("type")
    if tipo == "LaunchRequest":
        return resposta("Fala, Thiago. O que você precisa?", fim=False,
                        reprompt="Pode pedir sua agenda, o clima, o resumo do dia ou fazer uma pergunta.",
                        card=False)
    if tipo == "IntentRequest":
        intent = pedido.get("intent", {})
        acao = INTENCOES.get(intent.get("name"), nao_entendi)
        log.info("Alexa: %s", intent.get("name"))
        return await acao(intent)
    return {"version": "1.0", "response": {}}  # SessionEndedRequest e outros


# ---------------------------------------------------------------- rota
def _ids(dados: dict) -> tuple[str, str]:
    sistema = dados.get("context", {}).get("System", {})
    app_id = (sistema.get("application", {}).get("applicationId")
              or dados.get("session", {}).get("application", {}).get("applicationId", ""))
    usuario = (sistema.get("user", {}).get("userId")
               or dados.get("session", {}).get("user", {}).get("userId", ""))
    return app_id, usuario


@app.post("/alexa")
async def rota_alexa(request: Request) -> dict:
    corpo = await request.body()
    if len(corpo) > TAMANHO_MAXIMO:
        raise HTTPException(413, "Pedido grande demais")
    try:
        dados = json.loads(corpo)
    except ValueError:
        raise HTTPException(400, "Pedido inválido") from None

    if VERIFICAR_ASSINATURA:
        try:
            await verificacao.verificar_pedido(
                request.headers, corpo, dados.get("request", {}).get("timestamp", "")
            )
        except verificacao.AssinaturaInvalida as erro:
            log.warning("Alexa: pedido recusado (%s)", erro)
            raise HTTPException(400, "Assinatura inválida") from None

    cfg = config_alexa()
    app_id, usuario = _ids(dados)
    if not cfg.get("skill_id") or app_id != cfg["skill_id"]:
        log.warning("Alexa: skill desconhecida recusada (%s)", app_id[-12:])
        raise HTTPException(403, "Skill não autorizada")
    if cfg.get("user_id") and usuario != cfg["user_id"]:
        log.warning("Alexa: usuário desconhecido recusado")
        raise HTTPException(403, "Usuário não autorizado")
    if not cfg.get("user_id"):
        log.info("Alexa: user_id para travar no alexa.json: %s", usuario)

    return await responder(dados)
