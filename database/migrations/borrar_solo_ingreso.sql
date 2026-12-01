BEGIN;

ALTER TABLE public.importaciones
    ADD COLUMN IF NOT EXISTS ingreso_eliminado BOOLEAN NOT NULL DEFAULT FALSE;

UPDATE public.importaciones
SET ingreso_eliminado = FALSE
WHERE ingreso_eliminado IS NULL;

ALTER TABLE public.importaciones
    ALTER COLUMN ingreso_eliminado SET NOT NULL;

CREATE INDEX IF NOT EXISTS idx_importaciones_ingreso_pendiente
    ON public.importaciones (id_usuario)
    WHERE ingreso_eliminado = FALSE;

COMMIT;
