import os
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtCore import QDate, QObject, Qt, Signal
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QTableWidget

from controllers.ingresos_inventario_controller import IngresosInventarioController
from models.importacion_inventario import (
    IngresoDetalleGuardado,
    IngresoGuardado,
    IngresoHistorial,
)
from models.sesion_usuario import SesionUsuario
from views import historial_ingresos_view as modulo_historial
from views.historial_ingresos_view import (
    DETALLE_COLUMNS,
    HISTORIAL_COLUMNS,
    HistorialIngresosView,
    IngresoHistorialDialog,
    IngresoObservacionDialog,
    confirmar_borrado_ingreso,
)
from views.core_inventory_views import ImportDataView
from views.inventario_section_view import InventarioSectionView


_APP = None


@pytest.fixture(scope='session')
def aplicacion():
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


class ServicioHistorialFake:
    def __init__(self, ingresos=(), detalle=None):
        self.ingresos = list(ingresos)
        self.detalle = detalle
        self.filtros = []
        self.detalle_id = None
        self.ediciones = []
        self.eliminaciones = []

    def listar_ingresos(self, busqueda='', proveedor='', responsable='', fecha=''):
        self.filtros.append({
            'busqueda': busqueda,
            'proveedor': proveedor,
            'responsable': responsable,
            'fecha': fecha,
        })
        return self.ingresos

    def obtener_ingreso(self, id_ingreso):
        self.detalle_id = id_ingreso
        return self.detalle

    def editar_observacion(self, id_ingreso, observacion, id_usuario=None):
        self.ediciones.append((id_ingreso, observacion, id_usuario))
        return 1

    def eliminar_ingreso(self, id_ingreso, id_usuario=None):
        self.eliminaciones.append((id_ingreso, id_usuario))
        return 1


class DialogoFake:
    def __init__(self, ingreso, parent=None):
        self.ingreso = ingreso
        self.ejecutado = False

    def exec(self):
        self.ejecutado = True
        return 0


class DialogoObservacionFake(QObject):
    guardada = Signal(str)

    def __init__(self, ingreso, parent=None):
        super().__init__()
        self.ingreso = ingreso
        self.observacion = getattr(ingreso, 'observacion', '')
        self.ejecutado = False

    def exec(self):
        self.ejecutado = True
        self.guardada.emit('Revisado')
        return 0


def _ingreso(identificador, proveedor, archivo, costo):
    return IngresoHistorial(
        id_ingreso=identificador,
        creado_en=datetime(2026, 11, 22, 10, 30),
        proveedor=proveedor,
        archivo=archivo,
        productos=2,
        unidades=62,
        costo_total=Decimal(costo),
        estado='completada',
        responsable='admin',
        observacion='Revisado',
    )


def _detalle():
    filas = (
        IngresoDetalleGuardado(
            numero_fila=2,
            codigo='ZEY-L001',
            producto='Lejía tradicional 1 L',
            categoria='Limpieza',
            cantidad=37,
            stock_minimo=5,
            precio_compra=Decimal('5.20'),
            precio_venta=Decimal('8.00'),
            unidad_medida='botella',
            fecha_ingreso=date(2026, 11, 15),
            marca='ZEYVER',
            presentacion='Botella 1 L',
        ),
        IngresoDetalleGuardado(
            numero_fila=3,
            codigo='ZEY-D001',
            producto='Detergente en polvo 1 kg',
            categoria='Limpieza',
            cantidad=25,
            stock_minimo=4,
            precio_compra=Decimal('12.50'),
            precio_venta=Decimal('18.00'),
            unidad_medida='bolsa',
            fecha_ingreso=date(2026, 11, 15),
            marca='ZEYVER',
            presentacion='Bolsa 1 kg',
        ),
    )
    return IngresoGuardado(
        id_ingreso=1,
        id_importacion=99,
        proveedor='LimpiaSur',
        archivo='limpieza.xlsx',
        fecha_ingreso=date(2026, 11, 15),
        numero_productos=2,
        total_unidades=62,
        creado_en=datetime(2026, 11, 22, 10, 30),
        filas=filas,
        estado='completada',
        responsable='admin',
        costo_total=Decimal('504.90'),
        observacion='Revisado',
    )


def _encabezados(tabla):
    return tuple(
        tabla.horizontalHeaderItem(indice).text()
        for indice in range(tabla.columnCount())
    )


def test_historial_muestra_columnas_y_datos_desde_postgres(aplicacion):
    servicio = ServicioHistorialFake(ingresos=[
        _ingreso(2, 'DulceSur', 'dulces.xlsx', '312.50'),
        _ingreso(1, 'LimpiaSur', 'limpieza.xlsx', '512.40'),
    ])
    vista = HistorialIngresosView(IngresosInventarioController(servicio))

    vista.recargar()

    assert _encabezados(vista.tabla) == HISTORIAL_COLUMNS
    assert vista.tabla.rowCount() == 2
    assert vista.tabla.item(0, 0).text() == '#2'
    assert vista.tabla.item(0, 2).text() == 'DulceSur'
    assert vista.tabla.item(0, 6).text() == 'S/ 312.50'
    assert vista.tabla.item(0, 7).text() == 'admin'
    assert servicio.filtros[-1] == {
        'busqueda': '',
        'proveedor': '',
        'responsable': '',
        'fecha': '',
    }


def test_filtros_de_historial_actualizan_la_consulta(aplicacion):
    servicio = ServicioHistorialFake(ingresos=[
        _ingreso(1, 'LimpiaSur', 'limpieza.xlsx', '512.40'),
        _ingreso(2, 'DulceSur', 'dulces.xlsx', '312.50'),
    ])
    vista = HistorialIngresosView(IngresosInventarioController(servicio))
    vista.recargar()

    vista.proveedor.setCurrentText('DulceSur')
    vista.busqueda.setText('dulces')
    vista.fecha.setDate(QDate(2026, 11, 22))
    vista.responsable.setCurrentText('Todos los responsables')

    assert servicio.filtros[-1] == {
        'busqueda': 'dulces',
        'proveedor': 'DulceSur',
        'responsable': '',
        'fecha': '2026-11-22',
    }


def test_ver_detalle_consulta_solo_el_ingreso_elegido(aplicacion, monkeypatch):
    servicio = ServicioHistorialFake(
        ingresos=[
            _ingreso(1, 'LimpiaSur', 'limpieza.xlsx', '512.40'),
            _ingreso(2, 'DulceSur', 'dulces.xlsx', '312.50'),
        ],
        detalle=_detalle(),
    )
    dialogos = []

    def fabricar_dialogo(ingreso, parent=None):
        dialogo = DialogoFake(ingreso, parent)
        dialogos.append(dialogo)
        return dialogo

    monkeypatch.setattr(modulo_historial, 'IngresoHistorialDialog', fabricar_dialogo)
    vista = HistorialIngresosView(IngresosInventarioController(servicio))
    vista.recargar()

    boton = vista.tabla.cellWidget(1, 8).findChild(QPushButton)
    boton.click()

    assert servicio.detalle_id == 2
    assert len(dialogos) == 1
    assert dialogos[0].ingreso.id_ingreso == 1
    assert dialogos[0].ejecutado


def test_editar_observacion_usa_dialogo_y_id_del_responsable(aplicacion, monkeypatch):
    sesion = SesionUsuario(5, 'Usuario Prueba', 'administrador')
    detalle = replace(_detalle(), id_ingreso=2)
    servicio = ServicioHistorialFake(
        ingresos=[
            _ingreso(1, 'LimpiaSur', 'limpieza.xlsx', '512.40'),
            _ingreso(2, 'DulceSur', 'dulces.xlsx', '312.50'),
        ],
        detalle=detalle,
    )
    dialogos = []

    def fabricar_dialogo(ingreso, parent=None):
        dialogo = DialogoObservacionFake(ingreso, parent)
        dialogos.append(dialogo)
        return dialogo

    monkeypatch.setattr(
        modulo_historial, 'IngresoObservacionDialog', fabricar_dialogo
    )
    vista = HistorialIngresosView(
        IngresosInventarioController(servicio), sesion=sesion
    )
    vista.recargar()

    botones = vista.tabla.cellWidget(1, 8).findChildren(QPushButton)
    assert [boton.objectName() for boton in botones] == [
        'historyMostrarButton',
        'historyEditarButton',
        'historyBorrarButton',
    ]
    botones[1].click()

    assert servicio.detalle_id == 2
    assert servicio.ediciones == [(2, 'Revisado', 5)]
    assert dialogos[0].ingreso.id_ingreso == 2
    assert dialogos[0].observacion == 'Revisado'
    assert dialogos[0].ejecutado


def test_borrar_ingreso_confirma_y_envia_id_del_responsable(aplicacion, monkeypatch):
    sesion = SesionUsuario(5, 'Usuario Prueba', 'administrador')
    servicio = ServicioHistorialFake(ingresos=[
        _ingreso(1, 'LimpiaSur', 'limpieza.xlsx', '512.40'),
        _ingreso(2, 'DulceSur', 'dulces.xlsx', '312.50'),
    ])
    confirmaciones = []

    def confirmar(nombre, parent=None):
        confirmaciones.append(nombre)
        return True

    monkeypatch.setattr(modulo_historial, 'confirmar_borrado_ingreso', confirmar)
    vista = HistorialIngresosView(
        IngresosInventarioController(servicio), sesion=sesion
    )
    vista.recargar()

    botones = vista.tabla.cellWidget(1, 8).findChildren(QPushButton)
    botones[2].click()

    assert confirmaciones == ['ingreso N.º 2']
    assert servicio.eliminaciones == [(2, 5)]


def test_dialogo_de_detalle_muestra_productos_precios_y_subtotales(aplicacion):
    dialogo = IngresoHistorialDialog(_detalle())
    tablas = dialogo.findChildren(QTableWidget)

    assert len(tablas) == 1
    assert _encabezados(tablas[0]) == DETALLE_COLUMNS
    assert tablas[0].rowCount() == 2
    assert tablas[0].item(0, 2).text() == 'Lejía tradicional 1 L'
    assert tablas[0].item(0, 3).text() == 'ZEYVER'
    assert tablas[0].item(0, 5).text() == 'Botella 1 L'
    assert tablas[0].item(0, 9).text() == 'S/ 192.40'
    assert tablas[0].item(1, 9).text() == 'S/ 312.50'
    titulos = [
        etiqueta.text() for etiqueta in dialogo.findChildren(QLabel)
        if etiqueta.objectName() == 'detalleTitulo'
    ]
    assert titulos == ['Ingreso N.º 001 — LimpiaSur']
    subtitulos = [
        etiqueta.text() for etiqueta in dialogo.findChildren(QLabel)
        if etiqueta.objectName() == 'detalleSubtitulo'
    ]
    assert subtitulos[-1] == 'Observación: Revisado'


def test_dialogo_de_edicion_muestra_detalle_bloqueado_y_solo_observacion(aplicacion):
    dialogo = IngresoObservacionDialog(_detalle())
    tablas = dialogo.findChildren(QTableWidget)

    assert len(tablas) == 1
    assert _encabezados(tablas[0]) == DETALLE_COLUMNS
    assert tablas[0].rowCount() == 2
    assert tablas[0].item(0, 2).text() == 'Lejía tradicional 1 L'
    assert tablas[0].item(0, 3).text() == 'ZEYVER'
    assert tablas[0].item(0, 9).text() == 'S/ 192.40'
    assert tablas[0].editTriggers() == modulo_historial.QAbstractItemView.NoEditTriggers
    assert 'QDialog#IngresoObservacionDialog' in dialogo.styleSheet()
    assert '#ffffff' in dialogo.styleSheet()

    etiquetas = [etiqueta.text() for etiqueta in dialogo.findChildren(QLabel)]
    assert 'Ingreso N.º 001 — LimpiaSur' in etiquetas
    assert any('limpieza.xlsx' in texto for texto in etiquetas)
    assert any('Responsable: admin' in texto for texto in etiquetas)
    assert any('Solo lectura' in texto for texto in etiquetas)
    assert dialogo.texto.toPlainText() == 'Revisado'
    assert not dialogo.texto.isReadOnly()


def test_inventario_tiene_dos_segmentos_y_recarga_tras_guardar(aplicacion):
    servicio = ServicioHistorialFake(ingresos=[
        _ingreso(1, 'LimpiaSur', 'limpieza.xlsx', '512.40'),
    ])
    sesion = SesionUsuario(1, 'Usuario Prueba', 'administrador')
    seccion = InventarioSectionView(None, sesion=sesion, servicio=servicio)

    assert seccion.historial.sesion is sesion
    assert seccion.registro_button.text() == 'Registrar ingreso'
    assert seccion.historial_button.text() == 'Historial'
    assert seccion.paginas.currentIndex() == 0
    assert not servicio.filtros

    seccion.historial_button.click()

    assert seccion.paginas.currentIndex() == 1
    assert len(servicio.filtros) == 1

    seccion.registro.ingreso_guardado.emit(123)

    assert len(servicio.filtros) == 2


def test_importar_datos_permite_scroll_vertical(aplicacion):
    with patch('views.import_suppliers_view.ProveedoresImportController'), \
            patch('views.import_suppliers_view.ComparacionesController'):
        vista = ImportDataView(SesionUsuario(1, 'Usuario Prueba', 'administrador'))

    assert vista.scroll.verticalScrollBarPolicy() == Qt.ScrollBarAsNeeded
