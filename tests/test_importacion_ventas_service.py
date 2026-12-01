from datetime import date, time
from decimal import Decimal
from pathlib import Path

from models.importacion_venta import ResumenVenta
from services.importacion_ventas_service import COLUMNS, ImportacionVentasService
from views.import_shared import TableData


class ContextoFalso:
    def __init__(
        self,
        hash_duplicado=False,
        tickets=(),
        productos=None,
    ):
        self.hash_duplicado = hash_duplicado
        self.tickets = set(tickets)
        self.productos = productos or {}

    def existe_hash(self, _hash):
        return self.hash_duplicado

    def tickets_existentes(self, _tickets):
        return self.tickets

    def productos_por_codigos(self, codigos):
        return {
            codigo: self.productos[codigo]
            for codigo in codigos if codigo in self.productos
        }


class PersistenciaFalsa:
    def __init__(self):
        self.intentos = []
        self.errores = []

    def crear_intento(self, reporte, estado, id_usuario=None):
        self.intentos.append((
            reporte.archivo.nombre,
            estado,
            reporte.total_filas,
            reporte.correctas,
            reporte.total_errores,
            id_usuario,
        ))
        return 99

    def registrar_errores(self, id_intento, errores):
        self.errores.append((id_intento, list(errores)))


def _producto(nombre='Lejía 1 L', categoria='Limpieza'):
    return {'id_producto': 15, 'nombre': nombre, 'categoria': categoria}


def _fila(
    ticket='V-20261125-001',
    fecha='2026-11-25',
    hora='14:35:12',
    caja='Caja 01',
    cajero='Ana',
    medio='Efectivo',
    codigo='ZEY-L001',
    producto='Lejía 1 L',
    categoria='Limpieza',
    cantidad='10',
    precio='7.50',
    subtotal='75.00',
    descuento='0.00',
    total='75.00',
):
    return (
        ticket, fecha, hora, caja, cajero, medio, codigo, producto, categoria,
        cantidad, precio, subtotal, descuento, total,
    )


def _datos(filas, headers=None):
    return TableData(
        path=None,
        name='ventas.xlsx',
        extension='.xlsx',
        size_bytes=512,
        modified=None,
        headers=list(headers or COLUMNS),
        rows=list(filas),
        total=len(filas),
    )


def _servicio(datos, contexto=None, persistencia=None, lector=None):
    return ImportacionVentasService(
        lector=lector or (lambda _ruta: datos),
        contexto=contexto or ContextoFalso(),
        persistencia=persistencia or PersistenciaFalsa(),
    )


def _ruta(tmp_path):
    ruta = tmp_path / 'ventas.xlsx'
    ruta.write_bytes(b'contenido')
    return ruta


def test_valida_comprobantes_y_persiste_intento(tmp_path):
    persistencia = PersistenciaFalsa()
    contexto = ContextoFalso(productos={
        'ZEY-L001': _producto(),
        'ZEY-A001': _producto('Arroz 5 kg', 'Abarrotes'),
    })
    datos = _datos([
        _fila(),
        _fila(
            ticket='V-20261125-002',
            codigo='ZEY-A001',
            producto='Arroz 5 kg',
            categoria='Abarrotes',
            cantidad='4',
            precio='18.00',
            subtotal='72.00',
            descuento='2.00',
            total='70.00',
        ),
    ])

    reporte = _servicio(datos, contexto, persistencia).validar(_ruta(tmp_path), 7)

    assert reporte.total_filas == 2
    assert reporte.correctas == 2
    assert reporte.es_valido
    assert reporte.id_importacion == 99
    assert persistencia.intentos == [
        ('ventas.xlsx', 'validado', 2, 2, 0, 7)
    ]
    assert persistencia.errores == [(99, [])]
    resumen = ImportacionVentasService.construir_resumen(reporte)
    assert isinstance(resumen, ResumenVenta)
    assert resumen.comprobantes == 2
    assert resumen.lineas == 2
    assert resumen.unidades == 14
    assert resumen.total == Decimal('145.00')
    assert resumen.fecha_min == date(2026, 11, 25)
    vistas = ImportacionVentasService.construir_comprobantes_vista_previa(reporte)
    assert len(vistas) == 2
    assert vistas[0].fecha == '25/11/2026'
    assert vistas[0].hora == '14:35:12'
    assert vistas[0].total == 'S/ 75.00'
    assert vistas[1].total == 'S/ 70.00'
    assert vistas[0].detalles[0].estado == 'Válido'
    assert reporte.comprobantes[0].lineas[0].id_producto == 15
    assert reporte.comprobantes[0].lineas[0].resolucion_estado == 'resuelto'


def test_varias_lineas_del_mismo_comprobante_no_son_duplicado(tmp_path):
    contexto = ContextoFalso(productos={
        'ZEY-L001': _producto(),
        'ZEY-A001': _producto('Arroz 5 kg', 'Abarrotes'),
    })
    datos = _datos([
        _fila(),
        _fila(
            codigo='ZEY-A001',
            producto='Arroz 5 kg',
            categoria='Abarrotes',
            cantidad='4',
            precio='18.00',
            subtotal='72.00',
            total='72.00',
        ),
    ])

    reporte = _servicio(datos, contexto).validar(_ruta(tmp_path))

    assert reporte.es_valido
    assert reporte.total_errores == 0
    assert reporte.correctas == 2
    assert len(reporte.comprobantes) == 1
    assert len(reporte.comprobantes[0].lineas) == 2
    vistas = ImportacionVentasService.construir_comprobantes_vista_previa(reporte)
    assert len(vistas) == 1
    assert len(vistas[0].detalles) == 2
    assert vistas[0].total == 'S/ 147.00'


def test_encabezados_incompletos_bloquean_y_guardan_error(tmp_path):
    persistencia = PersistenciaFalsa()
    headers = [columna for columna in COLUMNS if columna != 'Hora venta']
    reporte = _servicio(
        _datos([_fila()], headers), None, persistencia
    ).validar(_ruta(tmp_path))

    assert not reporte.es_valido
    assert 'Hora venta' in [aviso.campo for aviso in reporte.errores]
    assert reporte.filas_errores == []
    assert persistencia.intentos[0][1] == 'con_errores'
    assert len(persistencia.errores[0][1]) == len(reporte.errores)


def test_hash_duplicado_no_lee_el_archivo(tmp_path):
    lecturas = []
    persistencia = PersistenciaFalsa()

    def lector(_ruta):
        lecturas.append(True)
        return _datos([_fila()])

    servicio = ImportacionVentasService(
        lector=lector,
        contexto=ContextoFalso(hash_duplicado=True),
        persistencia=persistencia,
    )

    reporte = servicio.validar(_ruta(tmp_path))

    assert lecturas == []
    assert reporte.total_filas == 0
    assert reporte.correctas == 0
    assert reporte.filas_errores == []
    assert reporte.errores[0].campo == 'Archivo'
    assert 'ya fue importado' in reporte.errores[0].problema
    assert persistencia.intentos[0][1] == 'con_errores'


def test_detecta_errores_de_filas_productos_y_comprobantes(tmp_path):
    contexto = ContextoFalso(
        tickets={'V-DB-001'},
        productos={'ZEY-L001': _producto()},
    )
    persistencia = PersistenciaFalsa()
    datos = _datos([
        _fila(
            fecha='25/11/2026',
            hora='25:00:00',
            medio='Banco',
            codigo='ZEY-X001',
            subtotal='80.00',
            descuento='-1.00',
            total='79.00',
        ),
        _fila(
            ticket='V-20261125-001',
            caja='Caja 02',
            producto='Otro producto',
            categoria='Otra categoría',
        ),
        _fila(ticket='V-DB-001'),
        _fila(ticket='V-CANT-001', cantidad='2.5'),
    ])

    reporte = _servicio(datos, contexto, persistencia).validar(_ruta(tmp_path))

    campos = {aviso.campo for aviso in reporte.errores}
    assert 'Fecha venta' in campos
    assert 'Hora venta' in campos
    assert 'Medio de pago' in campos
    assert 'Cantidad vendida' in campos
    assert 'Subtotal (S/)' in campos
    assert 'Descuento (S/)' in campos
    assert 'Total línea (S/)' in campos
    assert 'N° comprobante' in campos
    assert 'Caja' in campos
    assert 'Código producto' in campos
    assert 'Producto' not in campos
    assert 'Categoría' not in campos
    advertencias = {aviso.campo for aviso in reporte.advertencias}
    assert {'Producto', 'Categoría'} <= advertencias
    assert 'Código producto' not in advertencias
    assert all(aviso.grave is False for aviso in reporte.advertencias)
    assert not reporte.es_valido
    assert reporte.correctas == 0
    assert (
        reporte.total_errores + reporte.total_advertencias
        == len(persistencia.errores[0][1])
    )


def test_codigo_ausente_bloquea_la_importacion(tmp_path):
    persistencia = PersistenciaFalsa()
    datos = _datos([
        _fila(
            ticket='V-PEND-001',
            codigo='J001',
            producto='Carrito deportivo',
            categoria='Juguetes',
        ),
    ])

    reporte = _servicio(datos, ContextoFalso(), persistencia).validar(_ruta(tmp_path))

    assert not reporte.es_valido
    assert reporte.correctas == 0
    assert reporte.total_errores == 1
    assert reporte.total_advertencias == 0
    assert reporte.errores[0].campo == 'Código producto'
    assert reporte.errores[0].grave is True
    assert reporte.lineas_validas == []
    assert len(reporte.comprobantes) == 1
    assert reporte.comprobantes[0].estado == 'Error'
    assert reporte.comprobantes[0].lineas[0].estado == 'Error'
    assert reporte.comprobantes[0].lineas[0].id_producto is None
    assert persistencia.errores[0][1][0].grave is True


def test_nombre_y_categoria_distintos_no_bloquean_y_se_resuelven(tmp_path):
    persistencia = PersistenciaFalsa()
    contexto = ContextoFalso(productos={'ZEY-L001': _producto()})
    datos = _datos([
        _fila(producto='Lejía 1 litro', categoria='Aseo'),
    ])

    reporte = _servicio(datos, contexto, persistencia).validar(_ruta(tmp_path))

    assert reporte.es_valido
    assert reporte.correctas == 1
    assert reporte.total_errores == 0
    assert reporte.total_advertencias == 2
    assert {aviso.campo for aviso in reporte.advertencias} == {'Producto', 'Categoría'}
    assert all(aviso.grave is False for aviso in reporte.advertencias)
    linea = reporte.lineas_validas[0]
    assert linea.id_producto == 15
    assert linea.resolucion_estado == 'resuelto'
    assert linea.resuelto_en is not None


def test_tolerancia_de_un_centavo_acepta_cálculos(tmp_path):
    contexto = ContextoFalso(productos={'ZEY-L001': _producto()})
    datos = _datos([
        _fila(
            ticket='V-TOL-001',
            cantidad='3',
            precio='0.01',
            subtotal='0.04',
            descuento='0.00',
            total='0.03',
        ),
    ])

    reporte = _servicio(datos, contexto).validar(_ruta(tmp_path))

    assert reporte.es_valido
    assert reporte.correctas == 1
    assert reporte.lineas_validas[0].total_linea == Decimal('0.03')


def test_métodos_de_pago_y_hora_nativa_se_normalizan(tmp_path):
    contexto = ContextoFalso(productos={'ZEY-L001': _producto()})
    fila = list(_fila(ticket='V-HORA-001'))
    fila[2] = time(9, 5, 3)
    fila[5] = 'tarjeta débito'
    datos = _datos([tuple(fila)])

    reporte = _servicio(datos, contexto).validar(_ruta(tmp_path))

    assert reporte.es_valido
    assert reporte.comprobantes[0].hora == time(9, 5, 3)
    assert reporte.comprobantes[0].metodo_pago == 'Tarjeta'
