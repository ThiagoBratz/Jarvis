"""Caixa de e-mail: lê os e-mails NÃO LIDOS do Gmail, só para mostrar e resumir.

Como funciona:
- Conecta no Gmail por IMAP (imap.gmail.com) com uma "senha de app" do Google,
  guardada em ~/.openjarvis/connectors/email.json (fora do repositório):
      {"usuario": "voce@gmail.com", "senha_app": "abcd efgh ijkl mnop"}
- Abre a caixa em modo SOMENTE LEITURA (readonly=True) e busca só os cabeçalhos
  com BODY.PEEK: nada é marcado como lido, apagado ou movido.
- A busca usa a sintaxe do próprio Gmail (X-GM-RAW), por padrão
  "is:unread in:inbox": tudo o que está não lido na caixa de entrada, de
  qualquer categoria (Principal, Atualizações, Promoções...), igual ao que
  aparece no Gmail sem abas. Dá para trocar em "filtro" no email.json.

Princípio do projeto: a CONTAGEM e a lista vêm dos dados; a IA só resume os
assuntos em uma frase (e isso roda em segundo plano, para a tela não esperar).
"""

from __future__ import annotations

import email
import hashlib
import imaplib
import re
import threading
from email.header import decode_header
from email.utils import parseaddr, parsedate_to_datetime

from hub import ia

FILTRO_PADRAO = "is:unread in:inbox"
# Filtro antigo (até 17/12/2026): só a categoria Principal. Deixava de fora e-mails
# que o Gmail classifica como "Atualizações" (alerta de segurança, academia...).
FILTROS_ANTIGOS = {"is:unread category:primary newer_than:3d", "is:unread category:primary"}
MAXIMO_PADRAO = 15

PROMPT_RESUMO = (
    "Abaixo estão remetentes e assuntos de e-mails não lidos do Thiago. Escreva UMA "
    "frase curta, em português do Brasil e informal, dizendo sobre o que eles são, "
    "agrupando por tema (exemplo: 'Tem cobrança do banco, novidades da faculdade e "
    "promoções de loja.'). Não use números, datas, listas, markdown nem emojis. Não "
    "invente nada que não esteja na lista.\n\n{lista}"
)

_trava = threading.Lock()
_resumos: dict[str, str] = {}       # assinatura da lista -> frase da IA
_resumindo: set[str] = set()


def _texto_cabecalho(valor) -> str:
    """Decodifica assuntos/nomes como "=?UTF-8?Q?Seguran=C3=A7a?=" (acentos em e-mail)."""
    if not valor:
        return ""
    valor = str(valor)
    try:
        partes = []
        for pedaco, charset in decode_header(valor):
            if isinstance(pedaco, bytes):
                pedaco = pedaco.decode(charset or "utf-8", errors="replace")
            partes.append(pedaco)
        # Junta sem colocar espaço entre os pedaços ("seguran" + "ç" + "a" = "segurança")
        return re.sub(r"\s+", " ", "".join(partes)).strip()
    except Exception:  # noqa: BLE001 - cabeçalho mal formado: usa como veio
        return valor.strip()


def _nome_remetente(valor: str) -> str:
    nome, endereco = parseaddr(_texto_cabecalho(valor))
    nome = nome.strip().strip('"')
    if nome:
        return nome
    if "@" not in endereco:
        return endereco or "Desconhecido"
    # Sem nome: usa o site (fatura@nubank.com.br -> Nubank)
    genericos = {"mail", "email", "e", "m", "em", "news", "info", "noreply", "no-reply", "mailer", "send", "bounce"}
    partes = [p for p in endereco.split("@", 1)[1].lower().split(".") if p and p not in genericos]
    return partes[0].capitalize() if partes else endereco.split("@")[0]


def _buscar(cliente: imaplib.IMAP4_SSL, filtro: str) -> list[bytes]:
    # X-GM-RAW = mesma busca da caixa de pesquisa do Gmail
    status, dados = cliente.uid("SEARCH", "X-GM-RAW", f'"{filtro}"')
    if status != "OK" or not dados or not dados[0]:
        return []
    return dados[0].split()


def ler_nao_lidos(cfg: dict) -> dict:
    """Conecta, lê os cabeçalhos e desconecta. Roda numa thread (é bloqueante)."""
    usuario = str(cfg.get("usuario", "")).strip()
    senha = re.sub(r"\s+", "", str(cfg.get("senha_app", "")))  # o Google mostra com espaços
    filtro = str(cfg.get("filtro") or FILTRO_PADRAO).strip()
    if filtro in FILTROS_ANTIGOS:   # email.json criado com o modelo antigo
        filtro = FILTRO_PADRAO
    maximo = int(cfg.get("max") or MAXIMO_PADRAO)

    cliente = imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=20)
    try:
        cliente.login(usuario, senha)
        cliente.select("INBOX", readonly=True)  # somente leitura
        uids = _buscar(cliente, filtro)
        total = len(uids)                       # quantos não lidos o filtro achou
        recentes = list(reversed(uids[-maximo:]))  # mais novos primeiro
        mensagens = []
        if recentes:
            status, dados = cliente.uid(
                "FETCH", b",".join(recentes).decode(),
                "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])",  # PEEK: não marca como lido
            )
            for parte in dados if status == "OK" else []:
                if not isinstance(parte, tuple):
                    continue
                msg = email.message_from_bytes(parte[1])
                try:
                    quando = parsedate_to_datetime(msg.get("Date")).astimezone()
                    hora = quando.strftime("%H:%M")
                    ordem = quando.timestamp()
                except Exception:  # noqa: BLE001
                    hora, ordem = "", 0.0
                mensagens.append({
                    "remetente": _nome_remetente(msg.get("From", "")),
                    "assunto": _texto_cabecalho(msg.get("Subject")) or "(sem assunto)",
                    "hora": hora,
                    "_ordem": ordem,
                })
        mensagens.sort(key=lambda m: m.pop("_ordem"), reverse=True)
    finally:
        try:
            cliente.logout()
        except Exception:  # noqa: BLE001
            pass
    return {"recentes": len(uids), "total_nao_lidos": total, "mensagens": mensagens, "filtro": filtro}


def assinatura(mensagens: list[dict]) -> str:
    base = "|".join(f"{m['remetente']}:{m['assunto']}" for m in mensagens)
    return hashlib.sha1(base.encode("utf-8")).hexdigest()


def resumo_pronto(mensagens: list[dict]) -> str | None:
    if not mensagens:
        return None
    return _resumos.get(assinatura(mensagens))


def resumir_em_segundo_plano(mensagens: list[dict]) -> None:
    """Pede o resumo à IA sem travar a tela. Quando ficar pronto, o próximo
    /api/email já vem com ele."""
    if not mensagens:
        return
    chave = assinatura(mensagens)
    with _trava:
        if chave in _resumos or chave in _resumindo:
            return
        _resumindo.add(chave)

    def trabalho():
        lista = "\n".join(f"- {m['remetente']}: {m['assunto']}" for m in mensagens[:12])
        try:
            frase = ia.limpar(ia.perguntar(PROMPT_RESUMO.format(lista=lista), max_tokens=120), 260)
        except Exception:  # noqa: BLE001 - Ollama desligado etc.: fica sem resumo
            frase = ""
        with _trava:
            _resumindo.discard(chave)
            if frase:
                _resumos[chave] = frase
                if len(_resumos) > 20:  # guarda só os últimos
                    _resumos.pop(next(iter(_resumos)))

    threading.Thread(target=trabalho, daemon=True, name="resumo-emails").start()


def resumindo(mensagens: list[dict]) -> bool:
    return bool(mensagens) and assinatura(mensagens) in _resumindo

