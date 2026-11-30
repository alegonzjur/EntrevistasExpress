# Elegir la posición dentro de la franja en la gestión manual

## Intención
Las franjas actuales (15 min) tienen 2 posiciones (p. ej. 15:30 y 15:45). Hoy la interfaz de gestión manual decide la posición sola; el admin debe poder elegirla. A partir de 2027 (entrevistas de 20 min) esto dejará de existir, así que el cambio debe quedar aislado y fácil de retirar.

## Objetivos
- Selector de hora en el panel "Asignación Rápida", para asignar y para reasignar.
- 2 huecos libres: elegir entre las dos horas (por defecto la primera). 1 hueco libre: solo se ofrece la hora libre, fija.
- Corregir el bug existente: con solo la posición 1 libre, la UI enviaba posición 2 y el backend respondía "ya ocupada".
- La lista de asignaciones muestra la hora (15:30) en lugar de "Pos.1".

## No objetivos
- Sin cambios de modelo ni de esquema SQL (`Asignacion.posicion` y `minuto_inicio` ya existen).
- No se toca la asignación automática.

## Restricciones
- Sin Blueprints; rutas en `app/routes/asignaciones.py`.
- Código y UI en español.

## Enfoque
Único razonable: el backend ya admite `posicion`. La UI calcula las posiciones libres a partir de las asignaciones de la reserva y envía la elegida. El backend valida que `posicion` sea 1 o 2 (400 si no). Elegido por el usuario el 2026-11-30.

## A criterio del implementador
- Cómo pasar a la plantilla las posiciones ocupadas de cada reserva (p. ej. `data-posiciones-libres`).
- Comentario que marque el bloque como temporal hasta 2027.
- Tests en `tests/` para la validación de `posicion` y el caso de la posición 1 libre.
