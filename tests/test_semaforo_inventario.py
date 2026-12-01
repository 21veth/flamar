"""Semáforo y cabecera de inventario para los cinco roles, sin PostgreSQL."""

import os
from dataclasses import replace
from decimal import Decimal
from unittest.mock import MagicMock

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtWidgets import QApplication, QFrame, QLabel

from config.roles import ROLES
from models.producto_stock import ProductoStock
from models.sesion_usuario import SesionUsuario
from views.app_theme import APP_PALETTE, apply_theme, zeyver_color
from views.core_inventory_views import DashboardView, ProductsView, SEMAFORO_STOCK


@pytest.fixture(autouse=True)
def sin_postgres(monkeypatch):
    def prohibido(*args, **kwargs):
        raise AssertionError('Estas pruebas no pueden conectarse a PostgreSQL')
    monkeypatch.setattr('psycopg.connect', prohibido)


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def producto(stock, minimo=10, codigo='P001'):
    return ProductoStock(1, codigo, f'Producto {codigo}', 'General', minimo,
                          Decimal('10'), stock, 0)


@pytest.mark.parametrize('minimo,stock,estado', (
    (10, -1, 'Crítico'), (10, 0, 'Crítico'), (10, 9, 'Crítico'),
    (10, 10, 'Crítico'), (10, 11, 'Bajo'), (10, 12, 'Bajo'),
    (10, 25, 'Bajo'), (10, 26, 'Óptimo'),
    (5, 5, 'Crítico'), (5, 6, 'Bajo'), (5, 10, 'Bajo'), (5, 12, 'Bajo'), (5, 13, 'Óptimo'),
    (100, 100, 'Crítico'), (100, 101, 'Bajo'), (100, 250, 'Bajo'), (100, 251, 'Óptimo'),
    (11, 27, 'Bajo'), (11, 28, 'Óptimo'),
    (0, 0, 'Crítico'), (0, 1, 'Bajo'), (0, 2, 'Bajo'), (0, 3, 'Óptimo'),
    (1, 3, 'Bajo'), (1, 4, 'Óptimo'),
))
def test_umbrales_preventivos_y_criticos(minimo, stock, estado):
    p = producto(stock, minimo)
    assert p.estado == estado
    assert bool(p.alerta) == (estado != 'Óptimo')
    if estado == 'Bajo':
        assert 'Próximo al mínimo' in p.alerta
        assert str(stock - minimo) in p.alerta


@pytest.mark.parametrize('rol', ROLES)
def test_semaforo_y_fecha_eliminada_para_todos_los_roles(app, rol):
    servicio = MagicMock()
    productos = (producto(5, minimo=5), producto(10, minimo=5, codigo='P002'),
                 producto(13, minimo=5, codigo='P003'))
    servicio.listar_existencias.return_value = productos
    sesion = SesionUsuario(7, 'Persona', rol)
    vista = ProductsView(sesion, servicio=servicio)
    dashboard = DashboardView(sesion)
    vista.stock_actualizado.connect(dashboard.actualizar_inventario)
    try:
        apply_theme(vista)
        assert vista.findChild(QFrame, 'dateFrame') is None
        assert vista.findChild(QLabel, 'dateText') is None
        assert dashboard.findChild(QFrame, 'dateFrame') is not None
        assert vista.findChild(QLabel, 'accountName').text() == sesion.usuario
        assert vista.recargar()
        for fila, p in enumerate(productos):
            texto, fondo, punto = SEMAFORO_STOCK[p.estado]
            celda = vista.tabla.item(fila, 8)
            assert celda.text() == p.estado
            assert celda.foreground().color().name() == texto
            assert celda.background().color().name() == fondo
            assert not celda.icon().isNull()
            assert celda.icon().pixmap(14, 14).toImage().pixelColor(7, 7).name() == punto
            assert vista.tabla.item(fila, 0).background().color().name() == fondo
            assert vista.tabla.item(fila, 3).foreground().color().name() == texto
            assert vista.movimientos.item(fila, 3).background().color().name() == fondo
        assert vista.indicadores[1].text() == dashboard.stock_critico.text() == '1'
        assert vista.alertas.rowCount() == dashboard.stock_alert_table.rowCount() == 2
        assert vista.alertas.item(1, 2).background().color().name() == APP_PALETTE['stock_warning_bg']
        assert dashboard.stock_alert_table.item(1, 2).text() == 'Bajo'
        assert dashboard.stock_alert_table.item(1, 3).text() == 'Planificar reposición'
        vista.estado.setCurrentText('Bajo')
        assert vista.tabla.rowCount() == 1
        assert vista.tabla.item(0, 0).text() == 'P002'
        assert vista.tabla.item(0, 8).background().color().name() == APP_PALETTE['stock_warning_bg']
        vista.recargar()
        assert vista.findChild(QFrame, 'dateFrame') is None
        vista._limpiar()
        vista.resize(1280, 945)
        vista.show()
        app.processEvents()
        assert not vista.grab().isNull()
    finally:
        vista.close()
        dashboard.close()
        vista.deleteLater()
        dashboard.deleteLater()


def test_venta_cambia_verde_a_amarillo_y_rojo_sin_modificar_cantidades(app):
    servicio = MagicMock()
    p = producto(13, minimo=5)
    vista = ProductsView(SesionUsuario(7, 'Caja', 'caja'), servicio=servicio)
    try:
        for vendidas, estado in ((0, 'Óptimo'), (1, 'Bajo'), (3, 'Bajo'), (8, 'Crítico')):
            servicio.listar_existencias.return_value = (replace(p, vendidas=vendidas),)
            vista.recargar()
            assert vista.tabla.item(0, 3).text() == str(13 - vendidas)
            assert vista.tabla.item(0, 8).text() == estado
    finally:
        vista.close()
        vista.deleteLater()


def test_amarillo_se_conserva_al_aplicar_tema_zeyver():
    assert zeyver_color(APP_PALETTE['stock_warning']) == APP_PALETTE['stock_warning']
    assert zeyver_color(APP_PALETTE['stock_warning_bg']) == APP_PALETTE['stock_warning_bg']
    assert SEMAFORO_STOCK['Bajo'][2] == APP_PALETTE['yellow']
