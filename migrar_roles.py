"""py -B migrar_roles.py [--aplicar]. Usa la misma conexión que main.py."""

import argparse

import psycopg

from config.database import obtener_conexion


# Compatibilidad para bases antiguas; las instalaciones nuevas usan flamar_unida.sql.
SQL_MIGRACION_ROLES = """
BEGIN;
SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '30s';
LOCK TABLE public.usuarios IN ACCESS EXCLUSIVE MODE;

ALTER TABLE public.usuarios
    ADD COLUMN IF NOT EXISTS debe_cambiar_password BOOLEAN NOT NULL DEFAULT FALSE;

DO $$
DECLARE restriccion RECORD;
BEGIN
    IF EXISTS (SELECT 1 FROM public.usuarios
               WHERE rol IS NULL OR rol NOT IN
                   ('administrador', 'gerente', 'trabajador', 'gerente_comercial', 'logistica', 'almacen', 'caja')) THEN
        RAISE EXCEPTION 'Hay roles desconocidos. Revise las cuentas antes de migrar.';
    END IF;
    FOR restriccion IN
        SELECT c.conname FROM pg_constraint c
        JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attname = 'rol'
        WHERE c.conrelid = 'public.usuarios'::regclass AND c.contype = 'c'
          AND c.conkey = ARRAY[a.attnum]::smallint[]
    LOOP
        EXECUTE format('ALTER TABLE public.usuarios DROP CONSTRAINT %I', restriccion.conname);
    END LOOP;
END $$;

UPDATE public.usuarios SET rol = 'gerente_comercial' WHERE rol = 'gerente';
-- Las cuentas de relleno trabajador se reparten al azar, por solicitud del proyecto.
UPDATE public.usuarios
SET rol = (ARRAY['logistica', 'almacen', 'caja'])[1 + floor(random() * 3)::int]
WHERE rol = 'trabajador';

ALTER TABLE public.usuarios ADD CONSTRAINT ck_usuarios_rol
    CHECK (rol IN ('administrador', 'gerente_comercial', 'logistica', 'almacen', 'caja'));
COMMIT;
"""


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
                cursor.execute(SQL_MIGRACION_ROLES)
                cursor.execute('SELECT rol, count(*) FROM public.usuarios GROUP BY rol ORDER BY rol')
                print('Después:', cursor.fetchall())
                print('Migración completada. Vuelve a iniciar sesión en la aplicación.')
        return 0
    except (psycopg.Error, ValueError, OSError) as error:
        print('No se pudo completar la migración:', error)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
