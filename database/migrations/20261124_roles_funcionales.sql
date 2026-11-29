-- Actualización transaccional e idempotente. No borra usuarios ni contraseñas.
-- Por solicitud del proyecto, las cuentas de relleno «trabajador» se reparten al azar.
BEGIN;
SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '30s';
LOCK TABLE public.usuarios IN ACCESS EXCLUSIVE MODE;

-- Incluye el requisito de la versión anterior para bases aún no actualizadas.
ALTER TABLE public.usuarios
    ADD COLUMN IF NOT EXISTS debe_cambiar_password BOOLEAN NOT NULL DEFAULT FALSE;

-- Admite los nombres de CHECK tanto del esquema oficial como de instalaciones antiguas.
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
UPDATE public.usuarios
SET rol = (ARRAY['logistica', 'almacen', 'caja'])[1 + floor(random() * 3)::int]
WHERE rol = 'trabajador';

ALTER TABLE public.usuarios ADD CONSTRAINT ck_usuarios_rol
    CHECK (rol IN ('administrador', 'gerente_comercial', 'logistica', 'almacen', 'caja'));
COMMIT;
