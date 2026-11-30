# Posición dentro de la franja en la gestión manual — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Que el admin elija en la gestión manual la posición (hora) del candidato dentro de la franja, al asignar y al reasignar.

**Architecture:** El backend ya admite `posicion` (1 → `minuto_inicio=0`, 2 → `minuto_inicio=15`). Se añade validación estricta de `posicion` y se expone por reserva la lista de posiciones libres; la plantilla/JS ofrece un selector de horas con solo las posiciones libres. Sin cambios de modelo ni SQL.

**Tech Stack:** Flask, SQLAlchemy, Jinja2, JS plano en `gestion_manual.html`, pytest (SQLite en memoria).

**Spec:** `docs/superpowers/specs/2026-11-30-posicion-franja-gestion-manual-design.md`

## Global Constraints

- Sin Blueprints: rutas en `app/routes/asignaciones.py` con `@app.route`.
- Código, comentarios y UI en español.
- Sin migraciones: `Asignacion.posicion` y `minuto_inicio` ya existen.
- Bloque temporal: marcar con comentario "TEMPORAL: solo franjas de 15 min; retirar en 2027 (entrevistas de 20 min)".
- No tocar la asignación automática.

## Review Focus

- `posicion` = 3, 0, `null`, `"1"` (cadena) o `true` en `asignar-manual` y `reasignar-manual`: 400 con mensaje claro, sin crear ni mover nada.
- Franja con solo la posición 2 ocupada (queda libre la 1): se puede asignar a la posición 1 (bug actual).
- Franja con solo la posición 1 ocupada: el selector ofrece únicamente la hora de la posición 2.
- Reasignar a otra posición dentro de la misma franja (1 asignación, la propia): permitido.
- Reserva completa: no se ofrece ninguna posición y sigue sin poder seleccionarse.

---

### Task 1: Backend — validar `posicion` y exponer posiciones libres

**Files:**
- Modify: `app/routes/asignaciones.py` (`gestion_manual_candidatos`, `asignar_candidato_manual`, `reasignar_candidato_manual`)
- Test: `tests/test_posicion_franja.py` (nuevo; reutilizar el patrón de helpers de `tests/test_excluir_entrevistadores.py`: profesor, espacio, reserva en `2026-10-26` a las 15:30, candidatos con `semana_carga="2026-W42"`)

**Interfaces:**
- Produces: función de módulo `_posicion_valida(valor) -> int | None` en `asignaciones.py`: devuelve 1 o 2 si `valor` es exactamente el entero 1 o 2 (rechaza `bool`, cadenas, otros números, `None`); si no, `None`.
- Produces: cada elemento de `reservas_info` gana la clave `"posiciones_libres": list[dict]`, ordenada por posición, con dicts `{"posicion": 1|2, "hora": "HH:MM"}`; `hora` = `reserva.hora_inicio` + 0 o 15 min.

- [ ] **Step 1: Write the failing tests** en `tests/test_posicion_franja.py` (usan `admin_client` y `app.app_context()`):
  - `test_asignar_posicion_invalida_devuelve_400` (parametrizado con 3, 0, None, "1", True): POST `/admin/candidatos/asignar-manual` → 400 y `Asignacion.query.count() == 0`.
  - `test_asignar_posicion_2_guarda_minuto_15`: reserva 15:30 vacía, posicion 2 → 200; la asignación tiene `minuto_inicio == 15` y `hora_exacta == time(15, 45)`.
  - `test_asignar_posicion_1_con_la_2_ocupada`: asignar primero pos 2, luego otro candidato pos 1 → 200 y `minuto_inicio == 0`.
  - `test_reasignar_posicion_invalida_devuelve_400` (mismos valores inválidos) sobre una asignación existente: 400 y la asignación no cambia.
  - `test_reasignar_a_otra_posicion_misma_franja`: asignación en pos 1, `nueva_reserva_id` = su misma reserva, `nueva_posicion` 2 → 200, `minuto_inicio == 15`.
  - `test_gestion_manual_expone_posiciones_libres`: con pos 2 ocupada, `GET /admin/candidatos/gestion-manual/2026-W42` contiene `data-posiciones-libres="1:15:30"` (formato definido en Task 2; este test se escribe aquí y se ajusta a ese formato en Task 2 si hace falta, ver Step 5 de Task 2).

- [ ] **Step 2: Run** `pytest tests/test_posicion_franja.py -v` → los tests de 400 y `posiciones_libres` fallan (los de posición 2 y reasignar misma franja pueden pasar ya).

- [ ] **Step 3: Implement** `_posicion_valida` y usarla en ambas rutas en lugar de `not posicion` / `all([...])`: valor inválido → `jsonify({"error": "posicion debe ser 1 o 2"}), 400`. Usar el valor devuelto para `minuto_inicio`. En `gestion_manual_candidatos` calcular `posiciones_libres` desde las `asignaciones` ya cargadas de cada reserva y añadirlo a `reservas_info`.

- [ ] **Step 4: Run** `pytest tests/test_posicion_franja.py -v` → PASS (salvo el test de la página, que se cierra en Task 2).

- [ ] **Step 5: Commit**
```bash
git add app/routes/asignaciones.py tests/test_posicion_franja.py
git commit -m "feat: validar posicion en gestión manual y exponer posiciones libres"
```

### Task 2: Interfaz — selector de hora y etiquetas con hora

**Files:**
- Modify: `app/templates/gestion_manual.html` (tarjeta `.reserva-item` ~l.500-545; `seleccionarReserva`; `preseleccionarCandidato`; `actualizarPanelAccion`; `confirmarAsignacion` l.752; panel `#panel-accion`)
- Test: `tests/test_posicion_franja.py`

**Interfaces:**
- Consumes: `info.posiciones_libres` (Task 1).
- Produces: atributo `data-posiciones-libres` en `.reserva-item` con formato `"<posicion>:<HH:MM>"` separados por comas, p. ej. `"1:15:30,2:15:45"`; objeto JS `reservaSeleccionada.posiciones_libres = [{posicion, hora}]`.

- [ ] **Step 1: Test** (el de `test_gestion_manual_expone_posiciones_libres`, ya escrito, con el formato anterior) y añadir `test_gestion_manual_muestra_hora_en_asignaciones`: la página de una franja 15:30 con asignación en pos 2 contiene `15:45` en la lista de asignaciones actuales y no contiene `Pos.2`.

- [ ] **Step 2: Run** → FAIL.

- [ ] **Step 3: Implement en la plantilla:**
  - Añadir `data-posiciones-libres` a `.reserva-item`.
  - Sustituir `Pos.{{ asig.posicion }}` por `{{ asig.hora_exacta.strftime('%H:%M') }}`.
  - `seleccionarReserva` y `preseleccionarCandidato` parsean `data-posiciones-libres` a `reservaSeleccionada.posiciones_libres`; en el `onclick` de la tarjeta no hace falta pasar más argumentos si `seleccionarReserva` lee el dataset de `event.currentTarget`.
  - `actualizarPanelAccion`: con candidato y reserva seleccionados, mostrar radios (una opción por posición libre, la primera marcada, `name="posicion-franja"`); con una sola libre, mostrar esa hora como texto fijo.
  - `confirmarAsignacion`: sustituir `espacios_libres === 2 ? 1 : 2` por la posición del radio marcado (o la única libre); mantener la comprobación de error si no hay ninguna.
  - Envolver el bloque con el comentario TEMPORAL de las restricciones.

- [ ] **Step 4: Run** `pytest -v` → toda la suite PASS.

- [ ] **Step 5: Verificación manual** (`FLASK_ENV=development python run.py`): en una franja vacía elegir la hora 2 y comprobar que queda a +15 min; quitar la asignación de pos 1 de una franja con 2 y reasignar ahí; reasignar un candidato a la otra hora de su propia franja.

- [ ] **Step 6: Commit**
```bash
git add app/templates/gestion_manual.html tests/test_posicion_franja.py
git commit -m "feat: selector de hora de la franja en la gestión manual"
```
