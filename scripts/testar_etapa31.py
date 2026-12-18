"""Testes da Etapa 3.1: tela nova, e-mail, comandos de voz, notícias com imagem e mapa.

Roda no PC com o Python do venv do OpenJarvis (scripts/testar-etapa31.bat).
Usa o Hub de verdade (liga sem navegador se estiver desligado).
"""
import json, subprocess, sys, time, urllib.request, urllib.error
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))  # para "from hub import correio" funcionar rodando de qualquer pasta
PASTA = Path.home() / ".openjarvis"
BASE = "http://127.0.0.1:8080"
resultados = []


def ok(nome, cond, detalhe=""):
    resultados.append((nome, bool(cond), detalhe))
    print(("PASSOU " if cond else "FALHOU ") + nome + (f" | {detalhe}" if detalhe else ""), flush=True)


def chamar(rota, metodo="GET", corpo=None, timeout=30, bruto=None):
    dados = bruto if bruto is not None else (json.dumps(corpo).encode() if corpo is not None else None)
    tipo = "application/octet-stream" if bruto is not None else "application/json"
    req = urllib.request.Request(BASE + rota, data=dados, method=metodo, headers={"Content-Type": tipo})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


hub_proc = None
try:
    chamar("/api/status", timeout=3)
except Exception:
    hub_proc = subprocess.Popen([sys.executable, "-m", "hub", "--sem-navegador", "--sem-tunel"], cwd=REPO,
                                stdout=open(PASTA / "hub-teste.log", "w"), stderr=subprocess.STDOUT)
    for _ in range(40):
        time.sleep(0.5)
        try:
            chamar("/api/status", timeout=3); break
        except Exception:
            pass

# 1. Arquivos da tela nova
for arq in ["/", "/style.css", "/orbe.js", "/cenas.js", "/app.js", "/favicon.png"]:
    st, corpo = chamar(arq)
    ok(f"Arquivo {arq}", st == 200 and len(corpo) > 300, f"{len(corpo)} bytes")
st, corpo = chamar("/app.js")
ok("Bug antigo corrigido (setInterval fora do desenho do orbe)", b"requestAnimationFrame(desenharOrbe)" not in corpo)

# 2. Clima com previsão de 24 h, próximos dias e coordenadas (cena do escaneio)
try:
    st, corpo = chamar("/api/clima"); c = json.loads(corpo)
    ok("Clima: 24 h para o gráfico", len(c.get("horas", [])) >= 8, f"{len(c.get('horas', []))} pontos")
    ok("Clima: próximos dias", len(c.get("dias", [])) >= 3, ", ".join(f"{d['dia']} {d['minima']}/{d['maxima']}" for d in c.get("dias", [])))
    ok("Clima: coordenadas para o mapa", isinstance(c.get("lat"), (int, float)) and isinstance(c.get("lon"), (int, float)), f"{c.get('lat')}, {c.get('lon')}")
    # 3. Camada de nuvens pelo Hub (a chave não vai para o navegador)
    import math
    z, lat, lon = 9, c["lat"], c["lon"]
    x = int((lon + 180) / 360 * 2**z)
    y = int((1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * 2**z)
    st, corpo = chamar(f"/api/mapa/clouds_new/{z}/{x}/{y}.png")
    ok("Mapa de nuvens pelo Hub (PNG)", st == 200 and corpo[:4] == b"\x89PNG", f"HTTP {st}, {len(corpo)} bytes")
    st, _ = chamar(f"/api/mapa/qualquer/{z}/{x}/{y}.png")
    ok("Mapa recusa camada desconhecida", st == 404, f"HTTP {st}")
except Exception as e:
    ok("Clima e mapa", False, repr(e))

# 3b. Mapa de satélite (Esri, sem chave) e bairro do escaneio
try:
    import math
    lat, lon = c.get("lat"), c.get("lon")
    if c.get("mapa"):
        lat, lon = c["mapa"]["lat"], c["mapa"]["lon"]
        ok("Bairro do escaneio encontrado", True, f"{c['mapa']['nome']}: {lat:.3f}, {lon:.3f}")
    elif (PASTA / "connectors" / "local.json").exists():
        ok("Bairro do escaneio encontrado (local.json existe mas não achou)", False)
    else:
        ok("Bairro do escaneio (opcional: rode scripts\\configurar-bairro.bat)", True, "sem bairro: mostra a cidade")
    z = 15
    x = int((lon + 180) / 360 * 2**z)
    y = int((1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * 2**z)
    url = f"https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "JARVIS-teste"}), timeout=20) as r:
        img = r.read()
    ok("Mapa de satélite (Esri) responde", r.status == 200 and len(img) > 2000 and img[:2] == b"\xff\xd8", f"{len(img)} bytes")
except Exception as e:
    ok("Mapa de satélite (Esri)", False, repr(e))

# 4. Notícias com imagem e descrição
try:
    st, corpo = chamar("/api/noticias", timeout=90); n = json.loads(corpo)["noticias"]
    com_imagem = [x for x in n[:3] if x.get("imagem", "").startswith("https://")]
    ok("Notícias: pelo menos 3", len(n) >= 3, f"{len(n)}")
    ok("Notícias: as 3 primeiras com imagem (pelo menos 2)", len(com_imagem) >= 2, f"{len(com_imagem)}/3")
    com_texto = [x for x in n[:3] if len(x.get("descricao", "")) >= 20]
    ok("Notícias: as 3 primeiras com descrição (pelo menos 2)", len(com_texto) >= 2,
       f"{len(com_texto)}/3: " + " | ".join(x.get("descricao", "")[:50] for x in n[:3]))
    import re as _re
    sujas = [x for x in n if _re.search(r"<[a-zA-Z/!]|<\s*$", x.get("descricao", ""))]
    ok("Notícias: descrição sem HTML", not sujas,
       f"{sujas[0]['fonte']}: ...{sujas[0]['descricao'][-90:]}" if sujas else (n[0].get("descricao", "") or "")[:80])
except Exception as e:
    ok("Notícias", False, repr(e))

# 5. E-mail (só leitura)
try:
    st, corpo = chamar("/api/email", timeout=60); e = json.loads(corpo)
    if st == 200 and not e.get("configurado"):
        ok("E-mail configurado (rode scripts\\configurar-email.bat)", False)
    else:
        ok("E-mail: Gmail respondeu", st == 200, e.get("detail", "") if st != 200 else f"{len(e['mensagens'])} recentes, {e['total_nao_lidos']} não lidos no total")
        if st == 200:
            ok("E-mail: cada mensagem tem remetente e assunto", all(m["remetente"] and m["assunto"] for m in e["mensagens"]))
            ok("E-mail: conta toda a caixa de entrada (não só a aba Principal)", e.get("filtro") == "is:unread in:inbox", e.get("filtro"))
            ok("E-mail: assuntos sem código de acento (=?UTF-8?...)", not any("=?" in m["assunto"] for m in e["mensagens"]),
               "; ".join(f"{m['remetente']}: {m['assunto']}" for m in e["mensagens"][:4]))
            inicio = time.time()
            while e["mensagens"] and not e.get("resumo") and time.time() - inicio < 120:
                time.sleep(5)
                e = json.loads(chamar("/api/email")[1])
            if e["mensagens"]:
                ok("E-mail: resumo da IA ficou pronto", bool(e.get("resumo")), f"{time.time() - inicio:.0f} s: {e.get('resumo')}")
                ok("E-mail: resumo sem números (contagem vem dos dados)", e.get("resumo") and not any(ch.isdigit() for ch in e["resumo"]), e.get("resumo"))
            # Somente leitura: o número de não lidos não pode mudar por causa do JARVIS
            antes = e["total_nao_lidos"]
            from hub import correio
            cfg = json.loads((PASTA / "connectors" / "email.json").read_text(encoding="utf-8-sig"))
            depois = correio.ler_nao_lidos(cfg)["total_nao_lidos"]
            ok("E-mail: ler não marca nada como lido", depois >= antes, f"antes {antes}, depois {depois}")
except Exception as e:
    ok("E-mail", False, repr(e))

# 5b. Voz local (Whisper): áudio de silêncio -> texto vazio, sem erro
try:
    st, corpo = chamar("/api/status"); ok("Whisper instalado (faster-whisper)", json.loads(corpo).get("voz_local"), "rode scripts\\instalar-dependencias.bat se falhar")
    import array
    silencio = array.array("f", [0.0] * 16000).tobytes()      # 1 s de silêncio, float32 16 kHz
    t0 = time.time()
    st, corpo = chamar("/api/ouvir", "POST", None, timeout=600, bruto=silencio)
    r = json.loads(corpo)
    ok("Voz local: Whisper carregado e respondendo", st == 200 and r.get("texto", None) == "", f"HTTP {st} em {time.time() - t0:.0f} s: {r}")
    st, _ = chamar("/api/ouvir", "POST", None, bruto=b"123")
    ok("Voz local: recusa áudio inválido", st == 400, f"HTTP {st}")
except Exception as e:
    ok("Voz local", False, repr(e))

# 6. Comandos de voz (o texto que o microfone reconheceu)
casos = {
    "Jarvis, como tá o tempo hoje?": "clima", "vai chover amanhã": "clima",
    "o que eu tenho amanhã": "agenda", "minha agenda": "agenda",
    "quais são as notícias": "noticias", "tenho e-mail novo?": "email",
    "bom dia": "briefing", "para": "parar", "volta": "inicio",
    "qual os meus últimos e mails": "email", "quais os meus últimos e-mails": "email",
}
for frase, esperado in casos.items():
    st, corpo = chamar("/api/comando", "POST", {"texto": frase})
    acao = json.loads(corpo).get("acao") if st == 200 else f"HTTP {st}"
    ok(f"Comando '{frase}' -> {esperado}", acao == esperado, acao)
st, corpo = chamar("/api/comando", "POST", {"texto": "qual é a capital da França"}, timeout=120)
r = json.loads(corpo)
from hub import comandos
ok("'quanto tempo dura um filme' vai para a IA (não é clima)", comandos.classificar("quanto tempo dura um filme") == "pergunta")

ok("Pergunta livre vai para a IA local", st == 200 and r.get("acao") == "pergunta" and "paris" in r.get("resposta", "").lower(), r.get("resposta", r.get("detail", ""))[:120])
# 6b. Hora, data e agenda de outro dia: vêm dos dados, nunca da IA
from datetime import date, datetime, timedelta
st, corpo = chamar("/api/comando", "POST", {"texto": "que horas são?"}); r = json.loads(corpo)
agora = datetime.now()
ok("'que horas são' responde com o relógio do PC (não a IA)", r.get("acao") == "hora" and (f"{agora.hour} horas" in r.get("fala", "") or "meia-noite" in r.get("fala", "") or "meio-dia" in r.get("fala", "") or "1 hora" in r.get("fala", "")), r.get("fala"))
st, corpo = chamar("/api/comando", "POST", {"texto": "que dia é hoje"}); r = json.loads(corpo)
ok("'que dia é hoje' responde com a data do PC", r.get("acao") == "data" and str(agora.day) in r.get("fala", ""), r.get("fala"))
domingo = date.today() + timedelta(days=(6 - date.today().weekday()) % 7 or 7) if date.today().weekday() != 6 else date.today()
st, corpo = chamar("/api/comando", "POST", {"texto": "tenho compromisso no domingo?"}); r = json.loads(corpo)
esperado = "hoje" if domingo == date.today() else ("amanha" if domingo == date.today() + timedelta(days=1) else domingo.isoformat())
ok("'tenho compromisso no domingo' olha o domingo (não amanhã)", r.get("acao") == "agenda" and r.get("dia") == esperado, f"{r.get('dia')}: {r.get('fala', '(frase da tela)')}")
st, corpo = chamar("/api/agenda"); a = json.loads(corpo)
ok("Agenda das próximas 2 semanas", len(a.get("dias", [])) == 15, f"{len(a.get('dias', []))} dias, com compromissos em: " + ", ".join(d["data"][5:] for d in a.get("dias", []) if d["eventos"]))


# 7. Segredo do e-mail fora do repositório
try:
    saida = subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True, text=True).stdout
    ok("email.json fora do Git", "email.json" not in saida)
    arq = PASTA / "connectors" / "email.json"
    if arq.exists():
        senha = json.loads(arq.read_text(encoding="utf-8-sig")).get("senha_app", "").replace(" ", "")
        conteudo = "".join(p.read_text(encoding="utf-8", errors="ignore").replace(" ", "") for p in REPO.rglob("*")
                           if p.is_file() and ".git" not in p.parts and p.suffix in {".py", ".js", ".json", ".md", ".bat", ".html", ".css", ".toml"})
        # Senha de app do Google tem 16 letras; texto curto (ou o modelo "COLE...") não é senha
        ok("Senha de app não aparece em nenhum arquivo do repo", len(senha) < 12 or "COLE" in senha.upper() or senha not in conteudo)
except Exception as e:
    ok("Segredos", False, repr(e))

if hub_proc:
    hub_proc.terminate()
passou = sum(1 for _, c, _ in resultados if c)
print(f"\nRESULTADO: {passou}/{len(resultados)} testes passaram")
texto = ("\n".join(("PASSOU " if c else "FALHOU ") + n + (f" | {d}" if d else "") for n, c, d in resultados)
         + f"\n\nRESULTADO: {passou}/{len(resultados)}")
(PASTA / "testes-etapa31-resultado.txt").write_text(texto, encoding="utf-8")
# Cópia na pasta do repo (ignorada pelo Git) para o Claude conferir sem acessar ~/.openjarvis
(REPO / "resultados-testes").mkdir(exist_ok=True)
(REPO / "resultados-testes" / "etapa31.txt").write_text(texto, encoding="utf-8")
