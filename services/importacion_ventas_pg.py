"""Adaptadores PostgreSQL para la validacion de ventas."""

from config.database import obtener_conexion
from models.importacion_venta import ResultadoGuardadoVenta
from repositories.importacion_repository import bloquear_archivo
from repositories.importacion_ventas_repository import ImportacionVentasRepository
from services.importacion_ventas_service import (
    ContextoValidacionVenta,
    PersistenciaValidacionVenta,
)


class ContextoPostgresVentas(ContextoValidacionVenta):
    def __init__(self, ventas=None, conexion_factory=None):
        self._ventas = ventas or ImportacionVentasRepository(
            conexion_factory=conexion_factory
        )
        self._conexion_factory = conexion_factory or obtener_conexion
        self._conexion = None
        self._cursor = None
        self._hashes = {}
        self._tickets = {}
        self._productos = {}

    def __enter__(self):
        self.cerrar()
        self.invalidar_cache()
        return self

    def __exit__(self, *argumentos):
        self.cerrar()
        return False

    def cerrar(self):
        if self._cursor is not None:
            self._cursor.close()
            self._cursor = None
        if self._conexion is not None:
            self._conexion.close()
            self._conexion = None

    def invalidar_cache(self):
        self._hashes = {}
        self._tickets = {}
        self._productos = {}

    def _obtener_cursor(self):
        if self._cursor is None:
            self._conexion = self._conexion_factory()
            self._cursor = self._conexion.cursor()
        return self._cursor

    def existe_hash(self, hash_archivo):
        clave = str(hash_archivo or '')
        if clave not in self._hashes:
            self._hashes[clave] = self._ventas.existe_hash(
                hash_archivo, self._obtener_cursor()
            )
        return self._hashes[clave]

    def tickets_existentes(self, tickets):
        clave = tuple(sorted({str(ticket or '') for ticket in tickets}))
        if clave not in self._tickets:
            self._tickets[clave] = set(
                self._ventas.tickets_existentes(clave, self._obtener_cursor())
            )
        return self._tickets[clave]

    def productos_por_codigos(self, codigos):
        clave = tuple(sorted({str(codigo or '') for codigo in codigos}))
        if clave not in self._productos:
            self._productos[clave] = self._ventas.productos_por_codigos(
                clave, self._obtener_cursor()
            )
        return self._productos[clave]

    def obtener_importacion(self, id_importacion=None, hash_archivo=None):
        return self._ventas.obtener_importacion(
            id_importacion=id_importacion,
            hash_archivo=hash_archivo,
            cursor=self._obtener_cursor(),
        )


class PersistenciaPostgresVentas(PersistenciaValidacionVenta):
    def __init__(self, ventas=None, conexion_factory=None, contexto=None):
        self._ventas = ventas or ImportacionVentasRepository(
            conexion_factory=conexion_factory
        )
        self._conexion_factory = conexion_factory or obtener_conexion
        self._contexto = contexto

    def listar_historial(self, id_usuario, busqueda='', responsable='', fecha=''):
        return self._ventas.listar_historial(
            id_usuario, busqueda, responsable, fecha
        )

    def obtener_historial(self, id_importacion, id_usuario):
        return self._ventas.obtener_historial(id_importacion, id_usuario)

    def actualizar_observacion(self, id_importacion, observacion, id_usuario):
        return self._ventas.actualizar_observacion(
            id_importacion, observacion, id_usuario
        )

    def eliminar_importacion(self, id_importacion, id_usuario):
        return self._ventas.eliminar_importacion(id_importacion, id_usuario)

    @staticmethod
    def _conteos(reporte):
        total = max(0, int(getattr(reporte, 'total_filas', 0) or 0))
        validos = max(0, int(getattr(reporte, 'correctas', 0) or 0))
        rechazados = max(0, len(getattr(reporte, 'filas_errores', ()) or ()))
        rechazados = min(rechazados, total)
        validos = min(validos, max(total - rechazados, 0))
        return validos, rechazados

    def crear_intento(self, reporte, estado, id_usuario=None):
        if id_usuario is None:
            return None
        conexion = self._conexion_factory()
        try:
            with conexion.cursor() as cursor:
                id_intento = self._ventas.crear_importacion(
                    id_usuario,
                    reporte.archivo.nombre,
                    reporte.archivo.hash_archivo,
                    reporte.total_filas,
                    cursor,
                    estado,
                )
                validos, rechazados = self._conteos(reporte)
                cursor.execute(
                    'UPDATE public.importaciones '
                    'SET registros_validos = %s, registros_rechazados = %s '
                    'WHERE id_importacion = %s',
                    (validos, rechazados, id_intento),
                )
            conexion.commit()
            return id_intento
        except Exception:
            conexion.rollback()
            raise
        finally:
            conexion.close()

    def registrar_errores(self, id_intento, errores):
        if id_intento is None or not errores:
            return
        conexion = self._conexion_factory()
        try:
            with conexion.cursor() as cursor:
                self._ventas.registrar_errores(id_intento, errores, cursor)
            conexion.commit()
        except Exception:
            conexion.rollback()
            raise
        finally:
            conexion.close()

    def guardar(self, reporte, id_usuario=None):
        if reporte is None or not getattr(reporte, 'es_valido', False):
            raise ValueError('La validación no está lista para guardar.')
        id_importacion = getattr(reporte, 'id_importacion', None)
        if id_importacion is None:
            raise ValueError('La importación no fue registrada. Vuelve a validar el archivo.')

        conexion = self._conexion_factory()
        try:
            with conexion.cursor() as cursor:
                bloquear_archivo(cursor, reporte.archivo.hash_archivo)
                cursor.execute(
                    'SELECT id_usuario, estado, hash_archivo '
                    'FROM public.importaciones '
                    'WHERE id_importacion = %s FOR UPDATE',
                    (id_importacion,),
                )
                fila = cursor.fetchone()
                if fila is None:
                    raise ValueError('La importación ya no existe. Vuelve a validar.')
                usuario, estado, hash_archivo = fila
                if id_usuario is not None and usuario != id_usuario:
                    raise ValueError('La importación pertenece a otro usuario.')
                if estado != 'validado':
                    raise ValueError('La importación ya fue procesada. Vuelve a validar.')
                if hash_archivo != reporte.archivo.hash_archivo:
                    raise ValueError('El archivo cambió desde la validación. Vuelve a validar.')
                if self._ventas.existe_hash(hash_archivo, cursor):
                    raise ValueError('Este archivo ya fue importado anteriormente.')

                pendientes = [
                    linea
                    for comprobante in reporte.comprobantes
                    for linea in comprobante.lineas
                    if linea.id_producto is None
                    or linea.resolucion_estado != 'resuelto'
                ]
                if pendientes:
                    raise ValueError(
                        'Hay líneas con productos sin resolver. '
                        'Corrige el catálogo y vuelve a validar.'
                    )

                tickets = [comprobante.ticket for comprobante in reporte.comprobantes]
                existentes = self._ventas.tickets_existentes(tickets, cursor)
                if existentes:
                    raise ValueError(
                        'Ya existen comprobantes registrados: ' + ', '.join(sorted(existentes))
                    )

                lineas_guardadas = 0
                for comprobante in reporte.comprobantes:
                    id_venta = self._ventas.crear_venta(
                        comprobante, id_importacion, cursor
                    )
                    for numero_linea, linea in enumerate(comprobante.lineas, start=1):
                        self._ventas.guardar_detalle(id_venta, numero_linea, linea, cursor)
                        lineas_guardadas += 1
                validos, rechazados = self._conteos(reporte)
                self._ventas.confirmar_importacion(
                    id_importacion, validos, rechazados, cursor,
                )
            conexion.commit()
        except Exception:
            conexion.rollback()
            raise
        finally:
            conexion.close()

        if self._contexto is not None:
            invalidar = getattr(self._contexto, 'invalidar_cache', None)
            if invalidar is not None:
                invalidar()
        return ResultadoGuardadoVenta(
            id_importacion=id_importacion,
            ventas=len(reporte.comprobantes),
            lineas=lineas_guardadas,
            pendientes=0,
        )
