"""
Fixtures compartidas por los tests.

- app: aplicación Flask con SQLite en memoria (las tablas se crean y se
  borran en cada test, así que cada test parte de una base vacía).
- client: cliente HTTP sin sesión iniciada.
- admin_user: crea un usuario administrador y devuelve su id.
- admin_client: cliente con la sesión de ese administrador ya iniciada.

Las variables de entorno SECRET_KEY, MAIL_USERNAME y MAIL_PASSWORD se
rellenan antes de importar la app solo si faltan: app/config.py exige
SECRET_KEY al importarse.
"""

import os

os.environ.setdefault("SECRET_KEY", "clave-solo-para-tests")
os.environ.setdefault("MAIL_USERNAME", "tests@example.com")
os.environ.setdefault("MAIL_PASSWORD", "x")

import pytest  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402

from app import create_app  # noqa: E402
from app.config import Config  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import Usuario  # noqa: E402


@pytest.fixture
def app(tmp_path):
    class TestConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        MAIL_SUPPRESS_SEND = True
        WTF_CSRF_ENABLED = False
        UPLOAD_FOLDER = str(tmp_path / "uploads")

    application = create_app(TestConfig)
    with application.app_context():
        db.create_all()
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def admin_user(app):
    with app.app_context():
        usuario = Usuario(
            username="admin",
            email="admin@example.com",
            password=generate_password_hash("admin123"),
            rol="admin",
            activo=True,
        )
        db.session.add(usuario)
        db.session.commit()
        return usuario.id


@pytest.fixture
def admin_client(app, admin_user):
    cliente = app.test_client()
    with cliente.session_transaction() as sesion:
        sesion["user_id"] = admin_user
        sesion["username"] = "admin"
        sesion["rol"] = "admin"
    return cliente