"""Lê o iCal do Google Agenda e separa os eventos por dia.

Usado pelo Hub (no PC) e pela Alexa na nuvem (alexa_nuvem/), por isso não
depende de FastAPI nem do OpenJarvis: só das bibliotecas icalendar e
recurring-ical-events.
"""

from __future__ import annotations

from datetime import datetime, timedelta

DIAS_DA_AGENDA = 15  # hoje + as próximas 2 semanas ("o que eu tenho domingo?", "dia 25")


def eventos_do_ics(texto_ics: str, agora: datetime | None = None) -> dict:
    import icalendar
    import recurring_ical_events

    agora = (agora or datetime.now()).astimezone()
    inicio_hoje = agora.replace(hour=0, minute=0, second=0, microsecond=0)
    fim = inicio_hoje + timedelta(days=DIAS_DA_AGENDA)
    calendario = icalendar.Calendar.from_ical(texto_ics)

    vistos: set[tuple] = set()
    por_data: dict = {(inicio_hoje + timedelta(days=i)).date(): [] for i in range(DIAS_DA_AGENDA)}
    for ev in recurring_ical_events.of(calendario).between(inicio_hoje, fim):
        titulo = str(ev.get("SUMMARY", "Sem título")).strip()
        ini = ev.decoded("DTSTART")
        termino = ev.decoded("DTEND") if ev.get("DTEND") else ini
        dia_todo = not isinstance(ini, datetime)
        if dia_todo:
            ini = datetime.combine(ini, datetime.min.time()).astimezone()
            termino = datetime.combine(termino, datetime.min.time()).astimezone()
        else:
            ini, termino = ini.astimezone(), termino.astimezone()
        chave = (titulo, ini)
        if chave in vistos:  # o app "Minha rotina" às vezes cria eventos repetidos
            continue
        vistos.add(chave)
        data = max(ini.date(), agora.date())   # evento que começou antes e ainda dura: conta hoje
        if data not in por_data:
            continue
        if data == agora.date() and termino < agora and not dia_todo:
            continue  # já passou
        por_data[data].append({
            "titulo": titulo,
            "inicio": "" if dia_todo else ini.strftime("%H:%M"),
            "fim": "" if dia_todo else termino.strftime("%H:%M"),
            "dia_todo": dia_todo,
            "agora": (not dia_todo) and ini <= agora <= termino,
            "_ordem": ini,
        })
    for lista in por_data.values():
        lista.sort(key=lambda e: e.pop("_ordem"))
    datas = sorted(por_data)
    return {
        "hoje": por_data[datas[0]],
        "amanha": por_data[datas[1]],
        # Próximos dias, para "o que eu tenho domingo?" / "dia 20"
        "dias": [{"data": d.isoformat(), "eventos": por_data[d]} for d in datas],
    }
