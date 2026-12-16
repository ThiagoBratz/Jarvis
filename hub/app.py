"""JARVIS Hub: servidor FastAPI que entrega a tela do orbe e os dados dos cards.

O OpenJarvis é usado como biblioteca (dependência), sem alterar o código dele:
- notícias: conector news_rss do OpenJarvis
- briefing: agente morning_digest e o banco digest.db do OpenJarvis
- clima: chamada direta ao OpenWeatherMap, em °C e português, usando a mesma
  chave que o OpenJarvis lê em ~/.openjarvis/connectors/weather.json
"""

from __future__ import annotations

import asyncio
import json
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from openjarvis.core.paths import get_config_dir

from hub import eventos

CONFIG_DIR = get_config_dir()
STATIC_DIR = Path(__file__).parent / "static"
OWM_ATUAL = "https://api.openweathermap.org/data/2.5/weather"
OWM_PREVISAO = "https://api.openweathermap.org/data/2.5/forecast"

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


# ---------------------------------------------------------------- clima
@app.get("/api/clima")
async def clima() -> dict:
    cfg = _ler_conector("weather.json") or {}
    chave = str(cfg.get("api_key", "")).strip()
    if not chave or "COLE" in chave.upper():
        return {"configurado": False}

    em_cache = _do_cache("clima", 10 * 60)
    if em_cache:
        return em_cache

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
            r_prev = await cliente.get(OWM_PREVISAO, params={**params, "cnt": 5})
            r_prev.raise_for_status()
    except httpx.HTTPStatusError as erro:
        # Nunca repassar a URL: ela contém a chave.
        codigo = erro.response.status_code
        dica = " (chave nova pode levar até 2 h para ativar)" if codigo == 401 else ""
        raise HTTPException(502, f"OpenWeatherMap respondeu {codigo}{dica}") from None
    except httpx.RequestError:
        raise HTTPException(502, "Sem conexão com o OpenWeatherMap") from None

    atual, prev = r_atual.json(), r_prev.json()
    dados = {
        "configurado": True,
        "cidade": atual.get("name", ""),
        "temperatura": round(atual["main"]["temp"]),
        "sensacao": round(atual["main"]["feels_like"]),
        "minima": round(atual["main"]["temp_min"]),
        "maxima": round(atual["main"]["temp_max"]),
        "umidade": atual["main"]["humidity"],
        "descricao": atual["weather"][0]["description"],
        "icone": atual["weather"][0]["icon"],
        "previsao": [
            {
                "hora": datetime.fromtimestamp(p["dt"]).strftime("%H:%M"),
                "temperatura": round(p["main"]["temp"]),
                "icone": p["weather"][0]["icon"],
                "chuva": round(p.get("pop", 0) * 100),
            }
            for p in prev.get("list", [])
        ],
    }
    _cache["clima"] = (time.time(), dados)
    return dados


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
            "fonte": doc.metadata.get("feed_name", ""),
            "link": doc.url,
            "hora": quando.strftime("%H:%M") if quando else "",
            "_ordem": quando.replace(tzinfo=None) if quando else datetime.min,
        })
    noticias.sort(key=lambda n: n.pop("_ordem"), reverse=True)  # mais recentes primeiro
    return noticias[:10]


@app.get("/api/noticias")
async def noticias() -> dict:
    em_cache = _do_cache("noticias", 10 * 60)
    if em_cache is None:
        em_cache = await asyncio.to_thread(_buscar_noticias)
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
def _eventos_do_ics(texto_ics: str) -> dict:
    import icalendar
    import recurring_ical_events

    agora = datetime.now().astimezone()
    inicio_hoje = agora.replace(hour=0, minute=0, second=0, microsecond=0)
    fim_amanha = inicio_hoje + timedelta(days=2)
    calendario = icalendar.Calendar.from_ical(texto_ics)

    vistos: set[tuple] = set()
    dias: dict[str, list] = {"hoje": [], "amanha": []}
    for ev in recurring_ical_events.of(calendario).between(inicio_hoje, fim_amanha):
        titulo = str(ev.get("SUMMARY", "Sem título")).strip()
        ini = ev.decoded("DTSTART")
        fim = ev.decoded("DTEND") if ev.get("DTEND") else ini
        dia_todo = not isinstance(ini, datetime)
        if dia_todo:
            ini = datetime.combine(ini, datetime.min.time()).astimezone()
            fim = datetime.combine(fim, datetime.min.time()).astimezone()
        else:
            ini, fim = ini.astimezone(), fim.astimezone()
        chave = (titulo, ini)
        if chave in vistos:  # o app "Minha rotina" às vezes cria eventos repetidos
            continue
        vistos.add(chave)
        dia = "hoje" if ini.date() == agora.date() else "amanha"
        if dia == "hoje" and fim < agora and not dia_todo:
            continue  # já passou
        dias[dia].append({
            "titulo": titulo,
            "inicio": "" if dia_todo else ini.strftime("%H:%M"),
            "fim": "" if dia_todo else fim.strftime("%H:%M"),
            "dia_todo": dia_todo,
            "agora": (not dia_todo) and ini <= agora <= fim,
            "_ordem": ini,
        })
    for lista in dias.values():
        lista.sort(key=lambda e: e.pop("_ordem"))
    return dias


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


# --------------------------------------------------------------- recados
# A tela pergunta aqui a cada 2 s se tem recado (ex.: "bom dia" vindo da Alexa).
@app.get("/api/eventos")
async def eventos_da_tela() -> dict:
    return {"eventos": eventos.consumir()}


@app.get("/api/status")
async def status() -> dict:
    return {"ok": True, "config_dir": str(CONFIG_DIR)}


# A página fica por último, para não "engolir" as rotas /api.
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="tela")
