BEGIN;

ALTER TABLE public.importaciones
    ADD COLUMN IF NOT EXISTS ventas_eliminada BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS observacion TEXT;

UPDATE public.importaciones
SET ventas_eliminada = FALSE
WHERE ventas_eliminada IS NULL;

ALTER TABLE public.importaciones
    ALTER COLUMN ventas_eliminada SET NOT NULL;

CREATE INDEX IF NOT EXISTS idx_importaciones_ventas_historial
    ON public.importaciones (id_usuario, fecha_importacion DESC)
    WHERE estado = 'completada' AND ventas_eliminada = FALSE;

COMMIT;
