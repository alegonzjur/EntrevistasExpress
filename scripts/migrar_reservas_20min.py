#!/usr/bin/env python
"""
Reubica las reservas futuras (desde 2027-01-04) a la rejilla de 20 minutos.

    python scripts/migrar_reservas_20min.py            # SIMULACIÓN: solo informa
    python scripts/migrar_reservas_20min.py --aplicar  # modifica la base de datos

Ejecutar siempre primero sin --aplicar y revisar el informe. Haz copia de
seguridad de la base de datos antes de aplicar. Ver app/services/migracion_20min.py.
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402
from app.services import migracion_20min as mig  # noqa: E402


def _tabla(titulo, items, con_nuevo=True):
    print(f"\n{titulo} ({len(items)})")
    for i in items:
        destino = f" -> {i['nuevo']}" if con_nuevo and i["nuevo"] else ""
        extra = f"  [{i['asignaciones']} asignación(es)]" if i.get("asignaciones") else ""
        print(f"  reserva {i['id']:>5}  {i['fecha']}  {i['usuario']:<15} {i['actual']}{destino}{extra}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--aplicar", action="store_true", help="aplicar los cambios (por defecto solo simula)")
    args = ap.parse_args()

    app = create_app()
    with app.app_context():
        plan = mig.planificar()
        print(f"Reservas que ya cumplen la rejilla de 20 min: {plan['correctas']}")
        _tabla("A REUBICAR (sin asignaciones)", plan["mover"])
        _tabla("CON ASIGNACIONES - NO SE TOCAN, revisar a mano", plan["con_asignaciones"])
        _tabla("HORA NO RECONOCIDA - NO SE TOCAN", plan["raras"], con_nuevo=False)

        if not args.aplicar:
            print("\nSIMULACIÓN: no se ha modificado nada. Usa --aplicar para ejecutar.")
            return
        print(f"\nAplicado: {mig.aplicar(plan)} reserva(s) reubicada(s).")


if __name__ == "__main__":
    main()