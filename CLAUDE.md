# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Qué es

EntrevistasExpress: app Flask (en español: código, comentarios, UI) para que la EUEF (San Juan de Dios) gestione reservas de franjas de entrevistas de profesores, cargue candidatos desde un Excel semanal, los asigne automáticamente a las franjas, exporte Excels y envíe emails. Proviene de un `app.py` monolítico ya eliminado.

## Comandos

```bash
pip install -r requirements-dev.txt        # o: conda env create -f environment.yml
cp .env.example .env                        # SECRET_KEY es obligatoria; sin ella create_app() falla al importar app.config

FLASK_ENV=development python run.py         # Flask debug en :5000 (PowerShell: $env:FLASK_ENV="development"; python run.py)
python run.py                               # Waitress (modo producción por defecto)

pytest -v                                   # toda la suite (SQLite en memoria)
pytest tests/test_bugfixes.py::nombre_test  # un solo test
```

- No hay linter configurado.
- Requiere PostgreSQL con la BD (`DB_NAME`) ya creada y vacía. Al arrancar, `app/seed.py` ejecuta `db.create_all()` y siembra el usuario `admin`/`admin123` y los 5 `Espacio` (Lunes–Viernes).
- Los tests usan SQLite, así que no cubren nada específico de PostgreSQL (p. ej. `STRING_AGG` en `sql/consultas_utiles.sql`).

## Arquitectura

Fábrica `app.create_app()` (`app/__init__.py`) → `app/extensions.py` (`db`, `mail` sin app, para evitar imports circulares) → modelos en `app/models/` (un fichero por modelo; `__init__.py` los importa todos para que los mappers se registren) → `app/routes/` (capa HTTP fina) → `app/services/` (lógica de negocio sin depender de Flask, salvo `current_app` puntual) → `app/utils/` (decoradores `login_required`/`admin_required`, cálculo de semanas, etc.).

**Sin Blueprints, deliberadamente.** Cada módulo de `app/routes/` expone `register(app)` y usa `@app.route` directamente, para que los endpoints sean planos (`login`, no `auth.login`): las plantillas tienen 25+ `url_for()` con esos nombres. `tests/test_create_app.py` verifica que ningún endpoint lleve punto. Si añades una ruta, regístrala en `register()` y en `create_app()`; no uses `Blueprint`.

Flujo principal de dominio:
1. Profesores crean `Reserva`s (franjas) sobre un `Espacio` (= día de la semana) en una semana ISO; `DiaBloqueado` excluye días.
2. El admin sube el Excel semanal → `services/etl_candidatos.py` (extraer / transformar / cargar; cabecera real en la fila 24, `header=23`). Parseo de franjas de disponibilidad en `services/franjas.py`. Los candidatos ya existentes (por clave) se omiten, y esas filas omitidas se guardan en `UPLOAD_FOLDER/repetidos/carga_<id>.json` (`services/repetidos.py`) para poder recargarlos después; los datos salen siempre de ese fichero, nunca del cliente.
3. `services/asignacion.py::ejecutar_asignacion_automatica` asigna candidatos a reservas y registra en `LogAsignacion`; `calcular_score_candidato` en ese mismo fichero es código muerto heredado (el score real está inline en el algoritmo).
4. Exportaciones Excel en `services/exportacion_*.py`, emails (Office 365 SMTP) en `services/emails.py`, auditoría en `services/logs.py` / `LogActividad`.

## Convenciones

- **Cambios de esquema:** `db.create_all()` no altera tablas existentes. Si cambias una columna/tipo de un modelo, añade el `ALTER TABLE` a `sql/migraciones.sql` (orden cronológico). `sql/esquema.sql` es solo referencia.
- `calcular_semana_iso` usa `%W` (no ISO estricto) y `parsear_semana_iso` es su inverso; mantenlos coherentes entre sí.
- `UPLOAD_FOLDER` (`uploads/`) contiene Excels con datos personales de candidatos; no se versiona (ver `.gitignore`).

## Código legado en la raíz (roto / no usar)

`serve.py`, `limpiar_base_datos.py`, `asignar_candidatos.py` y `actualizar_password_admin.py` son restos del `app.py` monolítico: importan nombres que ya no existen (`from app import app, db, Usuario…`) o crean su propia app/engine. Excepto `asignar_candidatos.py` y `actualizar_password_admin.py`, que no importan de `app`, no funcionan. El punto de entrada válido es `run.py`. `scripts/limpieza.ps1` está pensado para borrar ficheros huérfanos con `git rm`.

**Atención:** `asignar_candidatos.py` y `actualizar_password_admin.py` tienen contraseñas de PostgreSQL en texto plano versionadas en git. No las copies a código nuevo; considera rotarlas y eliminar o migrar esos scripts.
