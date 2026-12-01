"""Acceso PostgreSQL para la validacion de importaciones de ventas."""

from config.database import obtener_conexion
from models.importacion_venta import (
    ImportacionVentaDetalle,
    LineaHistorialVenta,
    VentaImportacionHistorial,
)
from repositories.importacion_repository import ImportacionRepository


class ImportacionVentasRepository:
    def __init__(self, conexion_factory=None, importaciones=None):
        self._conexion_factory = conexion_factory or obtener_conexion
        self._importaciones = importaciones or ImportacionRepository()

    def existe_hash(self, hash_archivo, cursor=None):
        consulta = (
            'SELECT 1 FROM public.importaciones '
            "WHERE hash_archivo = %s AND estado = 'completada' "
            'AND COALESCE(ventas_eliminada, FALSE) = FALSE LIMIT 1'
        )
        parametros = (hash_archivo,)
        if cursor is not None:
            cursor.execute(consulta, parametros)
            return cursor.fetchone() is not None
        with self._conexion_factory() as conexion:
            with conexion.cursor() as cursor_local:
                cursor_local.execute(consulta, parametros)
                return cursor_local.fetchone() is not None

    def tickets_existentes(self, tickets, cursor=None):
        lista = sorted({str(ticket).strip() for ticket in tickets if str(ticket).strip()})
        if not lista:
            return set()
        consulta = (
            'SELECT v.ticket FROM public.ventas v '
            'JOIN public.importaciones imp '
            'ON imp.id_importacion = v.id_importacion '
            'WHERE v.ticket = ANY(%s) '
            'AND COALESCE(imp.ventas_eliminada, FALSE) = FALSE'
        )
        if cursor is not None:
            cursor.execute(consulta, (lista,))
            return {fila[0] for fila in cursor.fetchall()}
        with self._conexion_factory() as conexion:
            with conexion.cursor() as cursor_local:
                cursor_local.execute(consulta, (lista,))
                return {fila[0] for fila in cursor_local.fetchall()}

    def productos_por_codigos(self, codigos, cursor=None):
        lista = sorted({str(codigo).strip() for codigo in codigos if str(codigo).strip()})
        if not lista:
            return {}
        consulta = (
            'SELECT p.id_producto, p.codigo, p.nombre, c.nombre '
            'FROM public.productos p '
            'JOIN public.categorias c ON c.id_categoria = p.id_categoria '
            'WHERE p.codigo = ANY(%s)'
        )
        if cursor is not None:
            cursor.execute(consulta, (lista,))
            filas = cursor.fetchall()
        else:
            with self._conexion_factory() as conexion:
                with conexion.cursor() as cursor_local:
                    cursor_local.execute(consulta, (lista,))
                    filas = cursor_local.fetchall()
        return {
            fila[1]: {
                'id_producto': fila[0],
                'nombre': fila[2],
                'categoria': fila[3],
            }
            for fila in filas
        }

    def crear_venta(self, comprobante, id_importacion, cursor):
        consulta = (
            'INSERT INTO public.ventas '
            '(ticket, fecha, hora, metodo_pago, caja, cajero, id_importacion) '
            'VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id_venta'
        )
        cursor.execute(consulta, (
            comprobante.ticket,
            comprobante.fecha,
            comprobante.hora,
            comprobante.metodo_pago,
            comprobante.caja,
            comprobante.cajero,
            id_importacion,
        ))
        return cursor.fetchone()[0]

    def guardar_detalle(self, id_venta, numero_linea, linea, cursor):
        resolucion = linea.resolucion_estado or (
            'resuelto' if linea.id_producto is not None else 'pendiente'
        )
        consulta = (
            'INSERT INTO public.detalle_venta '
            '(id_venta, numero_linea, producto_codigo, id_producto, cantidad, '
            ' precio_unitario, descuento, resolucion_estado, resuelto_en) '
            'VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)'
        )
        cursor.execute(consulta, (
            id_venta,
            numero_linea,
            linea.codigo,
            linea.id_producto,
            linea.cantidad,
            linea.precio_unitario,
            linea.descuento,
            resolucion,
            linea.resuelto_en,
        ))

    def confirmar_importacion(
        self, id_importacion, validos, rechazados, cursor, estado='completada',
    ):
        return self._importaciones.confirmar_importacion(
            id_importacion, validos, rechazados, cursor, estado,
        )

    def crear_importacion(
        self, id_usuario, nombre_archivo, hash_archivo, total_filas, cursor,
        estado='pendiente',
    ):
        return self._importaciones.crear_importacion(
            id_usuario, nombre_archivo, hash_archivo, total_filas, cursor, estado,
        )

    def registrar_errores(self, id_importacion, avisos, cursor):
        return self._importaciones.registrar_errores(id_importacion, avisos, cursor)

    def obtener_importacion(self, id_importacion=None, hash_archivo=None, cursor=None):
        return self._importaciones.obtener_importacion(
            id_importacion=id_importacion,
            hash_archivo=hash_archivo,
            cursor=cursor,
        )

    def listar_historial(self, id_usuario, busqueda='', responsable='', fecha=''):
        termino = str(busqueda or '').strip()
        patron = f'%{termino}%'
        consulta = (
            'SELECT imp.id_importacion, imp.fecha_importacion, imp.nombre_archivo, '
            'COUNT(DISTINCT v.id_venta), COUNT(d.id_detalle), '
            'COALESCE(SUM(d.cantidad), 0), COALESCE(SUM(d.importe), 0), '
            "COALESCE(u.usuario, ''), imp.estado, COALESCE(imp.observacion, '') "
            'FROM public.importaciones imp '
            'JOIN public.ventas v ON v.id_importacion = imp.id_importacion '
            'LEFT JOIN public.detalle_venta d ON d.id_venta = v.id_venta '
            'LEFT JOIN public.usuarios u ON u.id_usuario = imp.id_usuario '
            "WHERE imp.estado = %s "
            'AND COALESCE(imp.ventas_eliminada, FALSE) = FALSE '
            "AND (%s = '' OR imp.nombre_archivo ILIKE %s "
            'OR v.ticket ILIKE %s OR v.cajero ILIKE %s) '
            "AND (%s = '' OR COALESCE(u.usuario, '') = %s) "
            "AND (%s = '' OR imp.fecha_importacion::date = NULLIF(%s, '')::date) "
            'GROUP BY imp.id_importacion, imp.fecha_importacion, '
            'imp.nombre_archivo, u.usuario, imp.estado, imp.observacion '
            'ORDER BY imp.fecha_importacion DESC, imp.id_importacion DESC'
        )
        parametros = (
            'completada', termino, patron, patron, patron,
            responsable or '', responsable or '',
            fecha or '', fecha or '',
        )
        with self._conexion_factory() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(consulta, parametros)
                return [
                    VentaImportacionHistorial(
                        id_importacion=fila[0],
                        fecha_importacion=fila[1],
                        archivo=fila[2],
                        comprobantes=int(fila[3] or 0),
                        lineas=int(fila[4] or 0),
                        unidades=int(fila[5] or 0),
                        total=fila[6],
                        responsable=fila[7] or '',
                        estado=fila[8] or '',
                        observacion=fila[9] or '',
                    )
                    for fila in cursor.fetchall()
                ]

    def obtener_historial(self, id_importacion, id_usuario):
        cabecera_consulta = (
            'SELECT imp.id_importacion, imp.fecha_importacion, imp.nombre_archivo, '
            'COUNT(DISTINCT v.id_venta), COUNT(d.id_detalle), '
            'COALESCE(SUM(d.cantidad), 0), COALESCE(SUM(d.importe), 0), '
            "COALESCE(u.usuario, ''), imp.estado, COALESCE(imp.observacion, '') "
            'FROM public.importaciones imp '
            'JOIN public.ventas v ON v.id_importacion = imp.id_importacion '
            'LEFT JOIN public.detalle_venta d ON d.id_venta = v.id_venta '
            'LEFT JOIN public.usuarios u ON u.id_usuario = imp.id_usuario '
            'WHERE imp.id_importacion = %s AND imp.id_usuario = %s '
            "AND imp.estado = 'completada' "
            'AND COALESCE(imp.ventas_eliminada, FALSE) = FALSE '
            'GROUP BY imp.id_importacion, imp.fecha_importacion, '
            'imp.nombre_archivo, u.usuario, imp.estado, imp.observacion'
        )
        detalle_consulta = (
            'SELECT v.ticket, v.fecha, v.hora, v.caja, v.cajero, v.metodo_pago, '
            'd.numero_linea, d.producto_codigo, COALESCE(p.nombre, d.producto_codigo), '
            "COALESCE(c.nombre, ''), d.cantidad, d.precio_unitario, d.descuento, d.importe "
            'FROM public.importaciones imp '
            'JOIN public.ventas v ON v.id_importacion = imp.id_importacion '
            'JOIN public.detalle_venta d ON d.id_venta = v.id_venta '
            'LEFT JOIN public.productos p ON p.id_producto = d.id_producto '
            'LEFT JOIN public.categorias c ON c.id_categoria = p.id_categoria '
            'WHERE imp.id_importacion = %s AND imp.id_usuario = %s '
            "AND imp.estado = 'completada' "
            'AND COALESCE(imp.ventas_eliminada, FALSE) = FALSE '
            'ORDER BY v.fecha, v.hora, v.ticket, d.numero_linea'
        )
        with self._conexion_factory() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(cabecera_consulta, (id_importacion, id_usuario))
                cabecera = cursor.fetchone()
                if cabecera is None:
                    return None
                cursor.execute(detalle_consulta, (id_importacion, id_usuario))
                detalle = tuple(
                    LineaHistorialVenta(
                        ticket=fila[0],
                        fecha=fila[1],
                        hora=fila[2],
                        caja=fila[3],
                        cajero=fila[4],
                        metodo_pago=fila[5],
                        numero_linea=fila[6],
                        codigo=fila[7],
                        producto=fila[8],
                        categoria=fila[9] or '',
                        cantidad=fila[10],
                        precio_unitario=fila[11],
                        descuento=fila[12],
                        total=fila[13],
                    )
                    for fila in cursor.fetchall()
                )
                return ImportacionVentaDetalle(
                    id_importacion=cabecera[0],
                    fecha_importacion=cabecera[1],
                    archivo=cabecera[2],
                    comprobantes=int(cabecera[3] or 0),
                    lineas=int(cabecera[4] or 0),
                    unidades=int(cabecera[5] or 0),
                    total=cabecera[6],
                    responsable=cabecera[7] or '',
                    estado=cabecera[8] or '',
                    observacion=cabecera[9] or '',
                    detalle=detalle,
                )

    def actualizar_observacion(self, id_importacion, observacion, id_usuario):
        consulta = (
            'UPDATE public.importaciones SET observacion = %s '
            'WHERE id_importacion = %s AND id_usuario = %s '
            "AND estado = 'completada' "
            'AND COALESCE(ventas_eliminada, FALSE) = FALSE'
        )
        with self._conexion_factory() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute(consulta, (observacion or '', id_importacion, id_usuario))
                actualizadas = cursor.rowcount
            if actualizadas:
                conexion.commit()
            return actualizadas

    def eliminar_importacion(self, id_importacion, id_usuario):
        with self._conexion_factory() as conexion:
            try:
                with conexion.cursor() as cursor:
                    cursor.execute(
                        'SELECT id_importacion FROM public.importaciones '
                        'WHERE id_importacion = %s AND id_usuario = %s '
                        "AND estado = 'completada' "
                        'AND COALESCE(ventas_eliminada, FALSE) = FALSE '
                        'FOR UPDATE',
                        (id_importacion, id_usuario),
                    )
                    if cursor.fetchone() is None:
                        return 0
                    cursor.execute(
                        'DELETE FROM public.detalle_venta d USING public.ventas v '
                        'WHERE d.id_venta = v.id_venta '
                        'AND v.id_importacion = %s',
                        (id_importacion,),
                    )
                    cursor.execute(
                        'DELETE FROM public.ventas WHERE id_importacion = %s',
                        (id_importacion,),
                    )
                    cursor.execute(
                        'UPDATE public.importaciones SET ventas_eliminada = TRUE '
                        'WHERE id_importacion = %s AND id_usuario = %s',
                        (id_importacion, id_usuario),
                    )
                conexion.commit()
                return 1
            except Exception:
                conexion.rollback()
                raise
