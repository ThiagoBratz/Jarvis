"""Widget do Notion: a sua "Lista de tarefas" (Fazer / Fazendo / Feito) na tela.

Configuração (fora do repositório):
    ~/.openjarvis/connectors/notion.json
    {"token": "ntn_...", "database_id": "fcd1b039b130820bb78d8159ed511043"}

O token é de uma "integração interna" do Notion (notion.so/profile/integrations)
e a integração precisa ser CONVIDADA para a página da lista (••• > Conexões).
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import httpx

ARQ = Path(os.path.expanduser("~")) / ".openjarvis" / "connectors" / "notion.json"
API = "https://api.notion.com/v1"
VERSAO = "2022-06-28"
ORDEM = ["Fazendo", "Fazer"]          # o que aparece primeiro no card
FEITO = "Feito"                        # nome começa com "Feito" ("Feito 🙌")


class NaoConfigurado(Exception):
    pass


def _cfg() -> dict:
    try:
        cfg = json.loads(ARQ.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        raise NaoConfigurado("notion.json não encontrado") from None
    token = str(cfg.get("token", "")).strip()
    banco = re.sub(r"[^0-9a-fA-F]", "", str(cfg.get("database_id", "")))[-32:]
    if not token or "COLE" in token.upper() or len(banco) != 32:
        raise NaoConfigurado("Falta o token ou o database_id no notion.json")
    return {"token": token, "banco": banco}


def configurado() -> bool:
    try:
        _cfg()
        return True
    except NaoConfigurado:
        return False


def _cabecalho(token: str) -> dict:
    return {"Authorization": f"Bearer {token}", "Notion-Version": VERSAO, "Content-Type": "application/json"}


def _erro(resp: httpx.Response) -> str:
    try:
        msg = resp.json().get("message", "")
    except ValueError:
        msg = ""
    if resp.status_code == 404:
        return "o Notion não achou a lista (convide a integração na página: ••• > Conexões)"
    if resp.status_code == 401:
        return "o Notion recusou o token (confira o notion.json)"
    return f"Notion respondeu {resp.status_code}{': ' + msg if msg else ''}"


def _propriedades(token: str, banco: str) -> tuple[str, str, list[str], str]:
    """Descobre o nome da coluna de título e da coluna de status (a sua tem um
    espaço no fim: "Status "), e as opções do status."""
    resp = httpx.get(f"{API}/databases/{banco}", headers=_cabecalho(token), timeout=15)
    if resp.status_code != 200:
        raise RuntimeError(_erro(resp))
    props = resp.json().get("properties", {})
    titulo = next((n for n, p in props.items() if p.get("type") == "title"), "Name")
    status, opcoes, tipo = "", [], "select"
    for nome, p in props.items():
        if p.get("type") in ("select", "status") and nome.strip().lower() in ("status", "estado", "situação", "situacao"):
            status = nome
            opcoes = [o["name"] for o in p[p["type"]].get("options", [])]
            tipo = p["type"]
            break
    return titulo, status, opcoes, tipo


_esquema: dict = {}


def _esquema_do_banco(token: str, banco: str) -> dict:
    if banco not in _esquema:
        titulo, status, opcoes, tipo = _propriedades(token, banco)
        _esquema[banco] = {"titulo": titulo, "status": status, "opcoes": opcoes, "tipo": tipo}
    return _esquema[banco]


def _texto_titulo(pagina: dict, coluna: str) -> str:
    partes = pagina.get("properties", {}).get(coluna, {}).get("title", [])
    return "".join(p.get("plain_text", "") for p in partes).strip() or "Sem título"


def _status(pagina: dict, coluna: str) -> str:
    p = pagina.get("properties", {}).get(coluna, {})
    valor = p.get(p.get("type", "select")) or {}
    return valor.get("name", "") if isinstance(valor, dict) else ""


def listar() -> dict:
    cfg = _cfg()
    esq = _esquema_do_banco(cfg["token"], cfg["banco"])
    resp = httpx.post(f"{API}/databases/{cfg['banco']}/query", headers=_cabecalho(cfg["token"]),
                      json={"page_size": 100, "sorts": [{"timestamp": "created_time", "direction": "descending"}]}, timeout=20)
    if resp.status_code != 200:
        raise RuntimeError(_erro(resp))
    tarefas = []
    for pg in resp.json().get("results", []):
        if pg.get("archived") or pg.get("in_trash"):
            continue
        status = _status(pg, esq["status"]) if esq["status"] else ""
        tarefas.append({"id": pg["id"], "titulo": _texto_titulo(pg, esq["titulo"]), "status": status, "url": pg.get("url", "")})
    abertas = [t for t in tarefas if not t["status"].startswith(FEITO)]
    abertas.sort(key=lambda t: ORDEM.index(t["status"].strip()) if t["status"].strip() in ORDEM else len(ORDEM))
    return {
        "configurado": True,
        "tarefas": abertas,
        "contagem": {
            "fazendo": sum(1 for t in tarefas if t["status"].strip() == "Fazendo"),
            "fazer": sum(1 for t in tarefas if t["status"].strip() == "Fazer"),
            "feito": sum(1 for t in tarefas if t["status"].startswith(FEITO)),
        },
        "opcoes": esq["opcoes"],
    }


def proximo_status(atual: str, opcoes: list[str]) -> str:
    """Fazer -> Fazendo -> Feito 🙌 (usa os nomes que existem na sua lista)."""
    def achar(prefixo: str) -> str:
        return next((o for o in opcoes if o.strip().startswith(prefixo)), prefixo)
    if atual.strip() == "Fazendo":
        return achar(FEITO)
    if atual.strip().startswith(FEITO):
        return achar("Fazer")
    return achar("Fazendo")


def mudar_status(id_pagina: str, novo: str | None = None) -> dict:
    cfg = _cfg()
    if not re.fullmatch(r"[0-9a-fA-F-]{32,36}", id_pagina or ""):
        raise ValueError("id de tarefa inválido")
    esq = _esquema_do_banco(cfg["token"], cfg["banco"])
    if not esq["status"]:
        raise RuntimeError("A lista não tem uma coluna Status")
    if novo is None:
        resp = httpx.get(f"{API}/pages/{id_pagina}", headers=_cabecalho(cfg["token"]), timeout=15)
        if resp.status_code != 200:
            raise RuntimeError(_erro(resp))
        novo = proximo_status(_status(resp.json(), esq["status"]), esq["opcoes"])
    resp = httpx.patch(f"{API}/pages/{id_pagina}", headers=_cabecalho(cfg["token"]),
                       json={"properties": {esq["status"]: {esq["tipo"]: {"name": novo}}}}, timeout=15)
    if resp.status_code != 200:
        raise RuntimeError(_erro(resp))
    return {"id": id_pagina, "status": novo}


def criar(titulo: str, status: str = "Fazer") -> dict:
    cfg = _cfg()
    titulo = titulo.strip()[:200]
    if not titulo:
        raise ValueError("Falta o nome da tarefa")
    esq = _esquema_do_banco(cfg["token"], cfg["banco"])
    props = {esq["titulo"]: {"title": [{"text": {"content": titulo}}]}}
    if esq["status"]:
        props[esq["status"]] = {esq["tipo"]: {"name": next((o for o in esq["opcoes"] if o.strip() == status), status)}}
    resp = httpx.post(f"{API}/pages", headers=_cabecalho(cfg["token"]),
                      json={"parent": {"database_id": cfg["banco"]}, "properties": props}, timeout=15)
    if resp.status_code != 200:
        raise RuntimeError(_erro(resp))
    return {"id": resp.json()["id"], "titulo": titulo, "status": status}


def diagnosticar() -> None:
    """Mostra o que a integração enxerga (sem mostrar o token)."""
    try:
        cfg = _cfg()
    except NaoConfigurado as erro:
        print("FALHA:", erro, f"({ARQ})")
        return
    cab = _cabecalho(cfg["token"])
    print(f"Token: {cfg['token'][:4]}…{cfg['token'][-3:]} ({len(cfg['token'])} caracteres)")
    print("database_id no notion.json:", cfg["banco"])
    r = httpx.get(f"{API}/users/me", headers=cab, timeout=15)
    print("1) Token válido?", "SIM" if r.status_code == 200 else f"NÃO ({r.status_code}: {r.text[:150]})")
    if r.status_code == 200:
        bot = r.json()
        print("   Integração:", bot.get("name"), "| workspace:", (bot.get("bot") or {}).get("workspace_name"))
    r = httpx.post(f"{API}/search", headers=cab, json={"page_size": 50}, timeout=20)
    if r.status_code == 200:
        itens = r.json().get("results", [])
        print(f"2) Páginas/bancos que a integração enxerga: {len(itens)}")
        for it in itens:
            if it.get("object") == "database":
                nome = "".join(t.get("plain_text", "") for t in it.get("title", []))
            else:
                props = it.get("properties", {})
                tit = next((p for p in props.values() if p.get("type") == "title"), {})
                nome = "".join(t.get("plain_text", "") for t in tit.get("title", []))
            print(f"   - {it.get('object'):9} {it['id'].replace('-', '')}  {nome or '(sem título)'}")
    else:
        print("2) Busca falhou:", r.status_code, r.text[:150])
    r = httpx.get(f"{API}/databases/{cfg['banco']}", headers=cab, timeout=15)
    print("3) Acessa a Lista de tarefas?", "SIM" if r.status_code == 200 else f"NÃO ({r.status_code}: {r.json().get('message', '')[:200]})")


if __name__ == "__main__":
    import sys
    if "--diagnosticar" in sys.argv:
        diagnosticar()
