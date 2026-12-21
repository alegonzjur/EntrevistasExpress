"""
Rejilla de franjas de entrevista y su capacidad, según la fecha.

Hasta el día anterior a FECHA_INICIO_FRANJAS_20MIN las franjas son de
30 minutos con 2 candidatos; desde ese día, de 20 minutos con 1
candidato (ver app/constants.py). Todo lo que necesite saber "cuánto dura
una franja" o "cuántos candidatos caben" debe preguntarlo aquí, con la
fecha de la franja, en vez de escribir 30, 15 o 2 en el código.
"""

from datetime import date, datetime, timedelta

from app.constants import (
    CANDIDATOS_POR_FRANJA,
    CANDIDATOS_POR_FRANJA_ANTIGUA,
    DURACION_ENTREVISTA_MIN,
    DURACION_FRANJA_ANTIGUA_MIN,
    FECHA_INICIO_FRANJAS_20MIN,
    TRAMOS_HORARIOS,
)


def _como_fecha(fecha):
    """Acepta date o datetime y devuelve siempre un date."""
    return fecha.date() if isinstance(fecha, datetime) else fecha


def usa_franjas_20min(fecha):
    """True si la fecha ya se rige por el formato nuevo (20 min, 1 candidato)."""
    return _como_fecha(fecha) >= FECHA_INICIO_FRANJAS_20MIN


def duracion_franja_min(fecha):
    """Minutos que dura una franja en esa fecha."""
    return DURACION_ENTREVISTA_MIN if usa_franjas_20min(fecha) else DURACION_FRANJA_ANTIGUA_MIN


def candidatos_por_franja(fecha):
    """Cuántos candidatos caben en una reserva (franja) en esa fecha."""
    return CANDIDATOS_POR_FRANJA if usa_franjas_20min(fecha) else CANDIDATOS_POR_FRANJA_ANTIGUA


def generar_franjas(fecha):
    """
    Franjas del día para esa fecha, como lista de pares ("HH:MM", "HH:MM")
    de inicio y fin, de mañana y de tarde, en orden.
    """
    paso = timedelta(minutes=duracion_franja_min(fecha))
    base = date(2000, 1, 1)
    franjas = []
    for inicio_tramo, fin_tramo in TRAMOS_HORARIOS:
        actual = datetime.combine(base, inicio_tramo)
        limite = datetime.combine(base, fin_tramo)
        while actual + paso <= limite:
            franjas.append((actual.strftime("%H:%M"), (actual + paso).strftime("%H:%M")))
            actual += paso
    return franjas