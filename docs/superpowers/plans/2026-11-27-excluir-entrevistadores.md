# Excluir entrevistadores en la asignación automática — Plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Que el admin pueda marcar, al lanzar la asignación automática, qué profesores no entrevistan esa semana, sin guardar nada de forma permanente.

**Architecture:** La lista de ids excluidos viaja en el POST de `/admin/candidatos/ejecutar-asignacion` (`profesores_excluidos`) y llega a `ejecutar_asignacion_automatica`, donde `_hueco_valido` descarta sus franjas. Un GET nuevo devuelve los profesores con reservas en la semana de entrevistas para pintar las casillas. Sin tablas ni migraciones.

**Tech Stack:** Flask, SQLAlchemy, Jinja + JS (fetch/SweetAlert) en `admin_candidatos.html`, pytest con SQLite.

**Spec:** `docs/superpowers/specs/2026-11-27-excluir-entrevistadores-design.md`

## Global Constraints

- Código, comentarios y UI en español.
- Sin Blueprints: rutas con `@app.route` dentro de `register(app)` en `app/routes/candidatos.py`; ningún endpoint con punto en su nombre.
- Sin cambios de esquema (`sql/migraciones.sql` no se toca).
- La exclusión vale solo para esa ejecución; no se persiste.
- Las asignaciones ya existentes no se tocan.
- Los candidatos que no encuentren hueco siguen el traspaso actual a la semana siguiente.
- `calcular_semana_iso` / `parsear_semana_iso` usan `%W`; no cambiarlos.

## Review Focus

- `profesores_excluidos` ausente, `null` o `[]`: la asignación se comporta exactamente como hoy.
- Ids que llegan como strings (`"5"`) o basura (`"abc"`, `null` dentro de la lista): no debe haber error 500; se ignoran los no numéricos.
- Se excluye a todos los profesores con franjas: nadie se asigna, todos los candidatos se trasladan y la respuesta es 200 (no un error).
- Un profesor excluido con asignaciones previas esa semana: sus asignaciones siguen intactas.
- Semana de carga sin reservas en la semana siguiente: el GET devuelve lista vacía, no 500.

---

### Task 0: Recuperar la infraestructura de tests (prerrequisito)

`main` no tiene `tests/conftest.py` (fixtures `app`, `admin_user`, `admin_client`) y su `pytest.ini` carece de la sección `[pytest]`. Existen en el commit `acc94e6` (ramas `backup-main` / `feature/enttrevistas-20min`). Además, pytest no está instalado en el entorno conda actual.

**Files:**
- Create: `tests/conftest.py` (copia de `acc94e6:tests/conftest.py`)
- Modify: `pytest.ini` (añadir al final `\n[pytest]\ntestpaths = tests`, como en `acc94e6`)

- [ ] **Step 1:** `pip install -r requirements-dev.txt`
- [ ] **Step 2:** `git show acc94e6:tests/conftest.py > tests/conftest.py` y ajustar `pytest.ini` como arriba.
- [ ] **Step 3:** Run `pytest -q`. Expected: la suite arranca y los fixtures se resuelven. Si hay fallos previos no relacionados, anotarlos y seguir; no arreglarlos aquí.
- [ ] **Step 4:** Commit `test: restaurar conftest.py y pytest.ini en main`.

### Task 1: Excluir profesores en el algoritmo

**Files:**
- Modify: `app/services/asignacion.py` (`ejecutar_asignacion_automatica` ~l.77, `_hueco_valido` ~l.234, `LogAsignacion.mensaje` ~l.350 y `registrar_log` ~l.368)
- Create: `tests/test_excluir_entrevistadores.py`

**Interfaces:**
- Produces: `ejecutar_asignacion_automatica(semana_carga, usuario_id, max_por_profesor=None, profesores_excluidos=None)`. `profesores_excluidos` es una colección de ids de `Usuario` (enteros); `None`/vacía = sin exclusión. Se normaliza a `set[int]` dentro, ignorando elementos no convertibles a `int`.
- Produces: `registrar_log(... datos_nuevos["profesores_excluidos"])`: lista ordenada de ids.

- [ ] **Step 1: Tests que fallan** en `tests/test_excluir_entrevistadores.py`. Helpers de datos al estilo de `tests/test_envio_individual.py` (candidatos con `semana_carga="2026-W42"`, reservas el lunes 2026-10-19, que cae en la semana siguiente W43 con `%W`; dos profesores con una reserva cada uno, sin sede). Llamar al servicio dentro de `app.app_context()`:
  - `test_excluido_no_recibe_asignaciones`: 2 profesores A y B, 2 candidatos, `profesores_excluidos=[A.id]` → todas las `Asignacion.entrevistador_id == B.id`.
  - `test_sin_exclusion_equivale_a_hoy`: con `None`, con `[]` y con `[None, "abc"]` el resultado es idéntico (ambos profesores pueden recibir).
  - `test_ids_como_string`: `profesores_excluidos=[str(A.id)]` excluye a A.
  - `test_todos_excluidos_traslada_todo`: excluir A y B → 200, `candidatos_asignados == 0`, `trasladados_semana_siguiente == n`, y los candidatos pasan a `2026-W43` en estado `pendiente`.
  - `test_asignaciones_previas_del_excluido_se_conservan`: crear antes una `Asignacion` de A, ejecutar excluyendo a A → esa asignación sigue existiendo.
  - `test_log_registra_excluidos`: tras ejecutar, el último `LogActividad` de acción `asignacion_automatica` contiene los ids en `datos_nuevos["profesores_excluidos"]` (comprobar cómo `registrar_log` guarda `datos_nuevos` en `app/services/logs.py` y asertar en consecuencia) y `LogAsignacion.mensaje` menciona la exclusión cuando la hay.
- [ ] **Step 2:** Run `pytest tests/test_excluir_entrevistadores.py -v`. Expected: FAIL (`TypeError: unexpected keyword argument 'profesores_excluidos'`).
- [ ] **Step 3: Implementar** en `asignacion.py`: nuevo parámetro; normalizar a `excluidos: set[int]` (función privada `_normalizar_ids(valores) -> set[int]`, tolera `None`, strings numéricos y descarta lo no convertible); en `_hueco_valido`, `return False` si `franja_info["entrevistador_id"] in excluidos`; añadir `"profesores_excluidos": sorted(excluidos)` a `datos_nuevos` y, si hay excluidos, una frase al final de `LogAsignacion.mensaje` ("; N profesor(es) excluido(s)").
- [ ] **Step 4:** Run `pytest tests/test_excluir_entrevistadores.py -v`. Expected: PASS.
- [ ] **Step 5:** Commit `feat: excluir entrevistadores en la asignación automática`.

### Task 2: Ruta POST + endpoint GET de profesores de la semana

**Files:**
- Modify: `app/routes/candidatos.py` (`ejecutar_asignacion` ~l.102; nueva vista junto a ella)
- Modify: `app/services/asignacion.py`: nueva función `profesores_con_reservas(semana_carga) -> list[dict]`
- Test: `tests/test_excluir_entrevistadores.py`

**Interfaces:**
- Consumes: Task 1, `ejecutar_asignacion_automatica(..., profesores_excluidos=...)`.
- Produces: `profesores_con_reservas(semana_carga: str) -> list[dict]` con `{"id": int, "nombre": str}` (nombre = `nombre_completo` o `username`), ordenada por nombre, solo profesores con alguna `Reserva` en la semana de entrevistas (lunes–viernes de la semana siguiente a `semana_carga`, calculada igual que en `ejecutar_asignacion_automatica`; extraer ese cálculo a un helper privado compartido para no duplicarlo).
- Produces: `GET /admin/candidatos/profesores-semana/<semana_carga>` (`@admin_required`, endpoint `profesores_semana`) → `{"profesores": [...]}`.

- [ ] **Step 1: Tests que fallan** (usan `admin_client`, `admin_user`):
  - `test_post_acepta_profesores_excluidos`: POST JSON `{"semana_carga": "2026-W42", "profesores_excluidos": [A.id]}` → 200 y A sin asignaciones.
  - `test_post_sin_el_campo_sigue_funcionando`: igual sin la clave → 200.
  - `test_post_basura_no_da_500`: `"profesores_excluidos": ["x", null, 3.5]` → 200.
  - `test_get_profesores_semana`: dos profesores con reserva en W43 y uno sin → GET `/admin/candidatos/profesores-semana/2026-W42` devuelve solo los dos, ordenados por nombre.
  - `test_get_profesores_semana_sin_reservas`: lista vacía, 200.
  - `test_get_requiere_admin`: `client` sin sesión no obtiene 200 (redirige/401 según `admin_required`).
- [ ] **Step 2:** Run los tests. Expected: FAIL (404 en el GET; POST ignora el campo).
- [ ] **Step 3: Implementar** la lectura de `data.get("profesores_excluidos")` en `ejecutar_asignacion` pasándolo al servicio (si no es lista, tratarlo como vacío), y la vista `profesores_semana` que llama a `profesores_con_reservas`. Validar que `semana_carga` tiene formato `AAAA-Wss`; si no, 400 con `{"error": ...}`.
- [ ] **Step 4:** Run `pytest tests/test_excluir_entrevistadores.py tests/test_create_app.py -v`. Expected: PASS (incluido que ningún endpoint lleve punto).
- [ ] **Step 5:** Commit `feat: endpoint y parámetro para excluir profesores`.

### Task 3: Interfaz en el formulario de asignación

**Files:**
- Modify: `app/templates/admin_candidatos.html` (formulario ~l.183–187; JS de envío ~l.718–740)

**Interfaces:**
- Consumes: `GET /admin/candidatos/profesores-semana/<semana>` y el campo `profesores_excluidos` del POST (Task 2).

- [ ] **Step 1:** Bajo el bloque "Máximo por Profesor", añadir un contenedor `#profesoresExcluidos` con título "Profesores que no entrevistan esta semana (opcional)" y texto de ayuda "Marca a quien no vaya a hacer entrevistas; sus franjas no se usarán en esta asignación". Casillas `<input type="checkbox" class="chk-excluir" value="{id}">` generadas por JS.
- [ ] **Step 2:** JS: función `cargarProfesoresSemana()` que hace fetch del GET con el valor de `#semanaCargaAsignacion`, repinta las casillas (mensaje "Sin reservas esa semana" si la lista está vacía; escapar el nombre antes de insertarlo en HTML) y se llama al cargar la página y en el `change` del selector. Al repintar se pierden las marcas anteriores (es correcto: la exclusión es por semana).
- [ ] **Step 3:** En el `formData` del envío, añadir `profesores_excluidos: [...document.querySelectorAll('.chk-excluir:checked')].map(c => parseInt(c.value, 10))`. En el texto de confirmación de SweetAlert, si hay excluidos, mostrar cuántos.
- [ ] **Step 4: Verificación manual** (el proyecto no tiene tests de UI): con `FLASK_ENV=development python run.py`, entrar en `/admin/candidatos`, comprobar que al cambiar la semana se actualizan las casillas, marcar un profesor, ejecutar y confirmar en `/admin/candidatos/asignaciones/<semana>` que no tiene candidatos nuevos y que el log de asignación lo menciona.
- [ ] **Step 5:** `pytest -q` completo. Expected: sin fallos nuevos. Commit `feat: selector de profesores excluidos en la asignación automática`.

---

## Autorrevisión

- Cobertura del diseño: UI (T3), ruta (T2), servicio y `_hueco_valido` (T1), existentes intactas (T1 test), traspaso (T1 test), registro (T1), pruebas (T1–T2). Sin huecos.
- Tipos coherentes: `profesores_excluidos` (colección de ids) en T1/T2/T3; `profesores_con_reservas` definido en T2 y usado solo allí.
- Proporción: plan acorde con un diseño corto.
