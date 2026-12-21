"""
Formato de 20 min de extremo a extremo (rutas, asignación, plantillas,
exportación y migración) en la primera semana tras el corte.

Semana de carga 2026-W52 -> entrevistas el lunes 4 de enero de 2027.
"""

from datetime import date, time

import pytest
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import Asignacion, Candidato, Espacio, Reserva, Usuario
from app.services import migracion_20min as mig
from app.services.asignacion import ejecutar_asignacion_automatica

SEMANA_CARGA = "2026-W52"
CORTE = date(2027, 1, 4)
VISPERA = date(2026, 12, 28)


def _reserva(datos, inicio, fin, fecha=CORTE):
    r = Reserva(
        usuario_id=datos["profe_id"], espacio_id=datos["espacio_id"],
        fecha=fecha, hora_inicio=inicio, hora_fin=fin,
    )
    db.session.add(r)
    db.session.commit()
    return r.id


@pytest.fixture
def datos(app):
    """Dos franjas de 20 min (15:20 y 15:40) y tres candidatos."""
    with app.app_context():
        profe = Usuario(
            username="profe", nombre_completo="Profe Uno", email="p@example.com",
            password=generate_password_hash("x"), rol="profesor", activo=True,
        )
        espacio = Espacio(nombre="Lunes", descripcion="d", color="#000")
        db.session.add_all([profe, espacio])
        for i in range(3):
            db.session.add(Candidato(
                clave_academica=f"C{i:03d}", solicitud=1, nombre="Ana",
                apellidos=f"Pérez {i}", semana_carga=SEMANA_CARGA,
            ))
        db.session.commit()
        d = {"profe_id": profe.id, "espacio_id": espacio.id}
        d["r1"] = _reserva(d, time(15, 20), time(15, 40))
        d["r2"] = _reserva(d, time(15, 40), time(16, 0))
        return d


def _asignar(client, clave, reserva_id, **extra):
    return client.post(
        "/admin/candidatos/asignar-manual",
        json={"candidato_clave": clave, "reserva_id": reserva_id, **extra},
    )


@pytest.mark.parametrize("extra", [{}, {"posicion": 1}, {"posicion": 2}])
def test_asignar_manual_siempre_usa_posicion_1(app, admin_client, datos, extra):
    assert _asignar(admin_client, "C000", datos["r1"], **extra).status_code == 200
    with app.app_context():
        asig = Asignacion.query.one()
        assert (asig.posicion, asig.minuto_inicio) == (1, 0)
        assert asig.hora_exacta == time(15, 20)


def test_asignar_manual_rechaza_un_segundo_candidato(app, admin_client, datos):
    _asignar(admin_client, "C000", datos["r1"], posicion=1)
    assert _asignar(admin_client, "C001", datos["r1"], posicion=2).status_code == 400
    with app.app_context():
        assert Asignacion.query.count() == 1


def test_reasignar_a_franja_libre_y_a_franja_ocupada(app, admin_client, datos):
    _asignar(admin_client, "C000", datos["r1"], posicion=1)
    with app.app_context():
        asig_id = Asignacion.query.one().id

    def mover(reserva_id):
        return admin_client.post(
            "/admin/candidatos/reasignar-manual",
            json={"asignacion_id": asig_id, "nueva_reserva_id": reserva_id},
        )

    assert mover(datos["r2"]).get_json()["nueva_hora"] == "15:40"
    _asignar(admin_client, "C001", datos["r1"], posicion=1)
    assert mover(datos["r1"]).status_code == 400


def test_automatica_un_candidato_por_franja(app, admin_user, datos):
    with app.app_context():
        _, status = ejecutar_asignacion_automatica(SEMANA_CARGA, admin_user)
        assert status == 200
        asigs = Asignacion.query.all()
        assert sorted(a.reserva_id for a in asigs) == sorted([datos["r1"], datos["r2"]])
        assert all((a.posicion, a.minuto_inicio) == (1, 0) for a in asigs)
        assert Candidato.query.filter_by(estado="pendiente").count() == 1


def test_gestion_manual_ofrece_una_sola_hora(admin_client, datos):
    _asignar(admin_client, "C000", datos["r1"], posicion=1)
    html = admin_client.get(
        f"/admin/candidatos/gestion-manual/{SEMANA_CARGA}"
    ).get_data(as_text=True)
    assert 'data-posiciones-libres="1:15:40"' in html   # r2, libre
    assert 'data-posiciones-libres=""' in html          # r1, completa
    assert 'data-capacidad="1"' in html
    assert "1/1" in html and "/2\n" not in html


def test_vistas_y_exportaciones_cargan_con_asignaciones(app, admin_client, datos):
    _asignar(admin_client, "C000", datos["r1"], posicion=1)
    vista = admin_client.get(f"/admin/candidatos/asignaciones/{SEMANA_CARGA}")
    assert vista.status_code == 200
    assert "Pos 1" not in vista.get_data(as_text=True)
    for tipo in ("asignaciones", "reservas"):
        for formato in ("xlsx", "pdf"):
            resp = admin_client.get(f"/admin/exportar/{tipo}/{SEMANA_CARGA}/{formato}")
            assert resp.status_code == 200, (tipo, formato)

    profe = app.test_client()
    with profe.session_transaction() as sesion:
        sesion.update(user_id=datos["profe_id"], username="profe", rol="profesor")
    html = profe.get("/mis-reservas").get_data(as_text=True)
    assert "Candidatos Asignados (1/1)" in html
    assert "Pos. 1" not in html


def test_api_franjas_y_reservar_segun_fecha(app, admin_client, datos):
    def reservar(fecha, inicio, fin):
        return admin_client.post("/api/reservar", json={
            "espacio_id": datos["espacio_id"], "fecha": fecha.isoformat(),
            "hora_inicio": inicio, "hora_fin": fin, "usuario_id": datos["profe_id"],
        })

    url = f"/api/franjas/{datos['espacio_id']}?fecha="
    assert len(admin_client.get(url + CORTE.isoformat()).get_json()) == 21
    assert len(admin_client.get(url + VISPERA.isoformat()).get_json()) == 14

    assert reservar(CORTE, "10:30", "11:00").status_code == 400
    assert reservar(VISPERA, "10:20", "10:40").status_code == 400
    # Una pestaña antigua puede mandar hora_fin de 30 min: la fija el servidor.
    assert reservar(CORTE, "10:00", "10:30").status_code == 200
    with app.app_context():
        assert Reserva.query.filter_by(hora_inicio=time(10, 0)).one().hora_fin == time(10, 20)


def test_migracion_reubica_solo_reservas_sin_asignaciones(app, admin_user, datos):
    with app.app_context():
        en_punto = _reserva(datos, time(10, 0), time(10, 30))
        y_media = _reserva(datos, time(10, 30), time(11, 0))
        con_asig = _reserva(datos, time(11, 30), time(12, 0))
        antigua = _reserva(datos, time(10, 30), time(11, 0), fecha=VISPERA)
        db.session.add(Asignacion(
            candidato_clave="C000", reserva_id=con_asig,
            entrevistador_id=datos["profe_id"], posicion=1, minuto_inicio=0,
        ))
        db.session.commit()

        plan = mig.planificar()
        assert plan["correctas"] == 2
        assert [i["id"] for i in plan["con_asignaciones"]] == [con_asig]
        assert mig.aplicar(plan) == 2

        def horas(rid):
            r = db.session.get(Reserva, rid)
            return r.hora_inicio, r.hora_fin

        assert horas(en_punto) == (time(10, 0), time(10, 20))
        assert horas(y_media) == (time(10, 40), time(11, 0))
        assert horas(con_asig) == (time(11, 30), time(12, 0))
        assert horas(antigua) == (time(10, 30), time(11, 0))
        assert mig.planificar()["mover"] == []   # idempotente
