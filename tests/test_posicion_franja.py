"""
Gestión manual: elegir la posición (hora) del candidato dentro de la franja.

Franjas de 15 min: posición 1 -> minuto 0 (p. ej. 15:30), posición 2 ->
minuto 15 (15:45). Semana de carga 2026-W42 -> entrevistas el lunes
2026-10-26.
"""

from datetime import date, time

import pytest
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import Asignacion, Candidato, Espacio, Reserva, Usuario

SEMANA_CARGA = "2026-W42"
LUNES = date(2026, 10, 26)
INVALIDAS = [3, 0, None, "1", True]


@pytest.fixture
def datos(app):
    """Una reserva a las 15:30 y tres candidatos de la semana."""
    with app.app_context():
        profe = Usuario(
            username="profe", nombre_completo="Profe Uno", email="p@example.com",
            password=generate_password_hash("x"), rol="profesor", activo=True,
        )
        espacio = Espacio(nombre="Lunes", descripcion="d", color="#000")
        db.session.add_all([profe, espacio])
        db.session.commit()
        reserva = Reserva(
            usuario_id=profe.id, espacio_id=espacio.id, fecha=LUNES,
            hora_inicio=time(15, 30), hora_fin=time(16, 30),
        )
        db.session.add(reserva)
        for i in range(3):
            db.session.add(Candidato(
                clave_academica=f"C{i:03d}", solicitud=1, nombre="Ana",
                apellidos=f"Pérez {i}", semana_carga=SEMANA_CARGA,
            ))
        db.session.commit()
        return {"reserva_id": reserva.id}


def _asignar(client, clave, reserva_id, posicion):
    return client.post(
        "/admin/candidatos/asignar-manual",
        json={"candidato_clave": clave, "reserva_id": reserva_id, "posicion": posicion},
    )


@pytest.mark.parametrize("posicion", INVALIDAS)
def test_asignar_posicion_invalida_devuelve_400(app, admin_client, datos, posicion):
    resp = _asignar(admin_client, "C000", datos["reserva_id"], posicion)
    assert resp.status_code == 400
    with app.app_context():
        assert Asignacion.query.count() == 0


def test_asignar_posicion_2_guarda_minuto_15(app, admin_client, datos):
    resp = _asignar(admin_client, "C000", datos["reserva_id"], 2)
    assert resp.status_code == 200
    with app.app_context():
        asig = Asignacion.query.one()
        assert asig.minuto_inicio == 15
        assert asig.hora_exacta == time(15, 45)


def test_asignar_posicion_1_con_la_2_ocupada(app, admin_client, datos):
    assert _asignar(admin_client, "C000", datos["reserva_id"], 2).status_code == 200
    resp = _asignar(admin_client, "C001", datos["reserva_id"], 1)
    assert resp.status_code == 200
    with app.app_context():
        asig = Asignacion.query.filter_by(candidato_clave="C001").one()
        assert asig.minuto_inicio == 0


@pytest.mark.parametrize("posicion", INVALIDAS)
def test_reasignar_posicion_invalida_devuelve_400(app, admin_client, datos, posicion):
    _asignar(admin_client, "C000", datos["reserva_id"], 1)
    with app.app_context():
        asig_id = Asignacion.query.one().id
    resp = admin_client.post(
        "/admin/candidatos/reasignar-manual",
        json={
            "asignacion_id": asig_id,
            "nueva_reserva_id": datos["reserva_id"],
            "nueva_posicion": posicion,
        },
    )
    assert resp.status_code == 400
    with app.app_context():
        assert Asignacion.query.one().posicion == 1


def test_reasignar_a_otra_posicion_misma_franja(app, admin_client, datos):
    _asignar(admin_client, "C000", datos["reserva_id"], 1)
    with app.app_context():
        asig_id = Asignacion.query.one().id
    resp = admin_client.post(
        "/admin/candidatos/reasignar-manual",
        json={
            "asignacion_id": asig_id,
            "nueva_reserva_id": datos["reserva_id"],
            "nueva_posicion": 2,
        },
    )
    assert resp.status_code == 200
    with app.app_context():
        asig = Asignacion.query.one()
        assert (asig.posicion, asig.minuto_inicio) == (2, 15)


def test_gestion_manual_expone_posiciones_libres(admin_client, datos):
    _asignar(admin_client, "C000", datos["reserva_id"], 2)
    html = admin_client.get(f"/admin/candidatos/gestion-manual/{SEMANA_CARGA}").get_data(as_text=True)
    assert 'data-posiciones-libres="1:15:30"' in html


def test_gestion_manual_muestra_hora_en_asignaciones(admin_client, datos):
    _asignar(admin_client, "C000", datos["reserva_id"], 2)
    html = admin_client.get(f"/admin/candidatos/gestion-manual/{SEMANA_CARGA}").get_data(as_text=True)
    assert "15:45" in html
    assert "Pos.2" not in html


def test_automatica_usa_la_posicion_libre_real(app, admin_user, datos):
    """Con la posición 2 ocupada a mano, la automática debe usar la 1 (no
    duplicar la 2). TEMPORAL: franjas de 15 min."""
    from app.services.asignacion import ejecutar_asignacion_automatica

    with app.app_context():
        db.session.add(Asignacion(
            candidato_clave="C000", reserva_id=datos["reserva_id"],
            entrevistador_id=Usuario.query.filter_by(username="profe").one().id,
            posicion=2, minuto_inicio=15,
        ))
        Candidato.query.filter_by(clave_academica="C000").one().estado = "asignado"
        db.session.commit()

        payload, status = ejecutar_asignacion_automatica(SEMANA_CARGA, admin_user)
        assert status == 200

        posiciones = sorted(
            (a.posicion, a.minuto_inicio)
            for a in Asignacion.query.filter_by(reserva_id=datos["reserva_id"]).all()
        )
        assert posiciones == [(1, 0), (2, 15)]
