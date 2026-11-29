"""py -B migrar_roles.py [--aplicar]. Usa la misma conexión que main.py."""

import argparse
from pathlib import Path

import psycopg

from config.database import obtener_conexion


def main():
    parser = argparse.ArgumentParser(description='Revisar o aplicar los cinco roles funcionales.')
    parser.add_argument('--aplicar', action='store_true', help='Aplicar la migración; sin esto solo se consulta.')
    args = parser.parse_args()
    try:
        with obtener_conexion() as conexion:
            # El SQL contiene su propio BEGIN/COMMIT; la vista previa no abre
            # una transacción implícita antes de ejecutarlo.
            conexion.autocommit = True
            with conexion.cursor() as cursor:
                cursor.execute('SELECT current_database()')
                print('Base de datos:', cursor.fetchone()[0])
                cursor.execute('SELECT rol, count(*) FROM public.usuarios GROUP BY rol ORDER BY rol')
                print('Antes:', cursor.fetchall())
                if not args.aplicar:
                    print('Sin cambios. Haz una copia de seguridad y cierra la aplicación.')
                    print('Para aplicar: py -B migrar_roles.py --aplicar')
                    return 0
                archivo = Path(__file__).resolve().parent / 'database/migrations/20261124_roles_funcionales.sql'
                cursor.execute(archivo.read_text(encoding='utf-8'))
                cursor.execute('SELECT rol, count(*) FROM public.usuarios GROUP BY rol ORDER BY rol')
                print('Después:', cursor.fetchall())
                print('Migración completada. Vuelve a iniciar sesión en la aplicación.')
        return 0
    except (psycopg.Error, ValueError, OSError) as error:
        print('No se pudo completar la migración:', error)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
