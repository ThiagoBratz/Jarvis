"""Testes da Etapa 2: servidor (Hub), fontes e briefing gerado pela IA."""
import json, os, re, subprocess, sys, time, urllib.request, urllib.error
from pathlib import Path

BASE = "http://127.0.0.1:8080"
PASTA = Path.home() / ".openjarvis"
REPO = Path.home() / "Projetos" / "Jarvis"
resultados = []

def ok(nome, cond, detalhe=""):
    resultados.append((nome, bool(cond), detalhe))
    print(("PASSOU " if cond else "FALHOU ") + nome + (f" | {detalhe}" if detalhe else ""), flush=True)

def chamar(rota, metodo="GET", timeout=30):
    req = urllib.request.Request(BASE + rota, method=metodo)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read()

# 1. Servidor no ar (liga sem navegador se estiver desligado)
hub_proc = None
try:
    chamar("/api/status")
except Exception:
    py = sys.executable
    hub_proc = subprocess.Popen([py, "-m", "hub", "--sem-navegador", "--sem-tunel"], cwd=REPO,
                                stdout=open(PASTA / "hub-teste.log", "w"), stderr=subprocess.STDOUT)
    for _ in range(40):
        time.sleep(0.5)
        try:
            chamar("/api/status"); break
        except Exception:
            pass
try:
    st, corpo = chamar("/api/status"); ok("Hub responde em 127.0.0.1:8080", st == 200)
except Exception as e:
    ok("Hub responde em 127.0.0.1:8080", False, repr(e)); sys.exit(1)

# 2. Página e arquivos estáticos
for arq in ["/", "/style.css", "/app.js"]:
    try:
        st, corpo = chamar(arq); ok(f"Arquivo {arq}", st == 200 and len(corpo) > 500, f"{len(corpo)} bytes")
    except Exception as e:
        ok(f"Arquivo {arq}", False, repr(e))

# 3. Clima
try:
    st, corpo = chamar("/api/clima"); c = json.loads(corpo)
    ok("Clima configurado", c.get("configurado"))
    ok("Clima em Celsius (valor plausível)", -5 <= c.get("temperatura", 999) <= 45, f"{c.get('temperatura')} graus, {c.get('descricao')}, {c.get('cidade')}")
    ok("Previsão das próximas horas", len(c.get("previsao", [])) >= 3, f"{len(c.get('previsao', []))} horários")
    (PASTA / "teste-clima.json").write_text(json.dumps(c, ensure_ascii=False), encoding="utf-8")
except Exception as e:
    ok("Clima", False, repr(e))

# 4. Agenda
try:
    st, corpo = chamar("/api/agenda"); a = json.loads(corpo)
    ok("Agenda configurada", a.get("configurado"))
    todos = a.get("hoje", []) + a.get("amanha", [])
    chaves = [(e["titulo"], e["inicio"]) for e in a.get("hoje", [])]
    ok("Agenda sem duplicados (hoje)", len(chaves) == len(set(chaves)), f"hoje={len(a.get('hoje', []))} amanhã={len(a.get('amanha', []))}")
    ok("Agenda com eventos de hoje ou amanhã", len(todos) > 0)
    (PASTA / "teste-agenda.json").write_text(json.dumps(a, ensure_ascii=False), encoding="utf-8")
except Exception as e:
    ok("Agenda", False, repr(e))

# 5. Notícias
try:
    st, corpo = chamar("/api/noticias", timeout=60); n = json.loads(corpo)["noticias"]
    fontes = sorted({x["fonte"] for x in n})
    ok("Notícias das últimas 24 h", len(n) >= 3, f"{len(n)} notícias de {fontes}")
    ok("Duas fontes (Agência Brasil e Tecnoblog)", len(fontes) >= 2, str(fontes))
    agora = time.strftime("%H:%M")
    ok("Horário das notícias no fuso local (nenhuma no futuro)", all(x["hora"] <= agora or x["hora"] >= "22:00" for x in n), f"agora {agora}, mais recente {n[0]['hora'] if n else '-'}")
except Exception as e:
    ok("Notícias", False, repr(e))

# 6. Briefing novo gerado pela IA (com a persona nova)
try:
    t0 = time.time()
    st, corpo = chamar("/api/briefing/gerar", "POST", timeout=600)
    b = json.loads(corpo); texto = b.get("texto", "")
    ok("Briefing gerado", b.get("disponivel") and b.get("de_hoje") and len(texto) > 40, f"{time.time() - t0:.0f} s")
    ok("Sem Fahrenheit", not re.search(r"°\s*F\b|Fahrenheit", texto, re.I))
    ok("Sem 'sir'", not re.search(r"\bsir\b", texto, re.I))
    ok("Em português", sum(texto.lower().count(w) for w in [" de ", " que ", " não ", " com ", " para "]) >= 3)
    paragrafos = [p.strip() for p in texto.split("\n\n") if p.strip()]
    ok("Sem parágrafos repetidos no texto da IA", len(paragrafos) == len(set(paragrafos)), f"{len(paragrafos)} parágrafo(s)")
    ok("IA não fala de clima", not re.search(r"\b(graus|temperatura|chuva|frio|calor)\b", texto, re.I))
    (PASTA / "teste-briefing.txt").write_text(texto, encoding="utf-8")
except Exception as e:
    ok("Briefing gerado", False, repr(e))

# 7. Segredos fora do repositório
try:
    saida = subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True, text=True).stdout
    ok("weather.json e agenda.json fora do Git", "weather.json" not in saida and "agenda.json" not in saida)
    conteudo = "".join(p.read_text(encoding="utf-8", errors="ignore") for p in REPO.rglob("*") if p.is_file() and ".git" not in p.parts and p.suffix in {".py", ".js", ".json", ".toml", ".md", ".bat", ".ps1", ".html", ".css"})
    w = json.loads((PASTA / "connectors" / "weather.json").read_text(encoding="utf-8-sig"))
    g = json.loads((PASTA / "connectors" / "agenda.json").read_text(encoding="utf-8-sig"))
    ok("Chave do clima e link da agenda não aparecem em nenhum arquivo do repo", w["api_key"] not in conteudo and g["ics_url"] not in conteudo)
except Exception as e:
    ok("Segredos fora do repositório", False, repr(e))

if hub_proc:
    hub_proc.terminate()
passou = sum(1 for _, c, _ in resultados if c)
print(f"\nRESULTADO: {passou}/{len(resultados)} testes passaram")
