"""JARVIS Hub: servidor FastAPI que entrega a tela do orbe e os dados dos cards.

O OpenJarvis é usado como biblioteca (dependência), sem alterar o código dele:
- notícias: conector news_rss do OpenJarvis
- briefing: agente morning_digest e o banco digest.db do OpenJarvis
- clima: chamada direta ao OpenWeatherMap, em °C e português, usando a mesma
  chave que o OpenJarvis lê em ~/.openjarvis/connectors/weather.json
"""

from __future__ import annotations

import asyncio
import html
import json
import logging
import re
import time
from collections import Counter, OrderedDict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from openjarvis.core.paths import get_config_dir

from hub import comandos, correio, eventos, frases, ia, voz

log = logging.getLogger("uvicorn.error")

CONFIG_DIR = get_config_dir()
STATIC_DIR = Path(__file__).parent / "static"
OWM_ATUAL = "https://api.openweathermap.org/data/2.5/weather"
OWM_PREVISAO = "https://api.openweathermap.org/data/2.5/forecast"
OWM_MAPA = "https://tile.openweathermap.org/map/{camada}/{z}/{x}/{y}.png"
CAMADAS_MAPA = {"clouds_new", "precipitation_new"}
NAVEGADOR = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) JARVIS-Hub/3.1"
NOMINATIM = "https://nominatim.openstreetmap.org/search"
DIAS_SEMANA = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]

app = FastAPI(title="JARVIS Hub")

# Cache simples em memória: {nome: (momento, dados)}
_cache: dict[str, tuple[float, Any]] = {}
_lock_briefing = asyncio.Lock()


def _do_cache(nome: str, segundos: int) -> Any | None:
    item = _cache.get(nome)
    if item and time.time() - item[0] < segundos:
        return item[1]
    return None


def _ler_conector(nome_arquivo: str) -> dict | None:
    caminho = CONFIG_DIR / "connectors" / nome_arquivo
    if not caminho.exists():
        return None
    return json.loads(caminho.read_text(encoding="utf-8-sig"))


# ---------------------------------------------------------------- bairro
# O escaneio do clima dá zoom até o bairro. O nome fica em
# ~/.openjarvis/connectors/local.json -> {"bairro": "Centro"} (fora do repo:
# o repositório é público). As coordenadas vêm do Nominatim (OpenStreetMap,
# grátis) uma vez só e ficam guardadas no próprio local.json.
async def _local_do_mapa(cidade: str) -> dict | None:
    caminho = CONFIG_DIR / "connectors" / "local.json"
    try:
        cfg = _ler_conector("local.json") or {}
    except (OSError, ValueError):
        log.warning("local.json com problema: rode scripts\\configurar-bairro.bat de novo")
        return None
    bairro = str(cfg.get("bairro", "")).strip()
    if not bairro:
        return None
    if cfg.get("lat") is not None and cfg.get("lon") is not None and cfg.get("_busca") == f"{bairro}|{cidade}":
        return {"nome": bairro, "lat": float(cfg["lat"]), "lon": float(cfg["lon"])}
    try:
        async with httpx.AsyncClient(timeout=8, headers={"User-Agent": "JARVIS-Hub/3.1 (projeto pessoal)"}) as cliente:
            r = await cliente.get(NOMINATIM, params={"q": f"{bairro}, {cidade}", "format": "jsonv2", "limit": 1})
            r.raise_for_status()
            achados = r.json()
    except (httpx.HTTPError, ValueError):
        return None
    if not achados:
        return None
    lat, lon = float(achados[0]["lat"]), float(achados[0]["lon"])
    cfg.update(lat=lat, lon=lon, _busca=f"{bairro}|{cidade}")
    try:
        caminho.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass
    return {"nome": bairro, "lat": lat, "lon": lon}


async def _mapa_seguro(cfg: dict) -> dict | None:
    try:  # o bairro é enfeite: nunca pode derrubar o clima
        return await _local_do_mapa(cfg.get("location", "Porto Alegre,BR").replace(",BR", ", Brasil"))
    except Exception as erro:  # noqa: BLE001
        log.warning("Mapa do bairro indisponível: %s", erro)
        return None


# ---------------------------------------------------------------- clima
@app.get("/api/clima")
async def clima() -> dict:
    cfg = _ler_conector("weather.json") or {}
    chave = str(cfg.get("api_key", "")).strip()
    if not chave or "COLE" in chave.upper():
        return {"configurado": False}

    em_cache = _do_cache("clima", 10 * 60)
    if em_cache:
        return {**em_cache, "mapa": await _mapa_seguro(cfg)}  # bairro lido sempre (muda na hora com R)

    params = {
        "q": cfg.get("location", "Porto Alegre,BR"),
        "appid": chave,
        "units": "metric",
        "lang": "pt_br",
    }
    try:
        async with httpx.AsyncClient(timeout=15) as cliente:
            r_atual = await cliente.get(OWM_ATUAL, params=params)
            r_atual.raise_for_status()
            r_prev = await cliente.get(OWM_PREVISAO, params=params)  # 5 dias, de 3 em 3 h
            r_prev.raise_for_status()
    except httpx.HTTPStatusError as erro:
        # Nunca repassar a URL: ela contém a chave.
        codigo = erro.response.status_code
        dica = " (chave nova pode levar até 2 h para ativar)" if codigo == 401 else ""
        raise HTTPException(502, f"OpenWeatherMap respondeu {codigo}{dica}") from None
    except httpx.RequestError:
        raise HTTPException(502, "Sem conexão com o OpenWeatherMap") from None

    atual, prev = r_atual.json(), r_prev.json()
    lista = prev.get("list", [])

    def ponto(p: dict) -> dict:
        return {
            "hora": datetime.fromtimestamp(p["dt"]).strftime("%H:%M"),
            "temperatura": round(p["main"]["temp"]),
            "icone": p["weather"][0]["icon"],
            "chuva": round(p.get("pop", 0) * 100),
        }

    # Próximos dias (sem hoje): mínima, máxima, ícone do meio-dia e chance de chuva
    hoje = datetime.now().date()
    por_dia: dict = {}
    for p in lista:
        quando = datetime.fromtimestamp(p["dt"])
        if quando.date() != hoje:
            por_dia.setdefault(quando.date(), []).append((quando, p))
    dias = []
    for dia, itens in sorted(por_dia.items())[:4]:
        temps = [p["main"]["temp"] for _, p in itens]
        meio_dia = min(itens, key=lambda qp: abs(qp[0].hour - 12))[1]
        dias.append({
            "dia": DIAS_SEMANA[dia.weekday()],
            "minima": round(min(temps)),
            "maxima": round(max(temps)),
            "icone": meio_dia["weather"][0]["icon"].replace("n", "d"),
            "descricao": Counter(p["weather"][0]["description"] for _, p in itens).most_common(1)[0][0],
            "chuva": round(max(p.get("pop", 0) for _, p in itens) * 100),
        })

    sol = atual.get("sys", {})
    dados = {
        "configurado": True,
        "cidade": atual.get("name", ""),
        "lat": atual.get("coord", {}).get("lat"),
        "lon": atual.get("coord", {}).get("lon"),
        "temperatura": round(atual["main"]["temp"]),
        "sensacao": round(atual["main"]["feels_like"]),
        "minima": round(atual["main"]["temp_min"]),
        "maxima": round(atual["main"]["temp_max"]),
        "umidade": atual["main"]["humidity"],
        "vento": round(atual.get("wind", {}).get("speed", 0) * 3.6),  # m/s -> km/h
        "descricao": atual["weather"][0]["description"],
        "icone": atual["weather"][0]["icon"],
        "nascer": datetime.fromtimestamp(sol["sunrise"]).strftime("%H:%M") if sol.get("sunrise") else "",
        "por": datetime.fromtimestamp(sol["sunset"]).strftime("%H:%M") if sol.get("sunset") else "",
        "previsao": [ponto(p) for p in lista[:5]],   # próximas ~15 h (usado nas frases)
        "horas": [ponto(p) for p in lista[:9]],      # próximas 24 h (gráfico)
        "dias": dias,
    }
    _cache["clima"] = (time.time(), dados)
    return {**dados, "mapa": await _mapa_seguro(cfg)}


# ---------------------------------------------------------------- mapa
# Camadas de nuvens/chuva do OpenWeatherMap para a cena do clima. Passam por
# aqui porque o endereço leva a chave: assim ela nunca vai para o navegador.
_tiles: OrderedDict[str, bytes] = OrderedDict()


@app.get("/api/mapa/{camada}/{z}/{x}/{y}.png")
async def mapa(camada: str, z: int, x: int, y: int):
    if camada not in CAMADAS_MAPA or not (0 <= z <= 12) or not (0 <= x < 2**z) or not (0 <= y < 2**z):
        raise HTTPException(404, "Camada inválida")
    chave_cache = f"{camada}/{z}/{x}/{y}"
    if chave_cache in _tiles:
        return Response(_tiles[chave_cache], media_type="image/png", headers={"Cache-Control": "max-age=600"})
    cfg = _ler_conector("weather.json") or {}
    chave = str(cfg.get("api_key", "")).strip()
    if not chave:
        raise HTTPException(404, "Clima não configurado")
    try:
        async with httpx.AsyncClient(timeout=10) as cliente:
            r = await cliente.get(OWM_MAPA.format(camada=camada, z=z, x=x, y=y), params={"appid": chave})
            r.raise_for_status()
    except (httpx.HTTPError, httpx.RequestError):
        raise HTTPException(502, "Mapa indisponível") from None  # sem repassar a URL (tem a chave)
    _tiles[chave_cache] = r.content
    if len(_tiles) > 200:
        _tiles.popitem(last=False)
    return Response(r.content, media_type="image/png", headers={"Cache-Control": "max-age=600"})


# ------------------------------------------------------------- notícias
def _buscar_noticias() -> list[dict]:
    from openjarvis.connectors.news_rss import NewsRSSConnector

    conector = NewsRSSConnector()
    if not conector.is_connected():
        return []
    desde = datetime.now() - timedelta(hours=24)
    noticias = []
    for doc in conector.sync(since=desde):
        quando = doc.timestamp
        if quando and quando.tzinfo:
            quando = quando.astimezone()  # converte para o fuso do PC (ex.: UTC -> Brasília)
        noticias.append({
            "titulo": doc.title,
            "descricao": _limpar_html(doc.content or ""),
            "imagem": "",
            "fonte": doc.metadata.get("feed_name", ""),
            "link": doc.url,
            "hora": quando.strftime("%H:%M") if quando else "",
            "_ordem": quando.replace(tzinfo=None) if quando else datetime.min,
        })
    noticias.sort(key=lambda n: n.pop("_ordem"), reverse=True)  # mais recentes primeiro
    return noticias[:10]


def _limpar_html(texto: str) -> str:
    # O conector do OpenJarvis corta a descrição em 200 caracteres, e o corte pode cair
    # no meio de uma tag ("<img src=..."): tira as tags inteiras E a cortada no fim.
    # Tags ("<p>", "</b>", "<img src=..." com ou sem ">"), comentários ("<!-- -->"),
    # "<![CDATA[" e um "<" ou "</" que ficou sozinho no fim por causa do corte
    tag = r"<!--.*?(-->|$)|<!\[CDATA\[|\]\]>|<![^>]*(>|$)|</?[a-zA-Z][^>]*(>|$)|</?\s*$"
    texto = re.sub(tag, " ", texto, flags=re.S)
    texto = html.unescape(texto)
    texto = re.sub(tag, " ", texto, flags=re.S)       # tags que vieram "escapadas" (&lt;p&gt;)
    texto = re.sub(r"\s+", " ", texto).strip()
    return texto if len(texto) >= 20 else ""        # sobrou quase nada: melhor sem descrição


# Imagem e resumo de cada notícia: a "og:image" e a "og:description" da página
# (o que aparece quando o link é compartilhado). Guardados por link para não
# baixar a página de novo. O resumo só é usado quando o feed vem sem texto
# (a Agência Brasil manda uma imagem que ocupa os 200 caracteres do conector).
_paginas: dict[str, tuple[str, str]] = {}


def _meta(pagina: str, *nomes: str) -> str:
    for nome in nomes:
        # content="..." ou content='...': o fim é a MESMA aspa do começo ("pingo d'água" não corta)
        for regra in (
            rf'<meta[^>]+(?:property|name)=["\']{nome}["\'][^>]*?content=(["\'])(.*?)\1',
            rf'<meta[^>]+?content=(["\'])(.*?)\1[^>]*(?:property|name)=["\']{nome}["\']',
        ):
            achou = re.search(regra, pagina, re.I | re.S)
            if achou:
                return html.unescape(achou.group(2)).strip()
    return ""


def _resumo_curto(texto: str, limite: int = 240) -> str:
    texto = _limpar_html(texto)
    if len(texto) <= limite:
        return texto
    corte = texto[:limite].rsplit(" ", 1)[0]
    return corte.rstrip(",;:-") + "…"


async def _dados_da_pagina(cliente: httpx.AsyncClient, link: str) -> tuple[str, str]:
    if not link or not link.startswith("https://"):
        return "", ""
    if link in _paginas:
        return _paginas[link]
    try:
        r = await cliente.get(link)
        pagina = r.text[:300_000]
    except Exception:  # noqa: BLE001 - sem imagem/resumo não é erro
        return "", ""
    imagem = _meta(pagina, "og:image", "og:image:url", "twitter:image")
    if not imagem.startswith("https://"):
        imagem = ""
    resumo = _resumo_curto(_meta(pagina, "og:description", "description", "twitter:description"))
    _paginas[link] = (imagem, resumo)
    if len(_paginas) > 200:
        _paginas.pop(next(iter(_paginas)))
    return imagem, resumo


@app.get("/api/noticias")
async def noticias() -> dict:
    em_cache = _do_cache("noticias", 10 * 60)
    if em_cache is None:
        em_cache = await asyncio.to_thread(_buscar_noticias)
        # Imagem e resumo só das 6 primeiras (a tela mostra 3; sobra se alguma falhar)
        async with httpx.AsyncClient(timeout=6, follow_redirects=True,
                                     headers={"User-Agent": NAVEGADOR}) as cliente:
            paginas = await asyncio.gather(*(_dados_da_pagina(cliente, n["link"]) for n in em_cache[:6]))
        for n, (imagem, resumo) in zip(em_cache, paginas):
            n["imagem"] = imagem
            if not n["descricao"] and resumo:
                n["descricao"] = resumo
        # As que têm imagem vão para a frente, sem mudar a ordem entre elas
        em_cache[:6] = sorted(em_cache[:6], key=lambda n: not n["imagem"])
        _cache["noticias"] = (time.time(), em_cache)
    return {"noticias": em_cache}


# ------------------------------------------------------------- briefing
def _ultimo_briefing():
    from openjarvis.agents.digest_store import DigestStore

    return DigestStore().get_latest()


def _tem_audio(artefato) -> bool:
    caminho = str(artefato.audio_path)
    return caminho not in ("", ".") and artefato.audio_path.is_file()


def _gerar_briefing() -> str:
    from openjarvis.sdk import Jarvis

    with Jarvis() as jarvis:
        return jarvis.ask("Generate my morning digest", agent="morning_digest")


@app.get("/api/briefing")
async def briefing() -> dict:
    artefato = await asyncio.to_thread(_ultimo_briefing)
    if artefato is None:
        return {"disponivel": False}
    return {
        "disponivel": True,
        "texto": artefato.text,
        "gerado_em": artefato.generated_at.isoformat(),
        "de_hoje": artefato.generated_at.date() == datetime.now().date(),
        "audio": _tem_audio(artefato),
    }


@app.post("/api/briefing/gerar")
async def gerar_briefing() -> dict:
    if _lock_briefing.locked():
        raise HTTPException(409, "Já estou preparando um briefing")
    async with _lock_briefing:
        try:
            await asyncio.to_thread(_gerar_briefing)
        except Exception as erro:  # noqa: BLE001
            raise HTTPException(500, f"Falha ao gerar o briefing: {erro}") from None
    return await briefing()


@app.get("/api/briefing/audio")
async def audio_briefing():
    artefato = await asyncio.to_thread(_ultimo_briefing)
    if artefato is None or not _tem_audio(artefato):
        raise HTTPException(404, "Sem áudio")
    tipo = "audio/wav" if artefato.audio_path.suffix == ".wav" else "audio/mpeg"
    return FileResponse(str(artefato.audio_path), media_type=tipo)


# --------------------------------------------------------------- agenda
# A agenda vem do Google Agenda (a mesma que o Notion Calendar mostra), pelo
# "endereço secreto no formato iCal", guardado em
# ~/.openjarvis/connectors/agenda.json -> {"ics_url": "https://calendar.google.com/..."}
# Esse link dá acesso de leitura à agenda: nunca vai para o repositório.
DIAS_DA_AGENDA = 15  # hoje + as próximas 2 semanas ("o que eu tenho domingo?", "dia 25")


def _eventos_do_ics(texto_ics: str, agora: datetime | None = None) -> dict:
    import icalendar
    import recurring_ical_events

    agora = (agora or datetime.now()).astimezone()
    inicio_hoje = agora.replace(hour=0, minute=0, second=0, microsecond=0)
    fim = inicio_hoje + timedelta(days=DIAS_DA_AGENDA)
    calendario = icalendar.Calendar.from_ical(texto_ics)

    vistos: set[tuple] = set()
    por_data: dict = {(inicio_hoje + timedelta(days=i)).date(): [] for i in range(DIAS_DA_AGENDA)}
    for ev in recurring_ical_events.of(calendario).between(inicio_hoje, fim):
        titulo = str(ev.get("SUMMARY", "Sem título")).strip()
        ini = ev.decoded("DTSTART")
        termino = ev.decoded("DTEND") if ev.get("DTEND") else ini
        dia_todo = not isinstance(ini, datetime)
        if dia_todo:
            ini = datetime.combine(ini, datetime.min.time()).astimezone()
            termino = datetime.combine(termino, datetime.min.time()).astimezone()
        else:
            ini, termino = ini.astimezone(), termino.astimezone()
        chave = (titulo, ini)
        if chave in vistos:  # o app "Minha rotina" às vezes cria eventos repetidos
            continue
        vistos.add(chave)
        data = max(ini.date(), agora.date())   # evento que começou antes e ainda dura: conta hoje
        if data not in por_data:
            continue
        if data == agora.date() and termino < agora and not dia_todo:
            continue  # já passou
        por_data[data].append({
            "titulo": titulo,
            "inicio": "" if dia_todo else ini.strftime("%H:%M"),
            "fim": "" if dia_todo else termino.strftime("%H:%M"),
            "dia_todo": dia_todo,
            "agora": (not dia_todo) and ini <= agora <= termino,
            "_ordem": ini,
        })
    for lista in por_data.values():
        lista.sort(key=lambda e: e.pop("_ordem"))
    datas = sorted(por_data)
    return {
        "hoje": por_data[datas[0]],
        "amanha": por_data[datas[1]],
        # Próximos dias, para "o que eu tenho domingo?" / "dia 20"
        "dias": [{"data": d.isoformat(), "eventos": por_data[d]} for d in datas],
    }


@app.get("/api/agenda")
async def agenda() -> dict:
    cfg = _ler_conector("agenda.json") or {}
    url = str(cfg.get("ics_url", "")).strip()
    if not url.startswith("https://"):
        return {"configurado": False}

    em_cache = _do_cache("agenda", 5 * 60)
    if em_cache:
        return em_cache
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as cliente:
            resp = await cliente.get(url)
            resp.raise_for_status()
    except httpx.HTTPStatusError as erro:
        raise HTTPException(502, f"Google Agenda respondeu {erro.response.status_code}") from None
    except httpx.RequestError:
        raise HTTPException(502, "Sem conexão com o Google Agenda") from None
    try:
        dias = await asyncio.to_thread(_eventos_do_ics, resp.text)
    except ImportError:
        raise HTTPException(500, "Faltam as bibliotecas icalendar e recurring-ical-events (rode scripts/instalar-dependencias.bat)") from None
    dados = {"configurado": True, **dias}
    _cache["agenda"] = (time.time(), dados)
    return dados


# --------------------------------------------------------------- e-mail
# Não lidos do Gmail, só leitura (hub/correio.py). A senha de app fica em
# ~/.openjarvis/connectors/email.json, nunca no repositório.
@app.get("/api/email")
async def caixa_de_email() -> dict:
    cfg = _ler_conector("email.json") or {}
    if not cfg.get("usuario") or not cfg.get("senha_app") or "COLE" in (str(cfg.get("senha_app")) + str(cfg.get("usuario"))).upper():
        return {"configurado": False}
    dados = _do_cache("email", 5 * 60)
    if dados is None:
        try:
            dados = await asyncio.to_thread(correio.ler_nao_lidos, cfg)
        except Exception as erro:  # noqa: BLE001
            texto = str(erro)
            if "AUTHENTICATIONFAILED" in texto.upper() or "Invalid credentials" in texto:
                texto = "o Gmail recusou o login (confira o e-mail e a senha de app)"
            elif not texto:
                texto = type(erro).__name__
            raise HTTPException(502, f"E-mail indisponível: {texto}") from None
        _cache["email"] = (time.time(), dados)
    correio.resumir_em_segundo_plano(dados["mensagens"])
    return {
        "configurado": True,
        **dados,
        "resumo": correio.resumo_pronto(dados["mensagens"]),
        "resumindo": correio.resumindo(dados["mensagens"]),
    }


# -------------------------------------------------------------- comando
# Texto falado no microfone da tela -> ação. A tela monta a fala com os dados;
# só "pergunta" passa pela IA local.
_trava_comando = asyncio.Lock()


@app.post("/api/comando")
async def comando(pedido: dict) -> dict:
    texto = str(pedido.get("texto", "")).strip()[:300]
    acao = comandos.classificar(texto)
    resposta = {"acao": acao, "texto": texto, "dia": comandos.dia_pedido(texto)}
    # Hora e data vêm do relógio do PC, nunca da IA
    if acao == "hora":
        resposta["fala"] = frases.frase_hora()
    elif acao == "data":
        resposta["fala"] = frases.frase_data()
    elif acao == "agenda" and resposta["dia"] not in ("hoje", "amanha"):
        try:
            dados = await agenda()
            if dados.get("configurado"):
                resposta["fala"] = frases.frase_agenda(dados, resposta["dia"])
        except HTTPException:
            pass
    if acao == "pergunta":
        if _trava_comando.locked():
            raise HTTPException(409, "Ainda tô pensando na pergunta anterior")
        async with _trava_comando:
            try:
                resposta["resposta"] = await asyncio.wait_for(asyncio.to_thread(ia.responder_pergunta, texto), 90)
            except Exception as erro:  # noqa: BLE001
                raise HTTPException(500, f"Deu erro na IA (o Ollama está ligado?): {type(erro).__name__}") from None
    return resposta


# ---------------------------------------------------------------- ouvir
# Áudio do microfone da tela (float32, 16 kHz, mono) -> texto, com o Whisper
# rodando no próprio PC (hub/voz.py). Depois a tela manda o texto para /api/comando.
@app.post("/api/ouvir")
async def ouvir(request: Request) -> dict:
    pcm = await request.body()
    if len(pcm) > voz.TAXA * 4 * (voz.MAXIMO_SEGUNDOS + 5):
        raise HTTPException(413, "Áudio longo demais")
    try:
        texto = await asyncio.wait_for(asyncio.to_thread(voz.transcrever, pcm), 180)
    except voz.VozIndisponivel as erro:
        raise HTTPException(503, str(erro)) from None
    except ValueError as erro:
        raise HTTPException(400, str(erro)) from None
    except asyncio.TimeoutError:
        raise HTTPException(504, "O reconhecimento de voz demorou demais") from None
    return {"texto": texto}


# --------------------------------------------------------------- recados
# A tela pergunta aqui a cada 2 s se tem recado (ex.: "bom dia" vindo da Alexa).
@app.get("/api/eventos")
async def eventos_da_tela() -> dict:
    return {"eventos": eventos.consumir()}


@app.get("/api/status")
async def status() -> dict:
    return {"ok": True, "config_dir": str(CONFIG_DIR), "voz_local": voz.disponivel()}


# A página fica por último, para não "engolir" as rotas /api.
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="tela")
