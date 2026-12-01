"""Carga solo la estructura unificada, sin cuentas privadas ni ajustes de sesión."""

from pathlib import Path


def cargar_esquema():
    archivo = Path(__file__).resolve().parents[1] / 'database' / 'flamar_unida.sql'
    # El volcado usa una sentencia por línea para datos y configuración.
    # Las pruebas mantienen su propia transacción, search_path y límites de tiempo.
    return '\n'.join(
        linea for linea in archivo.read_text(encoding='utf-8').splitlines()
        if not linea.lstrip().startswith((
            '--', 'BEGIN;', 'COMMIT;', 'SET ', 'SELECT pg_catalog.set_config(',
            'INSERT INTO ', 'SELECT pg_catalog.setval(',
        ))
    )
