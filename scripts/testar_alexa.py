"""Testes da Etapa 3: rota da Alexa, segurança do túnel e respostas faladas.

Roda no PC com o Python do venv do OpenJarvis (scripts/testar-alexa.bat).
Parte 1 testa o servidor de verdade (porta 8081, a que o túnel expõe).
Parte 2 simula pedidos da Alexa dentro deste processo (sem assinatura).
Parte 3 testa a conferência de assinatura com um certificado falso de teste.
"""
import asyncio, base64, json, re, subprocess, sys, time, tomllib, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
PASTA = Path.home() / ".openjarvis"
resultados = []


def ok(nome, cond, detalhe=""):
    resultados.append((nome, bool(cond), detalhe))
    print(("PASSOU " if cond else "FALHOU ") + nome + (f" | {detalhe}" if detalhe else ""), flush=True)


def chamar(url, metodo="GET", corpo=None, timeout=15):
    req = urllib.request.Request(url, data=corpo, method=metodo, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


# ------------------------------------------------ 0. configuração segura
cfg = tomllib.loads((PASTA / "config.toml").read_text(encoding="utf-8"))
ferramentas = cfg.get("tools", {}).get("enabled", [])
ok("shell_exec, code_interpreter e file_read desligados no config.toml",
   not {"shell_exec", "code_interpreter", "file_read"} & set(ferramentas), f"ligadas: {ferramentas}")

# ------------------------------------------------ 1. servidor de verdade
hub_proc = None
try:
    chamar("http://127.0.0.1:8081/alexa", "POST", b"{}", timeout=3)
except Exception:
    hub_proc = subprocess.Popen([sys.executable, "-m", "hub", "--sem-navegador", "--sem-tunel"], cwd=REPO,
                                stdout=open(PASTA / "hub-teste.log", "w"), stderr=subprocess.STDOUT)
    for _ in range(40):
        time.sleep(0.5)
        try:
            chamar("http://127.0.0.1:8081/alexa", "POST", b"{}", timeout=3); break
        except Exception:
            pass

pedido_falso = json.dumps({"request": {"type": "LaunchRequest", "timestamp": datetime.now(timezone.utc).isoformat()}}).encode()
try:
    st, corpo = chamar("http://127.0.0.1:8081/alexa", "POST", pedido_falso)
    ok("Porta 8081 recusa pedido sem assinatura da Amazon", st == 400, f"HTTP {st}")
    for rota in ["/", "/api/clima", "/api/agenda", "/docs", "/openapi.json", "/app.js"]:
        st, _ = chamar("http://127.0.0.1:8081" + rota)
        ok(f"Porta 8081 não expõe {rota}", st in (404, 405), f"HTTP {st}")
    st, _ = chamar("http://127.0.0.1:8080/api/eventos")
    ok("Hub (8080) tem a rota de recados da tela", st == 200)
except Exception as e:
    ok("Servidor da Alexa no ar", False, repr(e))

# ------------------------------------------------ 2. pedidos simulados
from fastapi.testclient import TestClient
import hub.alexa as alexa
from hub import eventos

SKILL = "amzn1.ask.skill.teste"
alexa.VERIFICAR_ASSINATURA = False                      # só neste processo de teste
alexa.config_alexa = lambda: {"skill_id": SKILL}
alexa.tela.abrir_tela = lambda: None                    # não abre o Edge durante o teste
cliente = TestClient(alexa.app)
cliente.__enter__()  # mantém um único loop: a tarefa da IA continua entre os pedidos


def pedir(tipo="IntentRequest", intent=None, slots=None, skill=SKILL):
    req = {"type": tipo, "timestamp": datetime.now(timezone.utc).isoformat(), "locale": "pt-BR"}
    if intent:
        req["intent"] = {"name": intent, "slots": {k: {"name": k, "value": v} for k, v in (slots or {}).items()}}
    corpo = {"version": "1.0", "context": {"System": {"application": {"applicationId": skill},
                                                      "user": {"userId": "amzn1.ask.account.teste"}}},
             "request": req}
    r = cliente.post("/alexa", json=corpo)
    if r.status_code != 200:
        return r.status_code, "", None
    resp = r.json()["response"]
    return 200, resp.get("outputSpeech", {}).get("text", ""), resp


st, texto, resp = pedir("LaunchRequest")
ok("Abrir a skill (Alexa, abre o Jarvis)", st == 200 and texto and resp["shouldEndSession"] is False, texto)

st, texto, resp = pedir(intent="AgendaIntent", slots={"dia": "hoje"})
ok("Agenda de hoje", st == 200 and len(texto) > 10 and "Não consegui" not in texto, texto)
ok("Card simples para a tela do Echo Spot", resp and resp.get("card", {}).get("type") == "Simple", resp and resp["card"]["title"])
st, texto, _ = pedir(intent="AgendaIntent", slots={"dia": "amanhã"})
ok("Agenda de amanhã", st == 200 and texto.startswith("Amanhã"), texto)

st, texto, _ = pedir(intent="ClimaIntent")
ok("Clima em graus Celsius, com dados reais", st == 200 and "graus" in texto and not re.search(r"°\s*F|Fahrenheit", texto), texto)

inicio = time.time()
st, texto, _ = pedir(intent="ResumoIntent")
duracao = time.time() - inicio
ok("Resumo do dia (saudação + clima + agenda + notícias)", st == 200 and "Thiago" in texto and "graus" in texto, texto[:160])
ok("Resumo do dia responde em menos de 8 s (limite da Alexa)", duracao < 8, f"{duracao:.1f} s")

eventos.consumir()
st, texto, _ = pedir(intent="BomDiaIntent")
ok("Bom dia manda recado para a tela", st == 200 and any(e["tipo"] == "bom_dia" for e in eventos.consumir()), texto)

st, _, _ = pedir(intent="AgendaIntent", skill="amzn1.ask.skill.de-outra-pessoa")
ok("Recusa skill com outro ID", st == 403, f"HTTP {st}")

alexa.config_alexa = lambda: {"skill_id": SKILL, "user_id": "amzn1.ask.account.outro"}
st, _, _ = pedir(intent="AgendaIntent")
ok("Recusa usuário diferente quando user_id está travado", st == 403, f"HTTP {st}")
alexa.config_alexa = lambda: {"skill_id": SKILL}

st, texto, _ = pedir(intent="AMAZON.HelpIntent")
ok("Ajuda", st == 200 and "hoje" in texto.lower(), texto[:80])
st, texto, _ = pedir(intent="AMAZON.FallbackIntent")
ok("Fallback não quebra", st == 200 and texto, texto[:80])

st, texto, _ = pedir(intent="PerguntaComoIntent", slots={"pergunta": "vai estar o tempo amanhã"})
ok("Pergunta sobre clima vai para os dados, não para a IA", st == 200 and "graus" in texto, texto[:80])
st, texto, _ = pedir(intent="PerguntaQualIntent", slots={"pergunta": "é minha agenda amanhã"})
ok("Pergunta sobre agenda vai para os dados, não para a IA", st == 200 and texto.startswith("Amanhã"), texto[:80])

# Pergunta livre: a IA local pode demorar mais que 5,5 s na primeira vez (modelo carregando).
inicio = time.time()
st, texto, resp = pedir(intent="PerguntaQualIntent", slots={"pergunta": "é a capital da França"})
primeira = time.time() - inicio
ok("Pergunta livre responde dentro do limite (resposta ou 'ainda tô pensando')", st == 200 and primeira < 8, f"{primeira:.1f} s: {texto[:120]}")
tentativas = 0
while st == 200 and resp and resp["shouldEndSession"] is False and tentativas < 12:
    tentativas += 1
    st, texto, resp = pedir(intent="AMAZON.YesIntent")
ok("IA local responde certo (Paris)", "paris" in texto.lower(), texto[:160])
ok("Resposta da IA sem markdown e curta", not re.search(r"[*#`]", texto) and len(texto) <= 500, f"{len(texto)} caracteres")

# ------------------------------------------------ 3. assinatura (certificado de teste)
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
from cryptography.x509.verification import Store
from hub import verificacao as v

for url, esperado in [
    ("https://s3.amazonaws.com/echo.api/echo-api-cert.pem", True),
    ("https://S3.AMAZONAWS.COM/echo.api/echo-api-cert.pem", True),
    ("https://s3.amazonaws.com:443/echo.api/../echo.api/echo-api-cert.pem", True),
    ("http://s3.amazonaws.com/echo.api/echo-api-cert.pem", False),
    ("https://notamazon.com/echo.api/echo-api-cert.pem", False),
    ("https://s3.amazonaws.com/EcHo.aPi/echo-api-cert.pem", False),
    ("https://s3.amazonaws.com:563/echo.api/echo-api-cert.pem", False),
    ("https://s3.amazonaws.com/echo.api/../invalid.pem", False),
]:
    try:
        v.validar_url_certificado(url); passou = True
    except v.AssinaturaInvalida:
        passou = False
    ok(f"URL do certificado {'aceita' if esperado else 'recusada'}: {url}", passou == esperado)


def gerar_cadeia(nome):
    agora = datetime.now(timezone.utc)
    ch_raiz = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    nome_raiz = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Raiz de teste")])
    raiz = (x509.CertificateBuilder().subject_name(nome_raiz).issuer_name(nome_raiz)
            .public_key(ch_raiz.public_key()).serial_number(1)
            .not_valid_before(agora - timedelta(days=1)).not_valid_after(agora + timedelta(days=30))
            .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
            .add_extension(x509.KeyUsage(False, False, False, False, False, True, True, False, False), critical=True)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(ch_raiz.public_key()), critical=False)
            .sign(ch_raiz, hashes.SHA256()))
    ch = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    folha = (x509.CertificateBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, nome)]))
             .issuer_name(nome_raiz).public_key(ch.public_key()).serial_number(2)
             .not_valid_before(agora - timedelta(days=1)).not_valid_after(agora + timedelta(days=30))
             .add_extension(x509.SubjectAlternativeName([x509.DNSName(nome)]), critical=False)
             .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
             .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ch_raiz.public_key()), critical=False)
             .sign(ch_raiz, hashes.SHA256()))
    return raiz, folha, ch


def assinatura_confere(nome_cert, corpo_assinado, corpo_enviado):
    raiz, folha, chave = gerar_cadeia(nome_cert)
    pem = folha.public_bytes(serialization.Encoding.PEM)
    url = "https://s3.amazonaws.com/echo.api/teste-" + nome_cert + ".pem"
    v._cache_pem[url] = pem
    assinatura = base64.b64encode(chave.sign(corpo_assinado, padding.PKCS1v15(), hashes.SHA256())).decode()
    cab = {"signaturecertchainurl": url, "signature-256": assinatura}
    try:
        asyncio.run(v.verificar_pedido(cab, corpo_enviado, datetime.now(timezone.utc).isoformat(), raizes=Store([raiz])))
        return True
    except v.AssinaturaInvalida:
        return False


corpo = b'{"request": {"type": "LaunchRequest"}}'
ok("Assinatura certa é aceita", assinatura_confere("echo-api.amazon.com", corpo, corpo))
ok("Corpo alterado depois de assinado é recusado", not assinatura_confere("echo-api.amazon.com", corpo, corpo + b" "))
ok("Certificado com outro nome é recusado", not assinatura_confere("golpe.example.com", corpo, corpo))
try:
    v.verificar_horario((datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()); velho_aceito = True
except v.AssinaturaInvalida:
    velho_aceito = False
ok("Pedido de 5 minutos atrás é recusado (reenvio)", not velho_aceito)

# ------------------------------------------------ 4. segredos fora do repo
try:
    saida = subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True, text=True).stdout
    ok("alexa.json fora do Git", "alexa.json" not in saida)
    arq = PASTA / "connectors" / "alexa.json"
    if arq.exists():
        a = json.loads(arq.read_text(encoding="utf-8-sig"))
        conteudo = "".join(p.read_text(encoding="utf-8", errors="ignore") for p in REPO.rglob("*")
                           if p.is_file() and ".git" not in p.parts and p.suffix in {".py", ".js", ".json", ".toml", ".md", ".bat", ".ps1"})
        segredos = [s for s in (a.get("skill_id"), a.get("user_id"), a.get("ngrok_dominio")) if s]
        ok("ID da skill, usuário e domínio do túnel não aparecem no repo", not any(s in conteudo for s in segredos))
except Exception as e:
    ok("Segredos fora do repositório", False, repr(e))

if hub_proc:
    hub_proc.terminate()
passou = sum(1 for _, c, _ in resultados if c)
print(f"\nRESULTADO: {passou}/{len(resultados)} testes passaram")
(PASTA / "testes-alexa-resultado.txt").write_text(
    "\n".join(("PASSOU " if c else "FALHOU ") + n + (f" | {d}" if d else "") for n, c, d in resultados)
    + f"\n\nRESULTADO: {passou}/{len(resultados)}", encoding="utf-8")
