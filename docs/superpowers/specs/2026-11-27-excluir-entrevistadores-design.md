# Excluir entrevistadores en la asignación automática (diseño corto)

Estado: aprobado por el usuario en conversación (2026-11-27).

## Intención
El admin, al ejecutar la asignación automática desde `/admin/candidatos`, quiere marcar qué profesores no harán entrevistas esa semana, para que los candidatos se repartan entre el resto. Solo para esa ejecución, no un bloqueo permanente.

## Objetivos
- Seleccionar profesores a excluir en el formulario de asignación.
- Sus franjas se ignoran en todos los niveles del algoritmo.

## No objetivos
- No persistir la exclusión (sin tabla, sin migración).
- No desasignar candidatos ya asignados a esos profesores.

## Enfoques considerados
1. **Parámetro de la petición (elegido):** `profesores_excluidos: [ids]` junto a `max_por_profesor`. Sin esquema nuevo; vale solo para esa ejecución, que es lo pedido.
2. Tabla `EntrevistadorBloqueado` por semana (como `DiaBloqueado`): persiste y es auditable, pero exige migración y UI de gestión aparte; sobredimensionado para lo pedido.

## Diseño
- **UI** (`admin_candidatos.html`): bajo "Máximo por Profesor", lista de casillas con los profesores que tienen reservas en la semana de entrevistas (semana de carga + 1). Se recarga al cambiar la semana de carga. Para poblarla, un endpoint GET admin que devuelva esos profesores (id, nombre). Los ids marcados se envían en el POST.
- **Ruta** (`routes/candidatos.py::ejecutar_asignacion`): lee `profesores_excluidos` (lista de enteros, por defecto vacía) y lo pasa al servicio.
- **Servicio** (`services/asignacion.py::ejecutar_asignacion_automatica`): nuevo parámetro `profesores_excluidos=None`; en `_hueco_valido`, devolver `False` si `franja_info["entrevistador_id"]` está en el conjunto.
- **Existentes:** las asignaciones previas no se tocan.
- **Traspaso:** si las franjas restantes no alcanzan, los sobrantes pasan a la semana siguiente (comportamiento actual).
- **Registro:** anotar los profesores excluidos en la auditoría de la asignación (`LogAsignacion` / `LogActividad`, según lo que ya admita cada uno; sin cambios de esquema).

## Pruebas
Test del servicio (SQLite): con dos profesores y un excluido, ninguna asignación cae en el excluido y el resto sí se asigna; test de la ruta con `profesores_excluidos` y del endpoint de la lista.

## Para el constructor
Nombre exacto del endpoint, formato del registro en el log y detalles de la UI quedan a criterio del constructor, siguiendo las convenciones del proyecto (rutas planas sin Blueprints, registradas en `register()`).
