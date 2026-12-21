"""
Rejilla de franjas y capacidad según la fecha: 30 min / 2 candidatos
antes del 4 de enero de 2027, 20 min / 1 candidato desde ese día.
"""

from datetime import date, datetime

from app.constants import FECHA_INICIO_FRANJAS_20MIN
from app.utils.franjas_horarias import (
    candidatos_por_franja,
    duracion_franja_min,
    generar_franjas,
    usa_franjas_20min,
)

ANTES = date(2026, 12, 21)
VISPERA = date(2027, 1, 3)       # domingo anterior al corte
CORTE = date(2027, 1, 4)         # lunes
DESPUES = date(2027, 2, 15)


def test_el_corte_es_el_lunes_4_de_enero_de_2027():
    assert FECHA_INICIO_FRANJAS_20MIN == date(2027, 1, 4)
    assert FECHA_INICIO_FRANJAS_20MIN.weekday() == 0   # lunes


def test_antes_del_corte_formato_antiguo():
    for fecha in (ANTES, VISPERA, date(2020, 1, 1)):
        assert not usa_franjas_20min(fecha)
        assert duracion_franja_min(fecha) == 30
        assert candidatos_por_franja(fecha) == 2


def test_desde_el_corte_formato_nuevo():
    for fecha in (CORTE, DESPUES):
        assert usa_franjas_20min(fecha)
        assert duracion_franja_min(fecha) == 20
        assert candidatos_por_franja(fecha) == 1


def test_acepta_datetime_ademas_de_date():
    assert usa_franjas_20min(datetime(2027, 1, 4, 9, 30))
    assert not usa_franjas_20min(datetime(2027, 1, 3, 23, 59))


def test_rejilla_antigua_es_identica_a_la_que_estaba_escrita_a_mano():
    """Las 14 franjas que había fijas en routes/reservas.py."""
    esperadas = [
        ("10:00", "10:30"), ("10:30", "11:00"), ("11:00", "11:30"),
        ("11:30", "12:00"), ("12:00", "12:30"), ("12:30", "13:00"),
        ("15:00", "15:30"), ("15:30", "16:00"), ("16:00", "16:30"),
        ("16:30", "17:00"), ("17:00", "17:30"), ("17:30", "18:00"),
        ("18:00", "18:30"), ("18:30", "19:00"),
    ]
    assert generar_franjas(VISPERA) == esperadas


def test_rejilla_nueva_tiene_9_franjas_de_manana_y_12_de_tarde():
    franjas = generar_franjas(CORTE)
    manana = [f for f in franjas if f[0] < "14:00"]
    tarde = [f for f in franjas if f[0] >= "14:00"]
    assert len(manana) == 9 and len(tarde) == 12

    assert [f[0] for f in manana] == [
        "10:00", "10:20", "10:40", "11:00", "11:20", "11:40",
        "12:00", "12:20", "12:40"]
    assert [f[0] for f in tarde] == [
        "15:00", "15:20", "15:40", "16:00", "16:20", "16:40",
        "17:00", "17:20", "17:40", "18:00", "18:20", "18:40"]
    # Terminan exactamente a las 13:00 y a las 19:00.
    assert manana[-1][1] == "13:00" and tarde[-1][1] == "19:00"


def test_cada_franja_dura_lo_que_dice_y_no_se_solapan():
    for fecha, minutos in ((VISPERA, 30), (CORTE, 20)):
        franjas = generar_franjas(fecha)
        previo_fin = None
        for inicio, fin in franjas:
            h_i, m_i = map(int, inicio.split(":"))
            h_f, m_f = map(int, fin.split(":"))
            assert (h_f * 60 + m_f) - (h_i * 60 + m_i) == minutos
            if previo_fin is not None:
                assert inicio >= previo_fin
            previo_fin = fin


def test_ninguna_franja_cruza_el_hueco_del_mediodia():
    for fecha in (VISPERA, CORTE):
        for inicio, fin in generar_franjas(fecha):
            assert not (inicio < "13:00" < fin)
            assert not (inicio < "15:00" < fin)