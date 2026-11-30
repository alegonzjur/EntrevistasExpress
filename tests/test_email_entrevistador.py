"""Saludo del email al entrevistador: usa su nombre, no el nombre de usuario."""

from app.models import Usuario
from app.services.emails import generar_email_entrevistador


def _html(nombre_completo, username="jperez"):
    profe = Usuario(username=username, nombre_completo=nombre_completo, rol="profesor")
    _, html = generar_email_entrevistador(profe, [])
    return html


def test_saludo_usa_el_nombre_completo():
    html = _html("Juan Pérez")
    assert "Estimado <strong>Juan Pérez</strong>," in html
    assert "jperez" not in html


def test_saludo_sin_nombre_usa_el_username():
    for vacio in (None, "", "   "):
        assert "Estimado <strong>jperez</strong>," in _html(vacio)
