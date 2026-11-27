"""
Exclusión de entrevistadores en la asignación automática: el admin marca
qué profesores no entrevistan esa semana y sus franjas se ignoran solo en
esa ejecución (no se guarda nada).

Semana de carga 2026-W42 -> entrevistas en 2026-W43 (lunes 2026-10-26).
"""

import json
from datetime import date, time

from app.extensions import db
from app.models import Asignacion, Candidato, Espacio, LogActividad, LogAsignacion, Reserva, Usuario
from app.services.asignacion import ejecutar_asignacion_automatica
from werkzeug.security import generate_password_hash

SEMANA_CARGA = "2026-W42"
SEMANA_ENTREVISTAS = "2026-W43"
LUNES_ENTREVISTAS = date(2026, 10, 26)


def _profesor(username, nombre=None):
    profe = Usuario(
        username=username, nombre_completo=nombre or f"Profesor {username}",
        email=f"{username}@example.com", password=generate_password_hash("x"),
        rol="profesor", activo=True,
    )
    db.session.add(profe)
    db.session.commit()
    return profe


def _reserva(usuario_id, hora=9, espacio=None, fecha=LUNES_ENTREVISTAS):
    if espacio is None:
        espacio = Espacio.query.first() or Espacio(nombre="Lunes", descripcion="d", color="#000")
        db.session.add(espacio)
        db.session.commit()
    reserva = Reserva(
        usuario_id=usuario_id, espacio_id=espacio.id, fecha=fecha,
        hora_inicio=time(hora, 0), hora_fin=time(hora + 1, 0),
    )
    db.session.add(reserva)
    db.session.commit()
    return reserva


def _candidatos(n):
    for i in range(n):
        db.session.add(Candidato(
            clave_academica=f"C{i:03d}", solicitud=1, nombre="Ana", apellidos=f"Pérez {i}",
            email=f"c{i}@example.com", semana_carga=SEMANA_CARGA,
            primera_opcion="Bormujos", media_estudios=8.0,
        ))
    db.session.commit()


def _escenario_dos_profesores(n_candidatos=2):
    """Profesores A y B con una reserva cada uno (2 huecos por reserva)."""
    a, b = _profesor("profea"), _profesor("profeb")
    _reserva(a.id, hora=9)
    _reserva(b.id, hora=11)
    _candidatos(n_candidatos)
    return a.id, b.id


def _entrevistadores():
    return {x.entrevistador_id for x in Asignacion.query.all()}


def test_excluido_no_recibe_asignaciones(app, admin_user):
    with app.app_context():
        a, b = _escenario_dos_profesores()
        payload, status = ejecutar_asignacion_automatica(
            SEMANA_CARGA, admin_user, profesores_excluidos=[a]
        )
        assert status == 200
        assert payload["candidatos_asignados"] == 2
        assert _entrevistadores() == {b}


def test_sin_exclusion_equivale_a_hoy(app, admin_user):
    """None, [] y basura dan el mismo resultado que no pasar el parámetro:
    ningún profesor queda excluido."""
    for valor in (None, [], [None, "abc"]):
        with app.app_context():
            db.drop_all()
            db.create_all()
            db.session.add(Usuario(
                id=admin_user, username="admin", email="admin@example.com",
                password="x", rol="admin", activo=True,
            ))
            db.session.commit()
            a, b = _escenario_dos_profesores(n_candidatos=4)
            payload, status = ejecutar_asignacion_automatica(
                SEMANA_CARGA, admin_user, profesores_excluidos=valor
            )
            assert status == 200
            assert payload["candidatos_asignados"] == 4
            assert _entrevistadores() == {a, b}


def test_ids_como_string(app, admin_user):
    with app.app_context():
        a, b = _escenario_dos_profesores()
        ejecutar_asignacion_automatica(SEMANA_CARGA, admin_user, profesores_excluidos=[str(a)])
        assert _entrevistadores() == {b}


def test_todos_excluidos_traslada_todo(app, admin_user):
    with app.app_context():
        a, b = _escenario_dos_profesores()
        payload, status = ejecutar_asignacion_automatica(
            SEMANA_CARGA, admin_user, profesores_excluidos=[a, b]
        )
        assert status == 200
        assert payload["candidatos_asignados"] == 0
        assert payload["trasladados_semana_siguiente"] == 2
        assert Asignacion.query.count() == 0
        for c in Candidato.query.all():
            assert c.semana_carga == SEMANA_ENTREVISTAS
            assert c.estado == "pendiente"


def test_asignaciones_previas_del_excluido_se_conservan(app, admin_user):
    with app.app_context():
        a, b = _escenario_dos_profesores(n_candidatos=3)
        reserva_a = Reserva.query.filter_by(usuario_id=a).first()
        db.session.add(Candidato(
            clave_academica="PREVIO", solicitud=1, nombre="Luis", apellidos="Previo",
            email="previo@example.com", semana_carga=SEMANA_CARGA,
            primera_opcion="Bormujos", media_estudios=7.0, estado="asignado",
        ))
        db.session.add(Asignacion(
            candidato_clave="PREVIO", reserva_id=reserva_a.id, entrevistador_id=a,
            posicion=1, minuto_inicio=0,
        ))
        db.session.commit()

        ejecutar_asignacion_automatica(SEMANA_CARGA, admin_user, profesores_excluidos=[a])

        previa = Asignacion.query.filter_by(candidato_clave="PREVIO").one()
        assert previa.entrevistador_id == a
        nuevas = Asignacion.query.filter(Asignacion.candidato_clave != "PREVIO").all()
        assert nuevas and all(x.entrevistador_id == b for x in nuevas)


def test_log_registra_excluidos(app, admin_user):
    with app.app_context():
        a, b = _escenario_dos_profesores()
        with app.test_request_context():
            ejecutar_asignacion_automatica(SEMANA_CARGA, admin_user, profesores_excluidos=[a])
        log = LogActividad.query.filter_by(accion="asignacion_automatica").one()
        assert json.loads(log.datos_nuevos)["profesores_excluidos"] == [a]
        assert "excluido" in LogAsignacion.query.one().mensaje


# ---------------------------------------------------------------------------
# Ruta POST /admin/candidatos/ejecutar-asignacion
# ---------------------------------------------------------------------------

def _post(admin_client, **extra):
    return admin_client.post(
        "/admin/candidatos/ejecutar-asignacion",
        json={"semana_carga": SEMANA_CARGA, **extra},
    )


def test_post_acepta_profesores_excluidos(app, admin_client):
    with app.app_context():
        a, b = _escenario_dos_profesores()
    resp = _post(admin_client, profesores_excluidos=[a])
    assert resp.status_code == 200
    with app.app_context():
        assert _entrevistadores() == {b}


def test_post_sin_el_campo_sigue_funcionando(app, admin_client):
    with app.app_context():
        _escenario_dos_profesores()
    assert _post(admin_client).status_code == 200


def test_post_basura_no_da_500(app, admin_client):
    with app.app_context():
        a, b = _escenario_dos_profesores(n_candidatos=4)
    for basura in (["x", None, 3.5], "no-es-lista", 7, {"a": 1}):
        with app.app_context():
            Asignacion.query.delete()
            for c in Candidato.query.all():
                c.estado = "pendiente"
                c.semana_carga = SEMANA_CARGA
            db.session.commit()
        resp = _post(admin_client, profesores_excluidos=basura)
        assert resp.status_code == 200, basura
        with app.app_context():
            assert _entrevistadores() == {a, b}


# ---------------------------------------------------------------------------
# GET /admin/candidatos/profesores-semana/<semana_carga>
# ---------------------------------------------------------------------------

def test_get_profesores_semana(app, admin_client):
    with app.app_context():
        zoe = _profesor("zoe", nombre="Zoe Zapata")
        ana = _profesor("ana", nombre="Ana Álvarez")
        sin_reserva = _profesor("sinreserva")
        otra_semana = _profesor("otrasemana")
        _reserva(zoe.id)
        _reserva(zoe.id, hora=12)  # dos reservas: debe salir una sola vez
        _reserva(ana.id)
        _reserva(otra_semana.id, fecha=date(2026, 11, 2))
        ids = (ana.id, zoe.id)
    resp = admin_client.get(f"/admin/candidatos/profesores-semana/{SEMANA_CARGA}")
    assert resp.status_code == 200
    profesores = resp.get_json()["profesores"]
    assert [(p["id"], p["nombre"]) for p in profesores] == [
        (ids[0], "Ana Álvarez"), (ids[1], "Zoe Zapata"),
    ]


def test_get_profesores_semana_sin_reservas(admin_client):
    resp = admin_client.get(f"/admin/candidatos/profesores-semana/{SEMANA_CARGA}")
    assert resp.status_code == 200
    assert resp.get_json() == {"profesores": []}


def test_get_profesores_semana_formato_invalido(admin_client):
    resp = admin_client.get("/admin/candidatos/profesores-semana/basura")
    assert resp.status_code == 400


def test_get_profesores_semana_requiere_admin(client):
    resp = client.get(f"/admin/candidatos/profesores-semana/{SEMANA_CARGA}")
    assert resp.status_code != 200


def test_get_profesores_semana_numero_o_año_imposible(admin_client):
    """Pasa el formato AAAA-Wss pero no es una semana real: 400, no 500."""
    for semana in ("2026-W60", "0000-W10"):
        resp = admin_client.get(f"/admin/candidatos/profesores-semana/{semana}")
        assert resp.status_code == 400, semana
        assert "error" in resp.get_json()
