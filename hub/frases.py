"""Frases faladas montadas a partir dos dados reais, sem IA.

Mesmo princípio da tela: fato com número, data ou horário vem dos dados,
nunca do modelo. Estas funções são a versão em Python das frases do app.js,
usadas pela Alexa.
"""

from __future__ import annotations

from datetime import date, datetime


def saudacao(agora: datetime | None = None) -> str:
    h = (agora or datetime.now()).hour
    return "Bom dia" if h < 12 else "Boa tarde" if h < 18 else "Boa noite"


def hora_falada(hhmm: str) -> str:
    """'08:00' -> '8h', '13:30' -> '13h30'."""
    h, m = hhmm.split(":")
    return f"{int(h)}h" if m == "00" else f"{int(h)}h{m}"


def juntar(itens: list[str]) -> str:
    if not itens:
        return ""
    if len(itens) == 1:
        return itens[0]
    return f"{', '.join(itens[:-1])} e {itens[-1]}"


def _nomes(eventos: list[dict]) -> list[str]:
    return [e["titulo"] if e["dia_todo"] else f"{e['titulo']} às {hora_falada(e['inicio'])}" for e in eventos]


def frase_clima(c: dict) -> str:
    temps = [p["temperatura"] for p in c.get("previsao", [])]
    chuva = max([0] + [p["chuva"] for p in c.get("previsao", [])])
    frase = f"Agora faz {c['temperatura']} graus em {c['cidade']}, com {c['descricao']}."
    if temps:
        frase += f" Nas próximas horas, entre {min(temps)} e {max(temps)} graus."
    if chuva >= 30:
        frase += f" Tem {chuva}% de chance de chuva, melhor levar guarda-chuva."
    else:
        frase += " Sem chuva à vista."
    return frase


SEMANA = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
         "setembro", "outubro", "novembro", "dezembro"]


def nome_do_dia(data: date) -> str:
    """date(2026,12,20) -> "domingo, dia 20" (com "no"/"na" na frente)."""
    nome = SEMANA[data.weekday()]
    artigo = "No" if nome in ("sábado", "domingo") else "Na"
    return f"{artigo} {nome}{'-feira' if data.weekday() < 5 else ''}, dia {data.day}"


def frase_hora(agora: datetime | None = None) -> str:
    """Hora do relógio do PC, do jeito que se fala: "Agora são 23 horas e 5 minutos."."""
    agora = agora or datetime.now()
    h, m = agora.hour, agora.minute
    if h == 0:
        verbo, base = "é", "meia-noite"
    elif h == 12:
        verbo, base = "é", "meio-dia"
    elif h == 1:
        verbo, base = "é", "1 hora"
    else:
        verbo, base = "são", f"{h} horas"
    if m == 0:
        return f"Agora {verbo} {base}" + ("" if h in (0, 12) else " em ponto") + "."
    return f"Agora {verbo} {base} e {'1 minuto' if m == 1 else f'{m} minutos'}."


def frase_data(agora: datetime | None = None) -> str:
    agora = agora or datetime.now()
    nome = SEMANA[agora.weekday()] + ("-feira" if agora.weekday() < 5 else "")
    return f"Hoje é {nome}, {agora.day} de {MESES[agora.month - 1]} de {agora.year}."


def frase_agenda(agenda: dict, dia: str = "hoje") -> str:
    if dia not in ("hoje", "amanha"):
        return frase_agenda_data(agenda, dia)
    amanha = agenda.get("amanha", [])
    if dia == "amanha":
        if not amanha:
            return "Amanhã sua agenda tá livre."
        return f"Amanhã você tem {juntar(_nomes(amanha[:5]))}."

    hoje = agenda.get("hoje", [])
    agora = next((e for e in hoje if e["agora"]), None)
    resto = [e for e in hoje if not e["agora"]]
    prefixo = f"Agora é hora de {agora['titulo']}, até as {hora_falada(agora['fim'])}. " if agora else ""
    if resto:
        inicio = "Depois, hoje ainda tem" if agora else "Hoje você ainda tem"
        return f"{prefixo}{inicio} {juntar(_nomes(resto[:4]))}."
    livre = "Depois disso, hoje tá livre." if agora else "Hoje sua agenda tá livre."
    if amanha:
        return f"{prefixo}{livre} Amanhã tem {juntar(_nomes(amanha[:3]))}."
    return f"{prefixo}{livre} Amanhã também."


def frase_agenda_data(agenda: dict, data_iso: str) -> str:
    """Agenda de um dia qualquer dos próximos 8 ("o que eu tenho domingo?")."""
    data = date.fromisoformat(data_iso)
    dia = next((d for d in agenda.get("dias", []) if d["data"] == data_iso), None)
    if dia is None:
        return f"{nome_do_dia(data)}, ainda não consigo ver: eu só olho a agenda das próximas duas semanas."
    eventos = dia["eventos"]
    if not eventos:
        return f"{nome_do_dia(data)}, sua agenda tá livre."
    return f"{nome_do_dia(data)}, você tem {juntar(_nomes(eventos[:5]))}."


def frase_noticias(noticias: list[dict], quantas: int = 3) -> str:
    titulos = [n["titulo"].strip().rstrip(".") for n in noticias[:quantas] if n.get("titulo")]
    if not titulos:
        return ""
    return "As principais notícias: " + ". ".join(titulos) + "."


# ---- títulos curtos para a tela redonda do Echo Spot (cabe pouca coisa)
def titulo_clima(c: dict) -> str:
    return f"{c['temperatura']}° · {c['descricao']}"


def titulo_agenda(agenda: dict, dia: str = "hoje") -> str:
    if dia not in ("hoje", "amanha"):
        data = date.fromisoformat(dia)
        eventos = next((d["eventos"] for d in agenda.get("dias", []) if d["data"] == dia), None)
        rotulo = f"{SEMANA[data.weekday()][:3].capitalize()} {data.day:02d}/{data.month:02d}"
        if eventos is None:
            return rotulo
        return f"{rotulo}: livre" if not eventos else f"{rotulo}: {len(eventos)} compromisso" + ("s" if len(eventos) > 1 else "")
    if dia == "amanha":
        n = len(agenda.get("amanha", []))
        return "Amanhã: livre" if n == 0 else f"Amanhã: {n} compromisso" + ("s" if n > 1 else "")
    hoje = agenda.get("hoje", [])
    proximo = next((e for e in hoje if not e["agora"]), None)
    if not proximo:
        return "Hoje: livre"
    quando = "" if proximo["dia_todo"] else " " + hora_falada(proximo["inicio"])
    return f"{proximo['titulo']}{quando}"


def frase_email(e: dict) -> str:
    """'Você tem 4 e-mails não lidos na Principal.' + resumo da IA (ou os remetentes)."""
    n = e.get("total_nao_lidos", len(e.get("mensagens", [])))
    if n == 0:
        return "Nenhum e-mail não lido na caixa de entrada."
    plural = "e-mail não lido" if n == 1 else "e-mails não lidos"
    frase = f"Você tem {n} {plural} na caixa de entrada."
    if e.get("resumo"):
        return f"{frase} {e['resumo'].rstrip('.')}."
    nomes = []
    for m in e["mensagens"]:
        if m["remetente"] not in nomes:
            nomes.append(m["remetente"])
    return f"{frase} {'É de' if len(nomes) == 1 else 'Os mais recentes são de'} {juntar(nomes[:3])}."


def titulo_email(e: dict) -> str:
    n = e.get("total_nao_lidos", len(e.get("mensagens", [])))
    return "Nenhum e-mail novo" if n == 0 else f"{n} e-mail" + (" não lido" if n == 1 else "s não lidos")


def titulo_noticias(noticias: list[dict]) -> str:
    return noticias[0]["titulo"][:40] if noticias else "Sem notícias"
