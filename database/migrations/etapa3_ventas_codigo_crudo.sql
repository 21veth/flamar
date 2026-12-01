-- Etapa 3 - Guardado de ventas con codigo de producto crudo.
-- El catalogo se resolvera en un modulo posterior de productos/inventario.
BEGIN;

ALTER TABLE public.ventas
    ADD COLUMN IF NOT EXISTS caja VARCHAR(50),
    ADD COLUMN IF NOT EXISTS cajero VARCHAR(100);

UPDATE public.ventas SET caja = '' WHERE caja IS NULL;
UPDATE public.ventas SET cajero = '' WHERE cajero IS NULL;

ALTER TABLE public.ventas
    ALTER COLUMN caja SET NOT NULL,
    ALTER COLUMN cajero SET NOT NULL;

ALTER TABLE public.errores_importacion
    ADD COLUMN IF NOT EXISTS grave BOOLEAN NOT NULL DEFAULT TRUE;

ALTER TABLE public.detalle_venta
    ADD COLUMN IF NOT EXISTS producto_codigo VARCHAR(30),
    ADD COLUMN IF NOT EXISTS resolucion_estado VARCHAR(20)
        NOT NULL DEFAULT 'pendiente',
    ADD COLUMN IF NOT EXISTS resuelto_en TIMESTAMPTZ;

UPDATE public.detalle_venta AS d
SET producto_codigo = p.codigo
FROM public.productos AS p
WHERE d.id_producto = p.id_producto
  AND (d.producto_codigo IS NULL OR btrim(d.producto_codigo) = '');

UPDATE public.detalle_venta
SET producto_codigo = ''
WHERE producto_codigo IS NULL;

UPDATE public.detalle_venta
SET resolucion_estado = 'resuelto',
    resuelto_en = CURRENT_TIMESTAMP
WHERE id_producto IS NOT NULL;

ALTER TABLE public.detalle_venta
    ALTER COLUMN producto_codigo SET NOT NULL;

ALTER TABLE public.detalle_venta
    ALTER COLUMN id_producto DROP NOT NULL;

ALTER TABLE public.detalle_venta
    DROP CONSTRAINT IF EXISTS ck_detalle_venta_producto_identidad;
ALTER TABLE public.detalle_venta
    ADD CONSTRAINT ck_detalle_venta_producto_identidad CHECK (
        btrim(producto_codigo) <> '' OR id_producto IS NOT NULL
    );

ALTER TABLE public.detalle_venta
    DROP CONSTRAINT IF EXISTS ck_detalle_venta_resolucion_estado;
ALTER TABLE public.detalle_venta
    ADD CONSTRAINT ck_detalle_venta_resolucion_estado CHECK (
        resolucion_estado IN ('pendiente', 'resuelto', 'no_encontrado')
    );

ALTER TABLE public.detalle_venta
    DROP CONSTRAINT IF EXISTS ck_detalle_venta_resolucion_coherente;
ALTER TABLE public.detalle_venta
    ADD CONSTRAINT ck_detalle_venta_resolucion_coherente CHECK (
        (resolucion_estado = 'resuelto' AND id_producto IS NOT NULL)
        OR (
            resolucion_estado IN ('pendiente', 'no_encontrado')
            AND id_producto IS NULL
        )
    );

CREATE INDEX IF NOT EXISTS idx_detalle_venta_producto_codigo
    ON public.detalle_venta (producto_codigo);

CREATE INDEX IF NOT EXISTS idx_detalle_venta_pendiente_resolucion
    ON public.detalle_venta (producto_codigo)
    WHERE id_producto IS NULL;

COMMIT;
