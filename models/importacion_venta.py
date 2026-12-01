"""Estructuras de datos de la importacion de ventas."""

from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path


@dataclass
class ArchivoVenta:
    nombre: str
    tamano_bytes: int
    hash_archivo: str
    hoja: str | None = None
    ruta: Path | None = None


@dataclass(frozen=True)
class LineaVenta:
    numero_fila: int
    comprobante: str
    fecha: date | None
    hora: time | None
    caja: str
    cajero: str
    metodo_pago: str
    codigo: str
    producto: str
    categoria: str
    cantidad: int
    precio_unitario: Decimal
    subtotal: Decimal
    descuento: Decimal
    total_linea: Decimal
    id_producto: int | None = None
    resolucion_estado: str = 'pendiente'
    resuelto_en: datetime | None = None
    estado: str = 'Válido'


@dataclass(frozen=True)
class ComprobanteVenta:
    ticket: str
    fecha: date | None
    hora: time | None
    caja: str
    cajero: str
    metodo_pago: str
    lineas: tuple[LineaVenta, ...] = ()
    estado: str = 'Válido'

    @property
    def total(self):
        return sum((linea.total_linea for linea in self.lineas), Decimal('0'))

    @property
    def unidades(self):
        return sum(linea.cantidad for linea in self.lineas)


@dataclass(frozen=True)
class AvisoVenta:
    numero_fila: int
    campo: str
    valor_original: str
    problema: str
    grave: bool = True


@dataclass
class ReporteValidacionVenta:
    archivo: ArchivoVenta
    total_filas: int = 0
    lineas_validas: list[LineaVenta] = field(default_factory=list)
    comprobantes: list[ComprobanteVenta] = field(default_factory=list)
    errores: list[AvisoVenta] = field(default_factory=list)
    advertencias: list[AvisoVenta] = field(default_factory=list)
    id_importacion: int | None = None

    @property
    def correctas(self):
        return len(self.lineas_validas)

    @property
    def total_errores(self):
        return len(self.errores)

    @property
    def total_advertencias(self):
        return len(self.advertencias)

    @property
    def filas_errores(self):
        return sorted({
            aviso.numero_fila for aviso in self.errores
            if aviso.numero_fila > 0
        })

    @property
    def es_valido(self):
        return not self.errores and bool(self.comprobantes)


@dataclass(frozen=True)
class ResumenVenta:
    comprobantes: int
    lineas: int
    unidades: int
    total: Decimal
    fecha_min: date | None
    fecha_max: date | None
    cajas: tuple[str, ...] = ()

    @property
    def fecha_rango(self):
        if self.fecha_min is None or self.fecha_max is None:
            return '-'
        if self.fecha_min == self.fecha_max:
            return self.fecha_min.strftime('%d/%m/%Y')
        inicio = self.fecha_min.strftime('%d/%m/%Y')
        fin = self.fecha_max.strftime('%d/%m/%Y')
        return f'{inicio} - {fin}'


@dataclass(frozen=True)
class LineaVistaPreviaVenta:
    numero_fila: int
    codigo: str
    producto: str
    categoria: str
    cantidad: int
    precio_unitario: str
    subtotal: str
    descuento: str
    total_linea: str
    estado: str = 'Válido'


@dataclass(frozen=True)
class ComprobanteVistaPreviaVenta:
    ticket: str
    fecha: str
    hora: str
    caja: str
    cajero: str
    metodo_pago: str
    lineas: int
    total: str
    estado: str = 'Válido'
    detalles: tuple[LineaVistaPreviaVenta, ...] = ()


@dataclass(frozen=True)
class ResultadoGuardadoVenta:
    id_importacion: int
    ventas: int
    lineas: int
    pendientes: int
    estado: str = 'completada'


@dataclass(frozen=True)
class VentaImportacionHistorial:
    id_importacion: int
    fecha_importacion: datetime
    archivo: str
    comprobantes: int
    lineas: int
    unidades: int
    total: Decimal
    responsable: str
    estado: str
    observacion: str = ''


@dataclass(frozen=True)
class LineaHistorialVenta:
    ticket: str
    fecha: date
    hora: time
    caja: str
    cajero: str
    metodo_pago: str
    numero_linea: int
    codigo: str
    producto: str
    categoria: str
    cantidad: int
    precio_unitario: Decimal
    descuento: Decimal
    total: Decimal


@dataclass(frozen=True)
class ImportacionVentaDetalle:
    id_importacion: int
    fecha_importacion: datetime
    archivo: str
    comprobantes: int
    lineas: int
    unidades: int
    total: Decimal
    responsable: str
    estado: str
    observacion: str = ''
    detalle: tuple[LineaHistorialVenta, ...] = ()
