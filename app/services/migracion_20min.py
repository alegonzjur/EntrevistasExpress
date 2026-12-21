"""
Migración de reservas futuras al formato de franjas de 20 minutos.

Desde FECHA_INICIO_FRANJAS_20MIN la rejilla pasa de franjas de 30 min a
franjas de 20 min. Las reservas ya creadas para esas fechas con la rejilla
antigua se reubican así (decisión acordada):

    :00 se queda (10:00 sigue siendo una franja válida)  -> solo cambia hora_fin
    :30 pasa a :40  (10:30 -> 10:40, 18:30 -> 18:40, ...)

Solo se mueven reservas SIN asignaciones: mover una que ya tiene un candidato
cambiaría la hora que éste ya conoce (y la posición 2 no tiene sentido con
1 candidato por franja). Esas se listan para resolverlas a mano.

Es idempotente: una reserva que ya cumple la rejilla nueva no se toca, así que
se puede ejecutar varias veces.
"""

from datetime import datetime

from app.constants import FECHA_INICIO_FRANJAS_20MIN
from app.extensions import db
from app.models import Asignacion, Reserva
from app.utils.franjas_horarias import generar_franjas

# Cómo se reubica cada inicio de la rejilla antigua (minutos "30" -> "40").
def _inicio_nuevo(hora_inicio):
    """HH:MM nuevo para un inicio de la rejilla antigua, o None si no es antiguo."""
    h, m = hora_inicio.hour, hora_inicio.minute
    if m == 0:
        return f"{h:02d}:00"
    if m == 30:
        return f"{h:02d}:40"
    return None


def planificar(desde=FECHA_INICIO_FRANJAS_20MIN):
    """
    Calcula qué hay que hacer sin modificar nada.

    Devuelve un dict con listas de dicts descriptivos:
      - mover:       reservas sin asignaciones que cambian (hora_inicio y/o hora_fin)
      - con_asignaciones: reservas con candidatos que habría que mover y no se tocan
      - raras:       reservas cuya hora no encaja ni en la rejilla antigua ni en la nueva
      - correctas:   número de reservas que ya cumplen la rejilla nueva
    """
    rejilla = dict(generar_franjas(desde))  # inicio -> fin (la misma para todas las fechas nuevas)
    plan = {"mover": [], "con_asignaciones": [], "raras": [], "correctas": 0}

    reservas = (
        Reserva.query.filter(Reserva.fecha >= desde)
        .order_by(Reserva.fecha, Reserva.hora_inicio, Reserva.id)
        .all()
    )
    for r in reservas:
        ini = r.hora_inicio.strftime("%H:%M")
        fin = r.hora_fin.strftime("%H:%M")
        if ini in rejilla and rejilla[ini] == fin:
            plan["correctas"] += 1
            continue

        nuevo_ini = ini if ini in rejilla else _inicio_nuevo(r.hora_inicio)
        if nuevo_ini not in rejilla:
            plan["raras"].append(_describir(r, None, None))
            continue
        nuevo_fin = rejilla[nuevo_ini]

        n_asig = Asignacion.query.filter_by(reserva_id=r.id).count()
        item = _describir(r, nuevo_ini, nuevo_fin)
        item["asignaciones"] = n_asig
        (plan["con_asignaciones"] if n_asig else plan["mover"]).append(item)
    return plan


def _describir(r, nuevo_ini, nuevo_fin):
    return {
        "id": r.id,
        "fecha": r.fecha,
        "usuario": r.usuario.username if r.usuario else r.usuario_id,
        "actual": f"{r.hora_inicio.strftime('%H:%M')}-{r.hora_fin.strftime('%H:%M')}",
        "nuevo": f"{nuevo_ini}-{nuevo_fin}" if nuevo_ini else None,
        "_nuevo_ini": nuevo_ini,
        "_nuevo_fin": nuevo_fin,
    }


def aplicar(plan):
    """Aplica el plan: reubica solo las reservas de `plan["mover"]`. Devuelve cuántas."""
    for item in plan["mover"]:
        r = db.session.get(Reserva, item["id"])
        r.hora_inicio = datetime.strptime(item["_nuevo_ini"], "%H:%M").time()
        r.hora_fin = datetime.strptime(item["_nuevo_fin"], "%H:%M").time()
    db.session.commit()
    return len(plan["mover"])