"""Lectura consistente del inventario usando exclusivamente las tablas actuales."""

from config.database import obtener_conexion
from models.producto_stock import ProductoStock


# Agregar cada detalle ANTES de unirlo evita multiplicar cantidades cuando hay
# varios ingresos y ventas del mismo producto. Una sola consulta = un snapshot.
CONSULTA_EXISTENCIAS = """
WITH ingresos AS (
    SELECT d.id_producto, SUM(d.cantidad) AS unidades
    FROM public.detalle_ingreso_inventario d
    JOIN public.ingresos_inventario i ON i.id_ingreso = d.id_ingreso
    JOIN public.importaciones imp ON imp.id_importacion = i.id_importacion
    WHERE imp.estado = 'completada'
      AND COALESCE(imp.ingreso_eliminado, FALSE) = FALSE
    GROUP BY d.id_producto
), ventas_acumuladas AS (
    SELECT d.id_producto, SUM(d.cantidad) AS unidades
    FROM public.detalle_venta d
    JOIN public.ventas v ON v.id_venta = d.id_venta
    JOIN public.importaciones imp ON imp.id_importacion = v.id_importacion
    WHERE imp.estado = 'completada'
      AND COALESCE(imp.ventas_eliminada, FALSE) = FALSE
      AND d.resolucion_estado = 'resuelto' AND d.id_producto IS NOT NULL
    GROUP BY d.id_producto
), ultima_compra AS (
    SELECT d.id_producto, pr.nombre AS proveedor, d.precio_compra,
           ROW_NUMBER() OVER (
               PARTITION BY d.id_producto
               ORDER BY d.fecha_ingreso DESC, i.id_ingreso DESC,
                        d.numero_fila_excel DESC
           ) AS orden
    FROM public.detalle_ingreso_inventario d
    JOIN public.ingresos_inventario i ON i.id_ingreso = d.id_ingreso
    JOIN public.importaciones imp ON imp.id_importacion = i.id_importacion
    JOIN public.proveedores pr ON pr.id_proveedor = i.id_proveedor
    WHERE imp.estado = 'completada'
      AND COALESCE(imp.ingreso_eliminado, FALSE) = FALSE
)
SELECT p.id_producto, p.codigo, p.nombre, c.nombre, p.stock_minimo,
       p.precio_venta_actual, COALESCE(i.unidades, 0), COALESCE(v.unidades, 0),
       COALESCE(u.proveedor, ''), u.precio_compra
FROM public.productos p
JOIN public.categorias c ON c.id_categoria = p.id_categoria
LEFT JOIN ingresos i ON i.id_producto = p.id_producto
LEFT JOIN ventas_acumuladas v ON v.id_producto = p.id_producto
LEFT JOIN ultima_compra u ON u.id_producto = p.id_producto AND u.orden = 1
WHERE p.activo = TRUE
ORDER BY p.nombre, p.codigo
"""


class InventarioRepository:
    def __init__(self, conexion_factory=None):
        self._conexion_factory = conexion_factory or obtener_conexion

    def listar_existencias(self):
        with self._conexion_factory() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(CONSULTA_EXISTENCIAS)
                return tuple(ProductoStock(*fila) for fila in cursor.fetchall())
