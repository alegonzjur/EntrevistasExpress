"""
Constantes compartidas por varios módulos de rutas y servicios.

SEDES_DISPONIBLES vivía como una variable suelta en la cabecera del
app.py original (cerca de los modelos). La saco a su propio fichero
porque la usan tanto routes/usuarios.py (formularios de alta/edición)
como, potencialmente, otros módulos futuros — tenerla en un sitio
neutral evita que "quien la necesite" tenga que importarla desde una
ruta concreta.
"""

from datetime import date, time

SEDES_DISPONIBLES = ["Bormujos", "Ciempozuelos", "Pº de la Habana"]

# Número máximo de profesores que pueden reservar una misma frannja (día + hora).
MAX_RESERVAS_POR_FRANJA = 6


# ---------------------------------------------------------------------------
# Franjas de entrevista
#
# Hasta el 3 de enero de 2027 una franja dura 30 minutos y aloja 2
# entrevistas de 15 (posiciones 1 y 2). Desde FECHA_INICIO_FRANJAS_20MIN
# cada franja dura 20 minutos y aloja 1 entrevista de 20.
#
# El cambio depende de la FECHA de la franja, no de cuándo se despliega el
# código: así las semanas anteriores (reservas de 30 min, asignaciones con
# posición 2) siguen viéndose, exportándose y gestionándose como antes.
# Las funciones que usan estas constantes están en
# app/utils/franjas_horarias.py.
# ---------------------------------------------------------------------------

# Primer lunes con el formato nuevo (4 de enero de 2027).
FECHA_INICIO_FRANJAS_20MIN = date(2027, 1, 4)

# Formato antiguo (fechas anteriores al corte).
DURACION_FRANJA_ANTIGUA_MIN = 30
CANDIDATOS_POR_FRANJA_ANTIGUA = 2

# Formato nuevo (desde el corte).
DURACION_ENTREVISTA_MIN = 20
CANDIDATOS_POR_FRANJA = 1

# Tramos del día en los que se pueden reservar franjas (inicio, fin).
# Con 20 min encajan exactos: 180 min = 9 franjas por la mañana y
# 240 min = 12 por la tarde.
TRAMOS_HORARIOS = (
    (time(10, 0), time(13, 0)),  # mañana
    (time(15, 0), time(19, 0)),  # tarde
)