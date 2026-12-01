from datetime import date, time
from decimal import Decimal

from models.importacion_venta import (
    ArchivoVenta,
    AvisoVenta,
    ComprobanteVenta,
    LineaVenta,
    ReporteValidacionVenta,
)
from services.importacion_ventas_pg import (
    ContextoPostgresVentas,
    PersistenciaPostgresVentas,
)


class ConexionFake:
    def __init__(self):
        self.estado = 'abierta'
        self.confirmaciones = 0
        self.reversiones = 0
        self.consultas = []
        self.fila = None

    def cursor(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *argumentos):
        return False

    def execute(self, consulta, parametros=None):
        self.consultas.append((consulta, parametros))

    def fetchone(self):
        return self.fila

    def fetchall(self):
        return []

    def commit(self):
        self.confirmaciones += 1
        self.estado = 'confirmada'

    def rollback(self):
        self.reversiones += 1
        self.estado = 'revertida'

    def close(self):
        self.estado = 'cerrada'


class VentasFake:
    def __init__(self, hash_duplicado=False, tickets=(), productos=None):
        self.hash_duplicado = hash_duplicado
        self.tickets = set(tickets)
        self.productos = productos or {}
        self.consultas_hash = 0
        self.consultas_tickets = []
        self.consultas_productos = []
        self.intentos = []
        self.errores = []
        self.ventas_creadas = []
        self.detalles = []
        self.confirmaciones_importacion = []

    def existe_hash(self, hash_archivo, cursor=None):
        self.consultas_hash += 1
        return self.hash_duplicado

    def tickets_existentes(self, tickets, cursor=None):
        self.consultas_tickets.append(tuple(tickets))
        return self.tickets

    def productos_por_codigos(self, codigos, cursor=None):
        self.consultas_productos.append(tuple(codigos))
        return self.productos

    def crear_importacion(
        self, id_usuario, nombre_archivo, hash_archivo, total_filas, cursor,
        estado='pendiente',
    ):
        self.intentos.append((
            id_usuario, nombre_archivo, hash_archivo, total_filas, estado,
        ))
        return 77

    def registrar_errores(self, id_importacion, avisos, cursor):
        self.errores.append((id_importacion, list(avisos)))

    def crear_venta(self, comprobante, id_importacion, cursor):
        self.ventas_creadas.append((comprobante, id_importacion))
        return 100 + len(self.ventas_creadas)

    def guardar_detalle(self, id_venta, numero_linea, linea, cursor):
        self.detalles.append((id_venta, numero_linea, linea))

    def confirmar_importacion(
        self, id_importacion, validos, rechazados, cursor, estado='completada',
    ):
        self.confirmaciones_importacion.append(
            (id_importacion, validos, rechazados, estado)
        )


def _linea(codigo, id_producto=None, resolucion='pendiente'):
    return LineaVenta(
        numero_fila=2,
        comprobante='V-001',
        fecha=date(2026, 11, 25),
        hora=time(9, 0),
        caja='Caja 01',
        cajero='Ana',
        metodo_pago='Efectivo',
        codigo=codigo,
        producto='Producto',
        categoria='Categoria',
        cantidad=1,
        precio_unitario=Decimal('10.00'),
        subtotal=Decimal('10.00'),
        descuento=Decimal('0.00'),
        total_linea=Decimal('10.00'),
        id_producto=id_producto,
        resolucion_estado=resolucion,
    )


def _reporte():
    return ReporteValidacionVenta(
        archivo=ArchivoVenta('ventas.xlsx', 512, 'hash-ventas'),
        total_filas=3,
        lineas_validas=[object(), object()],
        errores=[AvisoVenta(4, 'Producto', 'X', 'No existe')],
    )


def _reporte_guardado():
    lineas = (
        _linea('ZEY-L001', 1, 'resuelto'),
        _linea('ZEY-L002', 2, 'resuelto'),
    )
    comprobante = ComprobanteVenta(
        ticket='V-001',
        fecha=date(2026, 11, 25),
        hora=time(9, 0),
        caja='Caja 01',
        cajero='Ana',
        metodo_pago='Efectivo',
        lineas=lineas,
    )
    return ReporteValidacionVenta(
        archivo=ArchivoVenta('ventas.xlsx', 512, 'hash-ventas'),
        total_filas=2,
        lineas_validas=list(lineas),
        comprobantes=[comprobante],
        id_importacion=9,
    )


def test_contexto_consulta_postgres_y_cachea_resultados():
    conexion = ConexionFake()
    repositorio = VentasFake(
        hash_duplicado=True,
        tickets={'V-001'},
        productos={'ZEY-L001': {'id_producto': 1, 'nombre': 'Lejía', 'categoria': 'Limpieza'}},
    )
    contexto = ContextoPostgresVentas(
        ventas=repositorio,
        conexion_factory=lambda: conexion,
    )

    assert contexto.existe_hash('hash-ventas') is True
    assert contexto.existe_hash('hash-ventas') is True
    assert repositorio.consultas_hash == 1

    assert contexto.tickets_existentes(['V-002', 'V-001', 'V-002']) == {'V-001'}
    assert contexto.tickets_existentes(['V-002', 'V-001']) == {'V-001'}
    assert repositorio.consultas_tickets == [('V-001', 'V-002')]

    assert contexto.productos_por_codigos(['ZEY-L001'])['ZEY-L001']['id_producto'] == 1
    assert len(repositorio.consultas_productos) == 1

    contexto.cerrar()
    assert conexion.estado == 'cerrada'


def test_persistencia_crea_intento_y_registra_errores():
    conexion = ConexionFake()
    repositorio = VentasFake()
    persistencia = PersistenciaPostgresVentas(
        ventas=repositorio,
        conexion_factory=lambda: conexion,
    )
    reporte = _reporte()

    id_intento = persistencia.crear_intento(reporte, 'con_errores', 9)
    persistencia.registrar_errores(id_intento, reporte.errores)

    assert id_intento == 77
    assert repositorio.intentos == [
        (9, 'ventas.xlsx', 'hash-ventas', 3, 'con_errores')
    ]
    assert repositorio.errores == [(77, reporte.errores)]
    assert any('registros_validos' in consulta for consulta, _ in conexion.consultas)
    assert conexion.confirmaciones == 2


def test_persistencia_sin_usuario_no_crea_intento():
    repositorio = VentasFake()
    persistencia = PersistenciaPostgresVentas(
        ventas=repositorio,
        conexion_factory=ConexionFake,
    )

    assert persistencia.crear_intento(_reporte(), 'validado') is None
    assert repositorio.intentos == []


def test_crear_intento_no_cuenta_aviso_general_como_rechazo():
    conexion = ConexionFake()
    repositorio = VentasFake()
    persistencia = PersistenciaPostgresVentas(
        ventas=repositorio,
        conexion_factory=lambda: conexion,
    )
    reporte = ReporteValidacionVenta(
        archivo=ArchivoVenta('ventas.xlsx', 0, 'hash-duplicado'),
        total_filas=0,
        errores=[AvisoVenta(
            0,
            'Archivo',
            'ventas.xlsx',
            'Este archivo ya fue importado anteriormente.',
        )],
    )

    id_intento = persistencia.crear_intento(reporte, 'con_errores', 9)

    actualizaciones = [
        parametros
        for consulta, parametros in conexion.consultas
        if 'UPDATE public.importaciones' in consulta
        and 'registros_validos' in consulta
    ]
    assert id_intento == 77
    assert repositorio.intentos == [
        (9, 'ventas.xlsx', 'hash-duplicado', 0, 'con_errores')
    ]
    assert actualizaciones == [(0, 0, 77)]
    assert conexion.confirmaciones == 1


def test_persistencia_revierte_si_falla_la_creación():
    conexion = ConexionFake()

    def fallar(*_argumentos, **_keywords):
        raise RuntimeError('fallo de base de datos')

    conexion.execute = fallar
    persistencia = PersistenciaPostgresVentas(
        ventas=VentasFake(),
        conexion_factory=lambda: conexion,
    )

    try:
        persistencia.crear_intento(_reporte(), 'validado', 9)
    except RuntimeError:
        pass
    else:
        raise AssertionError('Debe propagar el error de PostgreSQL')

    assert conexion.reversiones == 1
    assert any(call is fallar for call in [conexion.execute])


def test_guardar_persiste_ventas_detalle_y_confirmar():
    conexion = ConexionFake()
    conexion.fila = (9, 'validado', 'hash-ventas')
    repositorio = VentasFake()
    persistencia = PersistenciaPostgresVentas(
        ventas=repositorio,
        conexion_factory=lambda: conexion,
    )

    resultado = persistencia.guardar(_reporte_guardado(), 9)

    assert resultado.id_importacion == 9
    assert resultado.ventas == 1
    assert resultado.lineas == 2
    assert resultado.pendientes == 0
    assert len(repositorio.ventas_creadas) == 1
    assert [detalle[1] for detalle in repositorio.detalles] == [1, 2]
    assert repositorio.confirmaciones_importacion == [(9, 2, 0, 'completada')]
    assert conexion.confirmaciones == 1
    assert conexion.reversiones == 0


def test_guardar_rechaza_lineas_pendientes():
    conexion = ConexionFake()
    conexion.fila = (9, 'validado', 'hash-ventas')
    repositorio = VentasFake()
    persistencia = PersistenciaPostgresVentas(
        ventas=repositorio,
        conexion_factory=lambda: conexion,
    )
    linea = _linea('J001')
    comprobante = ComprobanteVenta(
        ticket='V-001',
        fecha=date(2026, 11, 25),
        hora=time(9, 0),
        caja='Caja 01',
        cajero='Ana',
        metodo_pago='Efectivo',
        lineas=(linea,),
    )
    reporte = ReporteValidacionVenta(
        archivo=ArchivoVenta('ventas.xlsx', 512, 'hash-ventas'),
        total_filas=1,
        lineas_validas=[linea],
        comprobantes=[comprobante],
        id_importacion=9,
    )

    try:
        persistencia.guardar(reporte, 9)
    except ValueError as error:
        assert 'productos sin resolver' in str(error)
    else:
        raise AssertionError('Debe rechazar líneas pendientes')

    assert repositorio.ventas_creadas == []
    assert conexion.reversiones == 1


def test_guardar_revierte_si_el_ticket_ya_existe():
    conexion = ConexionFake()
    conexion.fila = (9, 'validado', 'hash-ventas')
    repositorio = VentasFake(tickets={'V-001'})
    persistencia = PersistenciaPostgresVentas(
        ventas=repositorio,
        conexion_factory=lambda: conexion,
    )

    try:
        persistencia.guardar(_reporte_guardado(), 9)
    except ValueError as error:
        assert 'Ya existen comprobantes' in str(error)
    else:
        raise AssertionError('Debe rechazar tickets ya registrados')

    assert repositorio.ventas_creadas == []
    assert repositorio.detalles == []
    assert repositorio.confirmaciones_importacion == []
    assert conexion.reversiones == 1
    assert conexion.confirmaciones == 0
