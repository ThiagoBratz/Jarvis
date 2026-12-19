"""Testes da Etapa 3.3 (orbe interativo, agenda com escrita, Notion, Spotify, bandeja).

Roda com o Python do venv do OpenJarvis, de dentro da pasta do repo:
    python scripts/testar_etapa33.py
Parte 1: regras (sem internet). Parte 2: o Hub rodando em 127.0.0.1:8080.
Nada aqui cria, apaga ou toca nada: só lê.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ok = falhas = 0


def checar(nome: str, condicao: bool, detalhe: str = "") -> None:
    global ok, falhas
    if condicao:
        ok += 1
        print(f"  OK    {nome}")
    else:
        falhas += 1
        print(f"  FALHA {nome} {detalhe}")


def aviso(nome: str, texto: str) -> None:
    print(f"  ----  {nome}: {texto}")


print("Parte 1: entender pedidos (sem internet)")
from hub.agenda_texto import interpretar  # noqa: E402
from hub.comandos_pc import classificar  # noqa: E402

agora = datetime(2026, 12, 18, 10, 0)   # sexta, 10h
casos = [
    ("marca dentista amanhã às 15h", ("criar", "Dentista", "2026-12-19", "15:00", "16:00")),
    ("adiciona reunião com Pedro segunda das 14 às 16", ("criar", "Reunião com Pedro", "2026-12-21", "14:00", "16:00")),
    ("coloca na agenda aniversário da Ana dia 25", ("criar", "Aniversário da Ana", "2026-12-25", "", "")),
    ("agendar aula de inglês 20/12 às 19h30 por 2 horas", ("criar", "Aula de inglês", "2026-12-20", "19:30", "21:30")),
    ("marca call às 3 da tarde", ("criar", "Call", "2026-12-18", "15:00", "16:00")),
    ("desmarca o dentista de amanhã", ("remover", "Dentista", "2026-12-19", "", "")),
]
for texto, (acao, titulo, data, ini, fim) in casos:
    p = interpretar(texto, agora)
    d = p.para_dict() if p else {}
    checar(f"agenda: {texto!r}", bool(p) and (d["acao"], d["titulo"], d["data"], d["inicio"], d["fim"]) == (acao, titulo, data, ini, fim), str(d))
for texto in ["cancela", "cancela isso", "agenda de amanhã", "coloca uma música"]:
    checar(f"não é agenda: {texto!r}", interpretar(texto, agora) is None)

for texto, esperado in [("toca música", ("musica", "tocar")), ("pausa", ("musica", "pausa")), ("próxima", ("musica", "proxima")),
                        ("toca Djavan", ("musica", "tocar")), ("minhas tarefas", ("tarefas", None)),
                        ("adiciona tarefa estudar FastAPI", ("tarefa_criar", None)), ("marca dentista amanhã às 9", ("agenda_criar", None))]:
    r = classificar(texto) or {}
    checar(f"comando: {texto!r}", (r.get("acao"), r.get("controle")) == esperado, str(r))
for texto in ["que horas são", "como está o clima", "bom dia", "para"]:
    checar(f"fica com o comandos.py: {texto!r}", classificar(texto) is None)

print("\nParte 2: Hub rodando (127.0.0.1:8080)")


def pegar(caminho: str, metodo: str = "GET", corpo: dict | None = None):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    req = urllib.request.Request(f"http://127.0.0.1:8080{caminho}", data=dados, method=metodo,
                                 headers={"Content-Type": "application/json"} if dados else {})
    with urllib.request.urlopen(req, timeout=30) as r:
        texto = r.read().decode("utf-8")
        return r.status, (json.loads(texto) if r.headers.get_content_type() == "application/json" else texto)


try:
    st, pagina = pegar("/")
    checar("página nova (v3.4) com Notion, Spotify, orbe interativo e barra de ícones", st == 200 and "card-notion" in pagina and "card-musica" in pagina and "orbe.js?v=3.4" in pagina and "calendario" in pagina)
    st, js = pegar("/orbe.js?v=3.4")
    checar("orbe.js interativo (arrastar, mouse, onda)", "aoClicar" in js and "pointerdown" in js and "onda(" in js)
    st, cenas = pegar("/cenas.js?v=3.4")
    checar("transições e mapa em canvas", "varredura-luz" in cenas and "desenharMapa" in cenas and "preCarregarMapa" in cenas)

    st, ag = pegar("/api/agenda")
    checar("agenda responde", st == 200 and "configurado" in ag)
    if ag.get("escrita"):
        checar("agenda lida pela API do Google (com id para apagar)", all("id" in e for e in ag["hoje"] + ag["amanha"]))
    else:
        aviso("agenda com escrita", "ainda não autorizada (scripts\\configurar-google-agenda.bat)")

    try:
        st, no = pegar("/api/notion")
    except urllib.error.HTTPError as erro:
        st, no = 200, {"configurado": False, "erro": erro.read().decode("utf-8", "replace")[:200]}
        aviso("Notion", f"configurado, mas a integração ainda não enxerga a lista: {no['erro']}")
    checar("Notion responde", st == 200 and "configurado" in no)
    if no.get("configurado"):
        checar("Notion: lista de tarefas com contagem", "tarefas" in no and "contagem" in no, str(no)[:200])
    elif "erro" not in no:
        aviso("Notion", "ainda sem token (scripts\\configurar-notion.bat)")

    st, mu = pegar("/api/musica")
    checar("Spotify/controle de mídia responde", st == 200 and "disponivel" in mu)
    checar("controle de mídia do Windows (winrt) instalado", mu.get("disponivel") is True, str(mu))
    aviso("tocando agora", f"{mu.get('titulo') or '(nada)'} · {mu.get('artista', '')} · capa={'sim' if mu.get('capa') else 'não'}")

    st, cmd = pegar("/api/comando", "POST", {"texto": "minhas tarefas"})
    checar("comando de voz novo chega no Hub (tarefas)", st == 200 and cmd.get("acao") == "tarefas")
except OSError as erro:
    checar("Hub no ar em 127.0.0.1:8080", False, str(erro))

print("\nParte 3: bandeja e atalhos")
try:
    import pystray  # noqa: F401
    import PIL  # noqa: F401
    checar("pystray + pillow instalados", True)
except ImportError as erro:
    checar("pystray + pillow instalados", False, str(erro))
inicializar = Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / "JARVIS (bandeja).lnk"
checar("atalho na pasta Inicializar (liga com o Windows)", inicializar.exists(), str(inicializar))
menu = Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "JARVIS.lnk"
checar("atalho JARVIS no Menu Iniciar", menu.exists())

print(f"\nResultado: {ok} OK, {falhas} falha(s)")
sys.exit(1 if falhas else 0)
