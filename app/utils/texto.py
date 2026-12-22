"""Utilidades de texto."""

import unicodedata


def clave_alfabetica(texto):
    """Clave para ordenar sin distinguir mayúsculas ni acentos, de modo que
    "Ángel" vaya con la A y no detrás de la Z."""
    descompuesto = unicodedata.normalize("NFD", texto.casefold())
    return "".join(c for c in descompuesto if not unicodedata.combining(c))
