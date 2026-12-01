"""Historiales de consulta claros para cada rol, sin acceso a PostgreSQL."""

import os
from datetime import datetime
from unittest.mock import MagicMock, patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from models.sesion_usuario import SesionUsuario
from views.app_shell import ResponsivePageView
from views.app_theme import APP_PALETTE, apply_theme
from views.core_inventory_views import ImportDataView
from views.import_history_view import ImportHistoryView
from views.inventario_section_view import InventarioSectionView


@pytest.fixture(autouse=True)
def sin_postgres(monkeypatch):
    def prohibido(*args, **kwargs):
        raise AssertionError('Estas pruebas no pueden conectarse a PostgreSQL')
    monkeypatch.setattr('psycopg.connect', prohibido)


@pytest.fixture
def app():
    instancia = QApplication.instance() or QApplication([])
    original = QPalette(instancia.palette())
    yield instancia
    instancia.setPalette(original)


def paleta_sistema(app, oscuro):
    palette = QPalette(app.palette())
    for grupo in (QPalette.Active, QPalette.Inactive, QPalette.Disabled):
        for rol in (QPalette.Base, QPalette.Window, QPalette.Button):
            palette.setColor(grupo, rol, QColor('#202225' if oscuro else '#ffffff'))
        for rol in (QPalette.Text, QPalette.WindowText, QPalette.ButtonText):
            palette.setColor(grupo, rol, QColor('#ffffff' if oscuro else '#24272b'))
    app.setPalette(palette)


def fila_historial():
    return (42, 'ventas_turno.xlsx', datetime(2026, 12, 1, 9, 30), 15, 14, 1, 'completada', 'Caja 1')


def comprobar_tabla_clara(tabla):
    for grupo in (QPalette.Active, QPalette.Inactive):
        assert tabla.palette().color(grupo, QPalette.Base).name() == '#ffffff'
        assert tabla.palette().color(grupo, QPalette.Text).name() not in ('#ffffff', '#202225')
    imagen = tabla.viewport().grab().toImage()
    assert not imagen.isNull()
    assert imagen.pixelColor(imagen.width() // 2, imagen.height() - 10).name() == '#ffffff'


@pytest.mark.parametrize('oscuro', (False, True))
@pytest.mark.parametrize('rol,tipo', (
    ('logistica', 'ventas'), ('logistica', 'inventario'),
    ('gerente_comercial', 'ventas'), ('gerente_comercial', 'inventario'),
    ('gerente_comercial', 'proveedores'),
))
def test_historial_independiente_no_hereda_fondo_oscuro_y_conserva_consulta(app, oscuro, rol, tipo):
    paleta_sistema(app, oscuro)
    servicio = MagicMock()
    servicio.listar.return_value = [fila_historial()]
    with patch('views.import_history_view.HistorialImportacionesService', return_value=servicio):
        vista = ImportHistoryView(SesionUsuario(7, 'Persona', rol), tipo)
    vista.resize(1200, 700)
    vista.show()
    app.processEvents()
    try:
        servicio.listar.assert_not_called()
        comprobar_tabla_clara(vista.tabla)
        assert vista.tarjeta.palette().color(QPalette.Window).name() == '#ffffff'
        assert vista.findChild(QLabel, 'sectionTitle').palette().color(QPalette.WindowText).name() == '#30353b'
        assert vista.estado.palette().color(QPalette.WindowText).name() == APP_PALETTE['muted']
        assert vista.actualizar.palette().color(QPalette.Button).name() == APP_PALETTE['accent']
        assert [b.text() for b in vista.findChildren(QPushButton)] == ['Actualizar']
        vista.actualizar.click()
        app.processEvents()
        servicio.listar.assert_called_once_with(tipo)
        assert vista.tabla.columnCount() == 8
        assert vista.tabla.rowCount() == 1
        assert vista.tabla.item(0, 1).text() == 'ventas_turno.xlsx'
        assert vista.tabla.item(0, 2).text() == '01/12/2026 09:30'
        assert vista.tabla.item(0, 7).text() == 'Caja 1'
        assert vista.contador.text() == '1 importación(es)'
        comprobar_tabla_clara(vista.tabla)
        servicio.reset_mock()
        servicio.listar.return_value = []
        vista.cargar()
        assert vista.tabla.rowCount() == 0
        assert 'No hay importaciones' in vista.estado.text()
        assert vista.contador.text() == '0 importación(es)'
    finally:
        vista.close()
        vista.deleteLater()


@pytest.mark.parametrize('rol', ('logistica', 'gerente_comercial'))
@pytest.mark.parametrize('oscuro', (False, True))
def test_las_tres_pestanas_en_vista_por_rol_se_renderizan_claras(app, rol, oscuro):
    paleta_sistema(app, oscuro)
    with patch('views.import_suppliers_view.ProveedoresImportController'), \
            patch('views.import_suppliers_view.ComparacionesController'), \
            patch('views.import_history_view.HistorialImportacionesService') as servicio:
        pagina = ImportDataView(SesionUsuario(7, 'Persona', rol))
    apply_theme(pagina)
    wrapper = ResponsivePageView(pagina)
    wrapper.resize(1280, 945)
    wrapper.show()
    app.processEvents()
    try:
        for i, tab in enumerate(pagina.tabs):
            pagina._select_type(i)
            app.processEvents()
            if isinstance(tab, ImportHistoryView):
                comprobar_tabla_clara(tab.tabla)
                assert tab.findChild(QLabel, 'sectionTitle').palette().color(QPalette.WindowText).name() == '#30353b'
            elif isinstance(tab, InventarioSectionView):
                comprobar_tabla_clara(tab.historial.tabla)
                assert tab.registro is None
                assert tab.registro_button.isHidden()
            assert not wrapper.grab().isNull()
        servicio.return_value.listar.assert_not_called()
        assert not pagina.sesion.puede('importar.ventas', 'gestionar')
        assert not pagina.sesion.puede('importar.inventario', 'gestionar')
    finally:
        wrapper.close()
        wrapper.deleteLater()


def test_error_al_consultar_se_sigue_mostrando_y_no_altera_filas(app):
    servicio = MagicMock()
    servicio.listar.side_effect = ValueError('No se pudo consultar el historial.')
    with patch('views.import_history_view.HistorialImportacionesService', return_value=servicio):
        vista = ImportHistoryView(SesionUsuario(7, 'Persona', 'logistica'), 'ventas')
    try:
        vista.cargar()
        assert vista.estado.text() == 'No se pudo consultar el historial.'
        assert vista.tabla.rowCount() == 0
    finally:
        vista.close()
        vista.deleteLater()


def test_permiso_de_consulta_sigue_siendo_obligatorio(app):
    with patch('views.import_history_view.HistorialImportacionesService') as servicio:
        with pytest.raises(PermissionError):
            ImportHistoryView(SesionUsuario(7, 'Caja', 'caja'), 'inventario')
        servicio.assert_not_called()
