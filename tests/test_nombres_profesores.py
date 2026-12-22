"""
Los profesores se muestran por su nombre completo, no por su usuario, al
reservar para otra persona, al pulsar una franja ya reservada y en el
filtro de profesores de la gestión manual.
"""

import re
from datetime import date, time

import pytest

from app.extensions import db
from app.models import Espacio, Reserva, Usuario

FECHA = date(2027, 1, 4)
SEMANA_CARGA = "2026-W52"


@pytest.fixture
def datos(app):
    """Tres profesores; Zoe y el que no tiene nombre reservan dos franjas."""
    with app.app_context():
        def profe(username, nombre):
            return Usuario(
                username=username, nombre_completo=nombre, password="x",
                email=f"{username}@example.com", rol="profesor", activo=True,
            )

        zoe = profe("aaa_zoe", "Zoe Ruiz")
        angel = profe("zzz_angel", "Ángel Díaz")
        sin_nombre = profe("sin_nombre", "  ")
        espacio = Espacio(nombre="Lunes", descripcion="d", color="#000")
        db.session.add_all([zoe, angel, sin_nombre, espacio])
        db.session.flush()
        for usuario, inicio, fin in [
            (zoe, time(10, 0), time(10, 20)),
            (zoe, time(10, 20), time(10, 40)),
            (sin_nombre, time(10, 40), time(11, 0)),
        ]:
            db.session.add(Reserva(
                usuario_id=usuario.id, espacio_id=espacio.id, fecha=FECHA,
                hora_inicio=inicio, hora_fin=fin,
            ))
        db.session.commit()
        return {
            "zoe": zoe.id, "angel": angel.id, "sin_nombre": sin_nombre.id,
            "espacio": espacio.id,
        }


def test_franja_reservada_muestra_el_nombre_o_el_usuario_si_falta(admin_client, datos):
    franjas = admin_client.get(f"/api/franjas/{datos['espacio']}?fecha={FECHA}").get_json()
    nombres = {f["hora_inicio"]: [r["usuario"] for r in f["reservas"]] for f in franjas}
    assert nombres["10:00"] == ["Zoe Ruiz"]
    assert nombres["10:40"] == ["sin_nombre"]


def test_reservar_para_otro_lista_solo_nombres_en_orden_alfabetico(admin_client, datos):
    html = admin_client.get("/reservas").get_data(as_text=True)
    opciones = re.findall(r'data-usuario-id="\d+"[^>]*>([^<]+)</li>', html)
    assert [o.strip() for o in opciones[1:]] == ["Ángel Díaz", "sin_nombre", "Zoe Ruiz"]
    assert opciones[0].strip() == "Yo mismo (admin)"
    assert "aaa_zoe" not in html
    assert 'id="usuario-buscador"' in html


def test_mensaje_al_reservar_para_otro_usa_el_nombre(admin_client, datos):
    respuesta = admin_client.post("/api/reservar", json={
        "espacio_id": datos["espacio"], "fecha": str(FECHA),
        "hora_inicio": "11:00", "usuario_id": datos["angel"],
    })
    assert respuesta.get_json()["mensaje"] == "Reserva creada correctamente para Ángel Díaz"


def test_gestion_manual_filtra_por_los_profesores_con_reservas(admin_client, datos):
    html = admin_client.get(
        f"/admin/candidatos/gestion-manual/{SEMANA_CARGA}"
    ).get_data(as_text=True)
    filtro = re.findall(
        r'class="filtro-profesor-check" value="(\d+)"[^>]*>\s*<span>([^<]+)</span>', html
    )
    # Uno por profesor (aunque tenga varias franjas) y solo quien tiene reservas.
    assert filtro == [
        (str(datos["sin_nombre"]), "sin_nombre"), (str(datos["zoe"]), "Zoe Ruiz"),
    ]
    assert html.count(f'data-profesor-id="{datos["zoe"]}"') == 2


def test_tarjetas_de_gestion_manual_sin_el_usuario(admin_client, datos):
    html = admin_client.get(
        f"/admin/candidatos/gestion-manual/{SEMANA_CARGA}"
    ).get_data(as_text=True)
    assert "<strong>Zoe Ruiz</strong>" in html
    assert "<strong>sin_nombre</strong>" in html
    assert "aaa_zoe" not in html
