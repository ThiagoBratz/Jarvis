"""Frases faladas montadas a partir dos dados reais, sem IA.

Mesmo princípio da tela: fato com número, data ou horário vem dos dados,
nunca do modelo. Estas funções são a versão em Python das frases do app.js,
usadas pela Alexa.
"""

from __future__ import annotations

from datetime import datetime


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


def frase_agenda(agenda: dict, dia: str = "hoje") -> str:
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


def frase_noticias(noticias: list[dict], quantas: int = 3) -> str:
    titulos = [n["titulo"].strip().rstrip(".") for n in noticias[:quantas] if n.get("titulo")]
    if not titulos:
        return ""
    return "Nas notícias: " + ". ".join(titulos) + "."


# ---- títulos curtos para a tela redonda do Echo Spot (cabe pouca coisa)
def titulo_clima(c: dict) -> str:
    return f"{c['temperatura']}° · {c['descricao']}"


def titulo_agenda(agenda: dict, dia: str = "hoje") -> str:
    if dia == "amanha":
        n = len(agenda.get("amanha", []))
        return "Amanhã: livre" if n == 0 else f"Amanhã: {n} compromisso" + ("s" if n > 1 else "")
    hoje = agenda.get("hoje", [])
    proximo = next((e for e in hoje if not e["agora"]), None)
    if not proximo:
        return "Hoje: livre"
    quando = "" if proximo["dia_todo"] else " " + hora_falada(proximo["inicio"])
    return f"{proximo['titulo']}{quando}"
