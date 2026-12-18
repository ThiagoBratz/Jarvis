"""Os dados do JARVIS buscados direto da internet, sem o PC.

Mesmas fontes do Hub (hub/app.py), só que sem FastAPI e sem o OpenJarvis,
porque aqui roda na AWS Lambda da Amazon:
- clima: OpenWeatherMap (°C, português)
- agenda: link iCal do Google Agenda (leitura em hub/agenda_ics.py, a mesma do Hub)
- notícias: feeds RSS (Agência Brasil + Tecnoblog), lidos aqui mesmo
- e-mail: Gmail por IMAP, somente leitura (hub/correio.py, o mesmo do Hub)

Só usa a biblioteca padrão do Python para internet (urllib), para o pacote
ficar pequeno. Cada fonte guarda o resultado por alguns minutos (cache), porque
a Lambda "quente" reaproveita a memória entre um pedido e outro.
"""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime

from hub import agenda_ics, correio

OWM_ATUAL = "https://api.openweathermap.org/data/2.5/weather"
OWM_PREVISAO = "https://api.openweathermap.org/data/2.5/forecast"
NAVEGADOR = "Mozilla/5.0 (compatible; JARVIS-Alexa/3.2; projeto pessoal)"

_cache: dict[str, tuple[float, object]] = {}


class FonteIndisponivel(Exception):
    """A fonte respondeu com erro. A mensagem nunca leva chaves nem links secretos."""


def _do_cache(nome: str, segundos: int):
    item = _cache.get(nome)
    if item and time.time() - item[0] < segundos:
        return item[1]
    return None


def _baixar(url: str, timeout: float = 4.0) -> bytes:
    pedido = urllib.request.Request(url, headers={"User-Agent": NAVEGADOR})
    try:
        with urllib.request.urlopen(pedido, timeout=timeout) as resp:
            return resp.read()
    except urllib.error.HTTPError as erro:
        raise FonteIndisponivel(f"HTTP {erro.code}") from None   # sem a URL (pode ter chave)
    except (urllib.error.URLError, TimeoutError, OSError) as erro:
        raise FonteIndisponivel(type(erro).__name__) from None


# ------------------------------------------------------------------ clima
def clima(cfg: dict) -> dict:
    chave = str(cfg.get("api_key", "")).strip()
    if not chave:
        return {"configurado": False}
    em_cache = _do_cache("clima", 10 * 60)
    if em_cache:
        return em_cache
    params = urllib.parse.urlencode({
        "q": cfg.get("location", "Porto Alegre,BR"), "appid": chave, "units": "metric", "lang": "pt_br",
    })
    atual = json.loads(_baixar(f"{OWM_ATUAL}?{params}"))
    prev = json.loads(_baixar(f"{OWM_PREVISAO}?{params}"))
    dados = {
        "configurado": True,
        "cidade": atual.get("name", ""),
        "temperatura": round(atual["main"]["temp"]),
        "descricao": atual["weather"][0]["description"],
        "previsao": [  # próximas ~15 h, de 3 em 3 h (usado nas frases)
            {"temperatura": round(p["main"]["temp"]), "chuva": round(p.get("pop", 0) * 100)}
            for p in prev.get("list", [])[:5]
        ],
    }
    _cache["clima"] = (time.time(), dados)
    return dados


# ----------------------------------------------------------------- agenda
def agenda(cfg: dict) -> dict:
    url = str(cfg.get("ics_url", "")).strip()
    if not url.startswith("https://"):
        return {"configurado": False}
    em_cache = _do_cache("agenda", 5 * 60)
    if em_cache:
        return em_cache
    texto = _baixar(url, timeout=5.0).decode("utf-8", errors="replace")
    dados = {"configurado": True, **agenda_ics.eventos_do_ics(texto)}
    _cache["agenda"] = (time.time(), dados)
    return dados


# --------------------------------------------------------------- notícias
def _texto(item: ET.Element, *nomes: str) -> str:
    for nome in nomes:
        achou = item.find(nome)
        if achou is not None and (achou.text or "").strip():
            return achou.text.strip()
    return ""


def ler_feed(conteudo: bytes, nome_feed: str) -> list[dict]:
    """RSS 2.0 (<item>) ou Atom (<entry>) -> [{"titulo", "fonte", "quando"}]."""
    raiz = ET.fromstring(conteudo)
    atom = "{http://www.w3.org/2005/Atom}"
    itens = raiz.findall(".//item") or raiz.findall(f".//{atom}entry")
    saida = []
    for item in itens:
        titulo = _texto(item, "title", f"{atom}title")
        data = _texto(item, "pubDate", f"{atom}updated", f"{atom}published")
        try:
            quando = parsedate_to_datetime(data) if "," in data else datetime.fromisoformat(data.replace("Z", "+00:00"))
            quando = quando.astimezone()
        except (TypeError, ValueError):
            quando = None
        if titulo:
            saida.append({"titulo": titulo, "fonte": nome_feed, "quando": quando})
    return saida


def noticias(cfg: dict) -> dict:
    em_cache = _do_cache("noticias", 10 * 60)
    if em_cache:
        return em_cache
    from concurrent.futures import ThreadPoolExecutor

    feeds = cfg.get("feeds") or []

    def um_feed(feed: dict) -> list[dict]:
        try:
            return ler_feed(_baixar(feed["url"], timeout=4.0), feed.get("name", ""))
        except Exception:  # noqa: BLE001 - um feed fora do ar não derruba os outros
            return []

    with ThreadPoolExecutor(max_workers=max(1, len(feeds))) as grupo:
        todas = [n for lista in grupo.map(um_feed, feeds) for n in lista]
    desde = datetime.now().astimezone() - timedelta(hours=24)
    recentes = [n for n in todas if n["quando"] is None or n["quando"] >= desde]
    recentes.sort(key=lambda n: n["quando"] or desde, reverse=True)
    lista = [{"titulo": n["titulo"], "fonte": n["fonte"],
              "hora": n["quando"].strftime("%H:%M") if n["quando"] else ""} for n in recentes[:10]]
    dados = {"noticias": lista}
    if lista:
        _cache["noticias"] = (time.time(), dados)
    return dados


# ----------------------------------------------------------------- e-mail
def email(cfg: dict) -> dict:
    if not cfg.get("usuario") or not cfg.get("senha_app"):
        return {"configurado": False}
    em_cache = _do_cache("email", 2 * 60)
    if em_cache:
        return em_cache
    try:
        dados = {"configurado": True, **correio.ler_nao_lidos(cfg)}
    except Exception as erro:  # noqa: BLE001
        texto = str(erro)
        if "AUTHENTICATIONFAILED" in texto.upper() or "Invalid credentials" in texto:
            raise FonteIndisponivel("o Gmail recusou o login") from None
        raise FonteIndisponivel(type(erro).__name__) from None
    _cache["email"] = (time.time(), dados)
    return dados
