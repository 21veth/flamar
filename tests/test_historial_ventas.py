import os
from datetime import date, datetime, time
from decimal import Decimal

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtWidgets import QApplication, QDialog, QPushButton

from controllers.ventas_historial_controller import VentasHistorialController
from models.importacion_venta import (
    ImportacionVentaDetalle,
    LineaHistorialVenta,
    VentaImportacionHistorial,
)
from models.sesion_usuario import SesionUsuario
from repositories.importacion_ventas_repository import ImportacionVentasRepository
from views import historial_ventas_view as modulo_historial
from views.historial_ventas_view import HistorialVentasView
from views.ventas_section_view import VentasSectionView


_APP = None


@pytest.fixture(scope='session')
def aplicacion():
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


def _venta(id_importacion=23):
    return VentaImportacionHistorial(
        id_importacion=id_importacion,
        fecha_importacion=datetime(2026, 11, 25, 14, 35),
        archivo='ventas_noviembre.xlsx',
        comprobantes=2,
        lineas=4,
        unidades=14,
        total=Decimal('145.00'),
        responsable='admin',
        estado='completada',
        observacion='Revisado',
    )


def _detalle():
    return ImportacionVentaDetalle(
        id_importacion=23,
        fecha_importacion=datetime(2026, 11, 25, 14, 35),
        archivo='ventas_noviembre.xlsx',
        comprobantes=1,
        lineas=1,
        unidades=2,
        total=Decimal('15.00'),
        responsable='admin',
        estado='completada',
        observacion='Revisado',
        detalle=(LineaHistorialVenta(
            ticket='V-001',
            fecha=date(2026, 11, 25),
            hora=time(14, 35),
            caja='Caja 01',
            cajero='Ana',
            metodo_pago='Efectivo',
            numero_linea=1,
            codigo='ZEY-L001',
            producto='Lejía',
            categoria='Limpieza',
            cantidad=2,
            precio_unitario=Decimal('7.50'),
            descuento=Decimal('0.00'),
            total=Decimal('15.00'),
        ),),
    )


class ServicioFake:
    def __init__(self):
        self.llamadas = []

    def listar_historial(self, id_usuario, busqueda='', responsable='', fecha=''):
        self.llamadas.append(('listar', id_usuario, busqueda, responsable, fecha))
        return [_venta()]

    def obtener_historial(self, id_importacion, id_usuario):
        self.llamadas.append(('detalle', id_importacion, id_usuario))
        return _detalle()

    def editar_observacion(self, id_importacion, observacion, id_usuario):
        self.llamadas.append(('editar', id_importacion, observacion, id_usuario))
        return 1

    def eliminar_importacion(self, id_importacion, id_usuario):
        self.llamadas.append(('eliminar', id_importacion, id_usuario))
        return 1

    def validar(self, *_):
        return None

    def confirmar_y_guardar(self, *_):
        return None


class SesionFake(SesionUsuario):
    def __init__(self):
        super().__init__(9, 'Caja', 'caja')


def test_historial_muestra_datos_prioritarios_y_filtros(aplicacion):
    servicio = ServicioFake()
    vista = HistorialVentasView(
        VentasHistorialController(servicio), sesion=SesionFake()
    )

    vista.recargar()

    assert vista.tabla.columnCount() == 9
    assert vista.tabla.item(0, 0).text() == '#23'
    assert vista.tabla.item(0, 2).text() == 'ventas_noviembre.xlsx'
    assert vista.tabla.item(0, 3).text() == '2'
    assert vista.tabla.item(0, 6).text() == 'S/ 145.00'
    assert servicio.llamadas == [('listar', 9, '', '', '')]

    vista.busqueda.setText('V-001')

    assert servicio.llamadas[-1] == ('listar', 9, 'V-001', '', '')


def test_acciones_historial_abren_detalle_editan_observacion_y_eliminan(
    aplicacion, monkeypatch
):
    servicio = ServicioFake()
    vista = HistorialVentasView(
        VentasHistorialController(servicio), sesion=SesionFake()
    )
    vista.recargar()

    dialogos = []

    class DetalleFake:
        def __init__(self, detalle, parent=None):
            dialogos.append(detalle)

        def exec(self):
            return QDialog.DialogCode.Accepted

    class EdicionFake:
        def __init__(self, venta, parent=None):
            self.observacion = 'Validado'

        def exec(self):
            return QDialog.DialogCode.Accepted

    monkeypatch.setattr(modulo_historial, 'DetalleImportacionVentaDialog', DetalleFake)
    monkeypatch.setattr(modulo_historial, 'EditarObservacionVentaDialog', EdicionFake)
    monkeypatch.setattr(
        modulo_historial, 'confirmar_borrado_ventas', lambda *_: True
    )

    botones = vista.tabla.cellWidget(0, 8).findChildren(QPushButton)
    botones[0].click()
    botones[1].click()
    botones[2].click()

    assert dialogos == [_detalle()]
    assert ('editar', 23, 'Validado', 9) in servicio.llamadas
    assert ('eliminar', 23, 9) in servicio.llamadas
    assert sum(llamada[0] == 'listar' for llamada in servicio.llamadas) == 3


def test_seccion_ventas_tiene_segmento_historial_y_actualiza_tras_guardar(aplicacion):
    servicio = ServicioFake()
    seccion = VentasSectionView(sesion=SesionFake(), servicio=servicio)

    assert seccion.importar_button.text() == 'Importar ventas'
    assert seccion.historial_button.text() == 'Historial'
    assert seccion.paginas.currentIndex() == 0

    seccion.historial_button.click()
    assert seccion.paginas.currentIndex() == 1
    assert servicio.llamadas[-1] == ('listar', 9, '', '', '')

    seccion.importar.importacion_guardada.emit(23)
    assert servicio.llamadas[-1] == ('listar', 9, '', '', '')


class CursorFake:
    def __init__(self, filas=()):
        self.filas = list(filas)
        self.consultas = []
        self.parametros = []
        self.rowcount = 1

    def execute(self, consulta, parametros=()):
        self.consultas.append(consulta)
        self.parametros.append(tuple(parametros))

    def fetchone(self):
        return self.filas.pop(0) if self.filas else None

    def fetchall(self):
        return list(self.filas)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class ConexionFake:
    def __init__(self, cursor):
        self.cursor_fake = cursor
        self.confirmada = False
        self.revertida = False

    def cursor(self):
        return self.cursor_fake

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def commit(self):
        self.confirmada = True

    def rollback(self):
        self.revertida = True


def test_repositorio_elimina_importacion_en_transaccion_y_conserva_cabecera():
    cursor = CursorFake(filas=[(23,)])
    conexion = ConexionFake(cursor)
    repositorio = ImportacionVentasRepository(
        conexion_factory=lambda: conexion
    )

    assert repositorio.eliminar_importacion(23, 9) == 1

    assert cursor.parametros[0] == (23, 9)
    assert 'FOR UPDATE' in cursor.consultas[0]
    assert 'DELETE FROM public.detalle_venta' in cursor.consultas[1]
    assert 'DELETE FROM public.ventas' in cursor.consultas[2]
    assert 'SET ventas_eliminada = TRUE' in cursor.consultas[3]
    assert conexion.confirmada
    assert not conexion.revertida


def test_repositorio_filtra_importaciones_eliminadas_al_comprobar_duplicados():
    cursor_hash = CursorFake(filas=[(1,)])
    conexion_hash = ConexionFake(cursor_hash)
    repo_hash = ImportacionVentasRepository(
        conexion_factory=lambda: conexion_hash
    )
    assert repo_hash.existe_hash('hash')
    assert 'COALESCE(ventas_eliminada, FALSE) = FALSE' in cursor_hash.consultas[0]

    cursor_tickets = CursorFake(filas=[('V-001',)])
    conexion_tickets = ConexionFake(cursor_tickets)
    repo_tickets = ImportacionVentasRepository(
        conexion_factory=lambda: conexion_tickets
    )
    assert repo_tickets.tickets_existentes(['V-001']) == {'V-001'}
    assert 'JOIN public.importaciones imp' in cursor_tickets.consultas[0]
    assert 'COALESCE(imp.ventas_eliminada, FALSE) = FALSE' in cursor_tickets.consultas[0]


def test_repositorio_lista_historial_solo_de_usuario_y_con_totales():
    fila = (
        23, datetime(2026, 11, 25, 14, 35), 'ventas.xlsx',
        2, 4, 14, Decimal('145.00'), 'admin', 'completada', 'Revisado',
    )
    cursor = CursorFake(filas=[fila])
    conexion = ConexionFake(cursor)
    repo = ImportacionVentasRepository(conexion_factory=lambda: conexion)

    historial = repo.listar_historial(9, 'V-001', '', '2026-11-25')

    assert len(historial) == 1
    assert historial[0].archivo == 'ventas.xlsx'
    assert historial[0].total == Decimal('145.00')
    assert historial[0].comprobantes == 2
    assert historial[0].observacion == 'Revisado'
    assert cursor.parametros[0] == (
        'completada', 'V-001', '%V-001%', '%V-001%', '%V-001%',
        '', '',
        '2026-11-25', '2026-11-25',
    )
    assert 'ventas_eliminada' in cursor.consultas[0]


def test_repositorio_detalle_y_edicion_de_observacion():
    cabecera = (
        23, datetime(2026, 11, 25, 14, 35), 'ventas.xlsx',
        1, 1, 2, Decimal('15.00'), 'admin', 'completada', 'Revisado',
    )
    linea = (
        'V-001', date(2026, 11, 25), time(14, 35), 'Caja 01', 'Ana',
        'Efectivo', 1, 'ZEY-L001', 'Lejía', 'Limpieza', 2,
        Decimal('7.50'), Decimal('0.00'), Decimal('15.00'),
    )
    cursor = CursorFake(filas=[cabecera, linea])
    conexion = ConexionFake(cursor)
    repo = ImportacionVentasRepository(conexion_factory=lambda: conexion)

    detalle = repo.obtener_historial(23, 9)

    assert detalle.id_importacion == 23
    assert detalle.archivo == 'ventas.xlsx'
    assert detalle.detalle[0].ticket == 'V-001'
    assert detalle.detalle[0].producto == 'Lejía'
    assert detalle.detalle[0].total == Decimal('15.00')
    assert all('imp.id_usuario = %s' in consulta for consulta in cursor.consultas)

    assert repo.actualizar_observacion(23, 'Validado', 9) == 1
    assert 'id_usuario = %s' in cursor.consultas[-1]
    assert cursor.parametros[-1] == ('Validado', 23, 9)
    assert conexion.confirmada
