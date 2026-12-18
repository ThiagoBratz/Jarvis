"""Música no Spotify do PC: tocar, pausar, pular e "o que está tocando".

Funciona em dois níveis:

1. GRÁTIS, sem configurar nada (qualquer conta do Spotify):
   - abre o app do Spotify se ele estiver fechado e dá play;
   - play/pausa/próxima/anterior pelas teclas de mídia do Windows;
   - "tocando agora" (música, artista e capa) pelo controle de mídia do
     Windows (o mesmo que aparece no volume), via pacote winrt.
   - "toca <nome>" abre a busca do Spotify nesse nome.

2. Com a API do Spotify (opcional, ~/.openjarvis/connectors/spotify.json,
   criado por scripts\\configurar-spotify.bat): "toca <nome>" procura e já
   toca a música, artista ou playlist. Tocar pela API exige Spotify Premium;
   sem Premium o JARVIS volta sozinho para o modo grátis.
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import quote

import httpx

ARQ = Path(os.path.expanduser("~")) / ".openjarvis" / "connectors" / "spotify.json"
WINDOWS = sys.platform == "win32"

# ------------------------------------------------------- teclas de mídia
TECLAS = {"play_pausa": 0xB3, "proxima": 0xB0, "anterior": 0xB1, "parar": 0xB2}


def _tecla(nome: str) -> None:
    if not WINDOWS:
        raise RuntimeError("Controle de mídia só funciona no Windows")
    import ctypes
    vk = TECLAS[nome]
    ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
    ctypes.windll.user32.keybd_event(vk, 0, 2, 0)   # 2 = KEYEVENTF_KEYUP


_aberto_cache = [0.0, False]


def spotify_aberto() -> bool:
    if not WINDOWS:
        return False
    if time.time() - _aberto_cache[0] < 10:      # a tela pergunta a cada 3 s: não roda o tasklist toda vez
        return _aberto_cache[1]
    try:
        saida = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Spotify.exe", "/NH"], capture_output=True, text=True,
                               stdin=subprocess.DEVNULL, errors="replace",
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except OSError:
        saida = ""
    _aberto_cache[:] = [time.time(), "spotify.exe" in (saida or "").lower()]
    return _aberto_cache[1]


def abrir_uri(uri: str) -> None:
    """Abre um endereço spotify:... no app (o Windows sabe qual programa abre)."""
    if not WINDOWS:
        raise RuntimeError("Abrir o Spotify só funciona no Windows")
    os.startfile(uri)  # noqa: S606 (só endereços spotify: montados aqui)


# ------------------------------------- controle de mídia do Windows (winrt)
async def _sessao():
    try:
        from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Gerente
    except ImportError:
        return None
    gerente = await Gerente.request_async()
    sessoes = list(gerente.get_sessions())
    for s in sessoes:
        if "spotify" in (s.source_app_user_model_id or "").lower():
            return s
    return None   # só o Spotify (não mostra vídeo do navegador, por exemplo)


async def _capa(props) -> str:
    """Capa do álbum em base64 (data URL), ou "" se não der."""
    try:
        from winrt.windows.storage.streams import DataReader
        if not props.thumbnail:
            return ""
        fluxo = await props.thumbnail.open_read_async()
        tamanho = int(fluxo.size)
        if not tamanho or tamanho > 3_000_000:
            return ""
        leitor = DataReader(fluxo)
        await leitor.load_async(tamanho)
        dados = bytearray(tamanho)
        leitor.read_bytes(dados)
        tipo = getattr(fluxo, "content_type", "") or "image/jpeg"
        return f"data:{tipo};base64,{base64.b64encode(bytes(dados)).decode()}"
    except Exception:  # noqa: BLE001 (a capa é enfeite: sem ela o card funciona)
        return ""


_cache_capa: dict = {"chave": "", "capa": ""}


async def tocando_agora() -> dict:
    """{"tocando": bool, "titulo", "artista", "album", "capa", "app", "posicao", "duracao"}"""
    if not WINDOWS:
        return {"disponivel": False}
    try:
        s = await _sessao()
    except Exception:  # noqa: BLE001
        s = None
    if s is None:
        try:
            import winrt.windows.media.control  # noqa: F401
            return {"disponivel": True, "tocando": False, "aberto": await asyncio.to_thread(spotify_aberto)}
        except ImportError:
            return {"disponivel": False, "aberto": spotify_aberto()}
    props = await s.try_get_media_properties_async()
    info = s.get_playback_info()
    linha = s.get_timeline_properties()
    chave = f"{props.title}|{props.artist}"
    if chave != _cache_capa["chave"]:
        _cache_capa.update(chave=chave, capa=await _capa(props))
    def seg(v) -> float:
        try:
            return v.total_seconds()
        except AttributeError:
            return float(getattr(v, "duration", 0)) / 10_000_000
    return {
        "disponivel": True, "aberto": True,
        "tocando": int(info.playback_status) == 4,   # 4 = Playing, 5 = Paused
        "titulo": props.title or "", "artista": props.artist or "", "album": props.album_title or "",
        "capa": _cache_capa["capa"], "app": s.source_app_user_model_id or "",
        "posicao": round(seg(linha.position)), "duracao": round(seg(linha.end_time)),
    }


async def _comando_sessao(nome: str) -> bool:
    try:
        s = await _sessao()
        if s is None:
            return False
        metodo = {"play": "try_play_async", "pausa": "try_pause_async", "play_pausa": "try_toggle_play_pause_async",
                  "proxima": "try_skip_next_async", "anterior": "try_skip_previous_async"}[nome]
        return bool(await getattr(s, metodo)())
    except Exception:  # noqa: BLE001
        return False


# --------------------------------------------------------- API do Spotify
def _cfg_api() -> dict | None:
    try:
        cfg = json.loads(ARQ.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    return cfg if cfg.get("client_id") and cfg.get("refresh_token") else None


def api_configurada() -> bool:
    return _cfg_api() is not None


def _token_api() -> str:
    cfg = _cfg_api()
    if not cfg:
        raise RuntimeError("API do Spotify não configurada")
    if cfg.get("access_token") and cfg.get("expira", 0) > time.time() + 60:
        return cfg["access_token"]
    dados = {"grant_type": "refresh_token", "refresh_token": cfg["refresh_token"], "client_id": cfg["client_id"]}
    cab = {}
    if cfg.get("client_secret"):
        cab["Authorization"] = "Basic " + base64.b64encode(f"{cfg['client_id']}:{cfg['client_secret']}".encode()).decode()
    resp = httpx.post("https://accounts.spotify.com/api/token", data=dados, headers=cab, timeout=15)
    resp.raise_for_status()
    novo = resp.json()
    cfg.update(access_token=novo["access_token"], expira=time.time() + int(novo.get("expires_in", 3600)))
    if novo.get("refresh_token"):
        cfg["refresh_token"] = novo["refresh_token"]
    ARQ.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return cfg["access_token"]


def _api(metodo: str, caminho: str, **kw) -> httpx.Response:
    return httpx.request(metodo, f"https://api.spotify.com/v1{caminho}",
                         headers={"Authorization": f"Bearer {_token_api()}"}, timeout=15, **kw)


def _buscar(termo: str) -> dict | None:
    """Melhor resultado: playlist/artista/álbum vira "contexto"; música vira "faixa"."""
    resp = _api("GET", "/search", params={"q": termo, "type": "track,artist,playlist,album", "limit": 3, "market": "BR"})
    if resp.status_code != 200:
        return None
    d = resp.json()
    t = termo.lower()
    for tipo in ("artists", "playlists", "albums"):
        for item in (d.get(tipo, {}).get("items") or []):
            if item and (item.get("name") or "").lower() == t:
                return {"tipo": tipo[:-1], "uri": item["uri"], "nome": item["name"]}
    faixas = [f for f in (d.get("tracks", {}).get("items") or []) if f]
    if faixas:
        f = faixas[0]
        return {"tipo": "track", "uri": f["uri"], "nome": f"{f['name']} · {f['artists'][0]['name']}"}
    for tipo in ("artists", "playlists", "albums"):
        itens = [i for i in (d.get(tipo, {}).get("items") or []) if i]
        if itens:
            return {"tipo": tipo[:-1], "uri": itens[0]["uri"], "nome": itens[0]["name"]}
    return None


def _dispositivo_do_pc() -> str | None:
    resp = _api("GET", "/me/player/devices")
    if resp.status_code != 200:
        return None
    devs = resp.json().get("devices", [])
    pc = [d for d in devs if d.get("type") == "Computer"]
    escolha = next((d for d in pc if d.get("is_active")), None) or (pc[0] if pc else None)
    return escolha["id"] if escolha else None


def _tocar_api(termo: str) -> dict:
    achado = _buscar(termo)
    if not achado:
        return {"ok": False, "fala": f"Não achei {termo} no Spotify."}
    disp = _dispositivo_do_pc()
    if not disp:
        abrir_uri("spotify:")
        for _ in range(10):
            time.sleep(1)
            disp = _dispositivo_do_pc()
            if disp:
                break
    corpo = {"uris": [achado["uri"]]} if achado["tipo"] == "track" else {"context_uri": achado["uri"]}
    resp = _api("PUT", "/me/player/play", params={"device_id": disp} if disp else None, json=corpo)
    if resp.status_code in (200, 202, 204):
        return {"ok": True, "fala": f"Tocando {achado['nome']}.", "modo": "api"}
    if resp.status_code == 403:      # conta sem Premium: a API não deixa dar play
        return {"ok": False, "premium": False, "uri": achado["uri"], "nome": achado["nome"]}
    return {"ok": False, "fala": f"O Spotify não deixou tocar agora ({resp.status_code})."}


# ------------------------------------------------------------- ações
async def tocar(termo: str = "") -> dict:
    """Sem termo: dá play no que estava tocando. Com termo: procura e toca."""
    if not WINDOWS:
        return {"ok": False, "fala": "Música só funciona no PC com Windows."}
    termo = termo.strip()
    if termo and api_configurada():
        r = await asyncio.to_thread(_tocar_api, termo)
        if r.get("ok") or "fala" in r:
            return r
        # sem Premium: abre o que achou e dá play pelas teclas
        await asyncio.to_thread(abrir_uri, r["uri"])
        await asyncio.sleep(2.5)
        return {"ok": True, "fala": f"Abri {r['nome']} no Spotify. É só dar play.", "modo": "busca"}
    if termo:
        await asyncio.to_thread(abrir_uri, f"spotify:search:{quote(termo)}")
        return {"ok": True, "fala": f"Abri a busca de {termo} no Spotify.", "modo": "busca"}
    aberto = await asyncio.to_thread(spotify_aberto)
    if not aberto:
        await asyncio.to_thread(abrir_uri, "spotify:")
        for _ in range(12):          # espera o app subir e registrar no controle de mídia
            await asyncio.sleep(1)
            if await _comando_sessao("play"):
                return {"ok": True, "fala": "Bora de música.", "modo": "grátis"}
        await asyncio.to_thread(_tecla, "play_pausa")
        return {"ok": True, "fala": "Abri o Spotify e dei play.", "modo": "grátis"}
    agora = await tocando_agora()
    if agora.get("tocando"):
        return {"ok": True, "fala": "Já está tocando.", "modo": "grátis"}
    if not await _comando_sessao("play"):
        await asyncio.to_thread(_tecla, "play_pausa")
    return {"ok": True, "fala": "Bora de música.", "modo": "grátis"}


async def controlar(acao: str) -> dict:
    """acao: pausa, play_pausa, proxima, anterior"""
    if not WINDOWS:
        return {"ok": False, "fala": "Música só funciona no PC com Windows."}
    if acao == "pausa":
        agora = await tocando_agora()
        if agora.get("disponivel") and not agora.get("tocando"):
            return {"ok": True, "fala": ""}
        if not await _comando_sessao("pausa"):
            await asyncio.to_thread(_tecla, "play_pausa")
        return {"ok": True, "fala": ""}
    if not await _comando_sessao(acao):
        await asyncio.to_thread(_tecla, acao)
    return {"ok": True, "fala": ""}


# ------------------------------------------- configurar a API (opcional)
def configurar_api() -> None:
    """Login no Spotify pelo navegador (PKCE) e guarda o refresh_token."""
    import hashlib
    import secrets
    import webbrowser
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from urllib.parse import parse_qs, urlencode, urlparse

    print("1) Abra https://developer.spotify.com/dashboard > Create app")
    print("   Redirect URI: http://127.0.0.1:8899/callback   |   API: Web API")
    client_id = input("2) Cole aqui o Client ID do app: ").strip()
    if not client_id:
        sys.exit("Sem Client ID.")
    redirect = "http://127.0.0.1:8899/callback"
    verif = secrets.token_urlsafe(64)
    desafio = base64.urlsafe_b64encode(hashlib.sha256(verif.encode()).digest()).rstrip(b"=").decode()
    estado = secrets.token_urlsafe(12)
    url = "https://accounts.spotify.com/authorize?" + urlencode({
        "client_id": client_id, "response_type": "code", "redirect_uri": redirect, "state": estado,
        "scope": "user-read-playback-state user-modify-playback-state user-read-currently-playing",
        "code_challenge_method": "S256", "code_challenge": desafio})
    pego: dict = {}

    class H(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            q = parse_qs(urlparse(self.path).query)
            pego.update({k: v[0] for k, v in q.items()})
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers()
            self.wfile.write("<body style='background:#02060d;color:#8ff0ff;font:20px Segoe UI;padding:60px'>Pronto! Pode fechar.</body>".encode())

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 8899), H)
    webbrowser.open(url)
    print("3) Autorize no navegador que abriu...")
    while "code" not in pego and "error" not in pego:
        srv.handle_request()
    srv.server_close()
    if pego.get("state") != estado or "code" not in pego:
        sys.exit(f"Cancelado: {pego.get('error', 'estado diferente')}")
    resp = httpx.post("https://accounts.spotify.com/api/token", data={
        "grant_type": "authorization_code", "code": pego["code"], "redirect_uri": redirect,
        "client_id": client_id, "code_verifier": verif}, timeout=20)
    if resp.status_code != 200:
        sys.exit(f"O Spotify recusou: {resp.text[:200]}")
    tok = resp.json()
    ARQ.write_text(json.dumps({"client_id": client_id, "refresh_token": tok["refresh_token"],
                               "access_token": tok["access_token"], "expira": time.time() + tok.get("expires_in", 3600)}, indent=2), encoding="utf-8")
    print(f"OK: Spotify conectado ({ARQ})")


if __name__ == "__main__":
    if "--configurar" in sys.argv:
        configurar_api()
    else:
        print(asyncio.run(tocando_agora()))
