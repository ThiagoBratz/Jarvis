"""Rota da Alexa: "Alexa, pede pro Jarvis ...".

Este é um app FastAPI SEPARADO do Hub, que roda em 127.0.0.1:8081. O túnel
(ngrok) aponta só para esta porta, então pela internet só existe a rota
POST /alexa. A tela, os dados (/api/...) e a documentação automática do
FastAPI continuam só no PC, na porta 8080.

Cada pedido passa por 3 conferências antes de ser respondido:
1. assinatura da Amazon (hub/verificacao.py)
2. ID da skill igual ao de ~/.openjarvis/connectors/alexa.json
3. (opcional) ID do usuário igual ao do alexa.json

Etapa 3.2: a skill da Alexa agora roda na nuvem (alexa_nuvem/, funciona com
o PC desligado). Esta rota /alexa continua aqui como reserva (e para os
testes), e a rota POST /ponte recebe da nuvem os recados para o monitor.

Respostas:
- agenda, clima, e-mail, notícias, resumo do dia: montados com os dados reais
  (hub/frases.py), sem IA. Se a tela do monitor estiver aberta, ela mostra a
  cena correspondente (clima, agenda...) enquanto a Alexa fala
- "bom dia": acende o briefing na tela do monitor
- "Alexa, abre o Jarvis": modo conversa. A sessão fica aberta depois de
  cada resposta, para pedir outra coisa sem repetir "Alexa, pede pro Jarvis"
- pergunta livre: vai para a IA local do OpenJarvis (sem ferramentas)
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import datetime
from typing import Any

from fastapi import FastAPI, HTTPException, Request

from hub import app as hub
from hub import comandos, eventos, frases, ia, tela, verificacao

log = logging.getLogger("uvicorn.error")  # aparece no hub.log

app = FastAPI(title="JARVIS - Alexa", docs_url=None, redoc_url=None, openapi_url=None)

VERIFICAR_ASSINATURA = True  # só os testes desligam isso, dentro do próprio processo
LIMITE_IA_SEGUNDOS = 5.5     # a Alexa desiste se a resposta demorar mais de 8 s
LIMITE_DADOS_SEGUNDOS = 4.0
TAMANHO_MAXIMO = 64 * 1024
TITULO_CARD = "J.A.R.V.I.S."



def config_alexa() -> dict:
    return hub._ler_conector("alexa.json") or {}


# ------------------------------------------------------------- respostas
def resposta(texto: str, fim: bool = True, reprompt: str | None = None, card: bool = True,
             titulo: str = TITULO_CARD) -> dict:
    """Monta a resposta no formato da Alexa.

    Obs.: o Echo Spot (2024) não aceita telas próprias de skill (APL). Na tela
    redonda ele mostra o ÍCONE da skill (o orbe azul, alexa/icone-512.png) e
    o título do card. Por isso o título leva o resumo.
    """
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


def mostrar_no_monitor(cena: str, **dados) -> None:
    """Se a tela do JARVIS estiver aberta, ela mostra a cena (sem falar: quem fala é a Alexa)."""
    if eventos.tela_aberta():
        eventos.publicar("cena", nome=cena, **dados)


def _valor_slot(intent: dict, nome: str) -> str:
    return str(((intent.get("slots") or {}).get(nome) or {}).get("value") or "").strip()


# ----------------------------------------------------------- intenções
def _dia_do_slot(valor: str) -> str:
    """O slot "dia" é AMAZON.DATE: a Alexa já manda a data ("2026-12-20" para
    "domingo"), ou "2026-W51-WE" para "fim de semana". Devolve "hoje", "amanha" ou a data."""
    from datetime import date, timedelta

    valor = (valor or "").strip()
    hoje = date.today()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", valor):
        alvo = date.fromisoformat(valor)
    elif valor.endswith("-WE"):                       # fim de semana -> sábado
        alvo = hoje + timedelta(days=(5 - hoje.weekday()) % 7)
    elif valor:
        return comandos.dia_pedido(valor)              # texto ("amanhã", "domingo")
    else:
        return "hoje"
    if alvo <= hoje:
        return "hoje"
    return "amanha" if alvo == hoje + timedelta(days=1) else alvo.isoformat()


async def agenda(intent: dict) -> dict:
    dia = _dia_do_slot(_valor_slot(intent, "dia"))
    dados = await _com_limite(hub.agenda())
    if not dados:
        return resposta("Não consegui abrir sua agenda agora. Tenta de novo daqui a pouco.")
    if not dados.get("configurado"):
        return resposta("A agenda ainda não está configurada no JARVIS.")
    mostrar_no_monitor("agenda", dia=dia)
    return resposta(frases.frase_agenda(dados, dia), titulo=frases.titulo_agenda(dados, dia))


async def clima(intent: dict) -> dict:
    dados = await _com_limite(hub.clima())
    if not dados:
        return resposta("Não consegui ver o clima agora. Tenta de novo daqui a pouco.")
    if not dados.get("configurado"):
        return resposta("O clima ainda não está configurado no JARVIS.")
    mostrar_no_monitor("clima")
    return resposta(frases.frase_clima(dados), titulo=frases.titulo_clima(dados))


async def hora(intent: dict) -> dict:
    texto = frases.frase_hora()                    # relógio do PC, nunca a IA
    mostrar_no_monitor("resposta", pergunta="Que horas são?", texto=texto)
    return resposta(texto, titulo=datetime.now().strftime("%H:%M"))


async def data(intent: dict) -> dict:
    texto = frases.frase_data()
    mostrar_no_monitor("resposta", pergunta="Que dia é hoje?", texto=texto)
    return resposta(texto, titulo=datetime.now().strftime("%d/%m/%Y"))


async def email(intent: dict) -> dict:
    dados = await _com_limite(hub.caixa_de_email(), 6.0)
    if not dados:
        return resposta("Não consegui abrir seu e-mail agora. Tenta de novo daqui a pouco.")
    if not dados.get("configurado"):
        return resposta("O e-mail ainda não está configurado no JARVIS.")
    mostrar_no_monitor("email")
    return resposta(frases.frase_email(dados), titulo=frases.titulo_email(dados))


async def noticias(intent: dict) -> dict:
    dados = await _com_limite(hub.noticias(), 7.0)
    lista = (dados or {}).get("noticias", [])
    if not lista:
        return resposta("Não consegui buscar as notícias agora.")
    mostrar_no_monitor("noticias")
    return resposta(frases.frase_noticias(lista, 3), titulo=frases.titulo_noticias(lista))


async def resumo_do_dia(intent: dict) -> dict:
    c, a, e, n = await asyncio.gather(
        _com_limite(hub.clima()), _com_limite(hub.agenda()), _com_limite(hub.caixa_de_email()),
        _com_limite(hub.noticias())
    )
    partes = [f"{frases.saudacao()}, Thiago."]
    if c and c.get("configurado"):
        partes.append(frases.frase_clima(c))
    if a and a.get("configurado"):
        partes.append(frases.frase_agenda(a, "hoje"))
    if e and e.get("configurado"):
        partes.append(frases.frase_email(e))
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


# --- pergunta livre (IA local, hub/ia.py). Uma pergunta por vez, porque a GPU é pequena.
_pendente: dict | None = None  # {"pergunta": str, "tarefa": asyncio.Task}


def limpar_texto_ia(texto: str) -> str:
    return ia.limpar(texto) or "Fiquei sem resposta pra essa."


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
    pergunta_feita = _pendente["pergunta"]
    _pendente = None
    texto = limpar_texto_ia(texto)
    mostrar_no_monitor("resposta", pergunta=pergunta_feita, texto=texto)
    return resposta(texto)


# Intenções "PerguntaQuemIntent", "PerguntaOQueIntent"...: a Alexa tira a palavra
# do começo ("quem") e manda só o resto ("pintou a Mona Lisa"), então ela volta aqui.
PALAVRA_DA_PERGUNTA = {
    "PerguntaQuemIntent": "quem", "PerguntaOQueIntent": "o que", "PerguntaQualIntent": "qual",
    "PerguntaQuandoIntent": "quando", "PerguntaOndeIntent": "onde", "PerguntaComoIntent": "como",
    "PerguntaPorQueIntent": "por que", "PerguntaQuantoIntent": "quanto",
}


async def pergunta(intent: dict) -> dict:
    global _pendente
    texto = _valor_slot(intent, "pergunta")
    palavra = PALAVRA_DA_PERGUNTA.get(intent.get("name", ""))
    if texto and palavra:
        texto = f"{palavra} {texto}"
    # Princípio do projeto: agenda, clima, e-mail e notícias vêm dos dados, nunca da IA.
    # A mesma regra do microfone da tela (hub/comandos.py) decide para onde vai.
    if texto:
        acao = comandos.classificar(texto)
        if acao == "hora":
            return await hora(intent)
        if acao == "data":
            return await data(intent)
        if acao == "agenda":
            return await agenda({"slots": {"dia": {"value": comandos.dia_pedido(texto)}}})
        if acao == "clima":
            return await clima(intent)
        if acao == "email":
            return await email(intent)
        if acao == "noticias":
            return await noticias(intent)
    if not texto:
        return resposta("Qual é a pergunta?", fim=False, reprompt="Pode perguntar.", card=False)
    if _pendente and not _pendente["tarefa"].done():
        return resposta("Ainda tô terminando a pergunta anterior. Diz sim pra ouvir a resposta.",
                        fim=False, reprompt="Quer a resposta? Diz sim.", card=False)
    _pendente = {"pergunta": texto, "tarefa": asyncio.create_task(
        asyncio.to_thread(ia.perguntar, ia.PROMPT_PERGUNTA.format(pergunta=texto)))}
    return await _esperar_resposta(LIMITE_IA_SEGUNDOS)


async def resposta_pendente(intent: dict) -> dict:
    if not _pendente:
        return resposta("Não tenho nenhuma resposta esperando.")
    return await _esperar_resposta(LIMITE_IA_SEGUNDOS)


async def nao(intent: dict) -> dict:
    return resposta("Beleza.", card=False)


async def ajuda(intent: dict) -> dict:
    return resposta(
        "Você pode pedir: o que eu tenho hoje, como tá o tempo, meus e-mails, as notícias, "
        "resumo do dia, bom dia pra ligar o monitor, ou fazer uma pergunta começando com "
        "quem, o que, qual, como ou me diz. O que vai ser?", fim=False, reprompt="O que você quer saber?")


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
    "EmailIntent": email,
    "HoraIntent": hora,
    "DataIntent": data,
    "NoticiasIntent": noticias,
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


# Intenções que encerram a conversa mesmo no modo conversa
ENCERRAM = {"AMAZON.StopIntent", "AMAZON.CancelIntent", "AMAZON.NavigateHomeIntent", "AMAZON.NoIntent"}


async def chamar_jarvis() -> dict:
    """ "Alexa, abre o Jarvis": abre o modo conversa e
    acende o orbe no monitor, já esperando o pedido."""
    mostrar_no_monitor("chamado")
    corpo = resposta("Pois não, Thiago?", fim=False, card=True, titulo="Jarvis ouvindo",
                     reprompt="Pode pedir: agenda, clima, e-mails, notícias ou uma pergunta.")
    corpo["sessionAttributes"] = {"conversa": True}
    return corpo


async def responder(dados: dict) -> dict:
    pedido = dados.get("request", {})
    tipo = pedido.get("type")
    if tipo == "LaunchRequest":
        return await chamar_jarvis()
    if tipo == "IntentRequest":
        intent = pedido.get("intent", {})
        nome = intent.get("name")
        acao = INTENCOES.get(nome, nao_entendi)
        log.info("Alexa: %s", nome)
        corpo = await acao(intent)
        # Modo conversa: a sessão continua aberta depois da resposta (a Alexa
        # fica ouvindo alguns segundos; se ninguém falar, ela fecha sozinha).
        atributos = dados.get("session", {}).get("attributes") or {}
        if atributos.get("conversa") and nome not in ENCERRAM:
            corpo["response"]["shouldEndSession"] = False
            corpo["sessionAttributes"] = {"conversa": True}
        elif nome in ENCERRAM and eventos.tela_aberta():
            eventos.publicar("cena", nome="inicio")
        return corpo
    return {"version": "1.0", "response": {}}  # SessionEndedRequest e outros


# ---------------------------------------------------------------- ponte
# Etapa 3.2: a Alexa passou a responder da nuvem (alexa_nuvem/). Quando o PC
# está ligado, a Lambda manda para cá recados curtos para a tela do monitor.
# Só aceita estes recados fixos (não executa nada) e exige o token secreto
# "ponte_token" do alexa.json, que o empacotador também grava na Lambda.
CENAS_DA_PONTE = {"agenda", "clima", "email", "noticias", "resposta", "chamado", "inicio"}


@app.post("/ponte")
async def rota_ponte(request: Request) -> dict:
    import hmac

    token = str(config_alexa().get("ponte_token", ""))
    recebido = request.headers.get("x-jarvis-token", "")
    if not token or not hmac.compare_digest(recebido.encode(), token.encode()):
        raise HTTPException(403, "Token inválido")
    corpo = await request.body()
    if len(corpo) > 8 * 1024:
        raise HTTPException(413, "Recado grande demais")
    try:
        recado = json.loads(corpo)
        tipo, dados = str(recado.get("tipo", "")), dict(recado.get("dados") or {})
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(400, "Recado inválido") from None

    if tipo == "bom_dia":
        aberta = eventos.tela_aberta()
        eventos.publicar("bom_dia")
        if not aberta:
            await asyncio.to_thread(tela.abrir_tela)  # a tela abre e lê o recado ao carregar
        log.info("Ponte: bom dia (tela %s)", "aberta" if aberta else "abrindo")
        return {"ok": True, "tela_aberta": aberta}
    if tipo == "cena":
        nome = str(dados.pop("nome", ""))
        if nome not in CENAS_DA_PONTE:
            raise HTTPException(400, "Cena desconhecida")
        limpos = {k: str(v)[:500] for k, v in dados.items() if k in ("dia", "pergunta", "texto")}
        mostrar_no_monitor(nome, **limpos)
        return {"ok": True, "tela_aberta": eventos.tela_aberta()}
    raise HTTPException(400, "Recado desconhecido")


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
