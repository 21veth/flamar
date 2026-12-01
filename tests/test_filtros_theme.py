"""Desplegables ZEYVER legibles con tema claro/oscuro y sin PostgreSQL."""

import os
from unittest.mock import MagicMock

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QGraphicsScene, QGraphicsView,
    QListView, QStyledItemDelegate, QVBoxLayout, QWidget,
)

from config.roles import ROLES
from models.sesion_usuario import SesionUsuario
from views.app_theme import (
    APP_PALETTE, COMBO_POPUP_STYLESHEET, apply_theme, install_filter_theme,
)
from views.core_inventory_views import ProductsView


@pytest.fixture(autouse=True)
def sin_postgres(monkeypatch):
    def prohibido(*args, **kwargs):
        raise AssertionError('No se permite PostgreSQL en las pruebas de filtros')
    monkeypatch.setattr('psycopg.connect', prohibido)


@pytest.fixture
def app():
    aplicacion = QApplication.instance() or QApplication([])
    original = QPalette(aplicacion.palette())
    install_filter_theme(aplicacion)
    yield aplicacion
    aplicacion.setPalette(original)


def tema_sistema(app, oscuro):
    palette = QPalette(app.palette())
    for grupo in (QPalette.Active, QPalette.Inactive, QPalette.Disabled):
        for rol in (QPalette.Base, QPalette.Window, QPalette.Button):
            palette.setColor(grupo, rol, QColor('#202225' if oscuro else '#ffffff'))
        for rol in (QPalette.Text, QPalette.WindowText, QPalette.ButtonText):
            palette.setColor(grupo, rol, QColor('#ffffff' if oscuro else '#24272b'))
        palette.setColor(grupo, QPalette.Highlight, QColor('#454b53' if oscuro else '#dbe5f3'))
        palette.setColor(grupo, QPalette.HighlightedText, QColor('#ffffff' if oscuro else '#24272b'))
    app.setPalette(palette)


@pytest.mark.parametrize('oscuro', (False, True))
@pytest.mark.parametrize('vista_propia', (False, True))
def test_popup_claro_texto_oscuro_y_seleccion_visible(app, oscuro, vista_propia):
    tema_sistema(app, oscuro)
    ventana = QWidget()
    layout = QVBoxLayout(ventana)
    combo = QComboBox(objectName='supplierCombo' if vista_propia else '')
    if vista_propia:
        combo.setView(QListView())
    combo.addItems(('Todos', 'Con stock', 'Sin stock', 'Crítico', 'Bajo', 'Óptimo'))
    # Reproduce los estilos locales que dejaban el popup a merced de Windows.
    ventana.setStyleSheet('QComboBox { background: white; color: #24272b; } '
                          'QComboBox#supplierCombo QAbstractItemView { background: #202225; color: #202225; }')
    layout.addWidget(combo)
    ventana.resize(300, 90)
    ventana.show()
    app.processEvents()
    cambios = QSignalSpy(combo.currentIndexChanged)
    modelo = combo.model()
    try:
        combo.showPopup()
        app.processEvents()
        vista = combo.view()
        assert vista.styleSheet() == COMBO_POPUP_STYLESHEET
        for grupo in (QPalette.Active, QPalette.Inactive):
            assert vista.palette().color(grupo, QPalette.Base).name() == APP_PALETTE['surface']
            assert vista.palette().color(grupo, QPalette.Text).name() == APP_PALETTE['ink']
            assert vista.palette().color(grupo, QPalette.HighlightedText).name() == APP_PALETTE['ink']
        assert vista.palette().color(QPalette.Disabled, QPalette.Text).name() == APP_PALETTE['muted']
        assert vista.viewport().palette().color(QPalette.Base).name() == '#ffffff'
        assert combo.model() is modelo
        assert cambios.count() == 0
        # Comprobar el fondo realmente pintado, no solo la hoja de estilos.
        imagen = vista.viewport().grab().toImage()
        primera = vista.visualRect(modelo.index(0, 0))
        segunda = vista.visualRect(modelo.index(1, 0))
        x = min(imagen.width() - 5, segunda.right() - 5)
        assert imagen.pixelColor(x, segunda.center().y()).name() == '#ffffff'
        assert imagen.pixelColor(x, primera.center().y()).name() == '#ffdbc2'
        texto = segunda.adjusted(8, 3, -8, -3).intersected(imagen.rect())
        pixeles_legibles = sum(
            max(imagen.pixelColor(px, py).getRgb()[:3]) < 140
            for py in range(texto.top(), texto.bottom() + 1)
            for px in range(texto.left(), texto.right() + 1)
        )
        assert pixeles_legibles > 5, 'Las opciones sin seleccionar deben pintar texto oscuro legible.'
        QTest.keyClick(vista, Qt.Key_Down)
        QTest.keyClick(vista, Qt.Key_Enter)
        assert combo.currentIndex() == 1
        assert cambios.count() == 1
    finally:
        combo.hidePopup()
        ventana.close()
        ventana.deleteLater()


def test_instalacion_unica_y_dialogos_creados_despues(app):
    filtro = app._zeyver_filter_theme
    install_filter_theme(app)
    assert app._zeyver_filter_theme is filtro
    tema_sistema(app, True)
    dialogo = QDialog()
    layout = QVBoxLayout(dialogo)
    combo = QComboBox()
    combo.addItems(('Todas las categorías', 'Limpieza'))
    layout.addWidget(combo)
    dialogo.show()
    app.processEvents()
    try:
        # También cubre una vista reemplazada después de construir el control.
        combo.setView(QListView())
        combo.showPopup()
        app.processEvents()
        assert combo.view().styleSheet() == COMBO_POPUP_STYLESHEET
        assert combo.view().palette().color(QPalette.Text).name() == APP_PALETTE['ink']
    finally:
        combo.hidePopup()
        dialogo.close()
        dialogo.deleteLater()


def test_respeta_delegados_propios_y_elementos_deshabilitados(app):
    class DelegadoPropio(QStyledItemDelegate):
        pass

    combo = QComboBox()
    combo.addItems(('Disponible', 'No disponible'))
    combo.model().item(1).setEnabled(False)
    delegado = DelegadoPropio(combo)
    combo.setItemDelegate(delegado)
    apply_theme(combo)
    combo.show()
    app.processEvents()
    try:
        combo.showPopup()
        app.processEvents()
        assert combo.itemDelegate() is delegado
        assert not combo.model().item(1).isEnabled()
        assert combo.count() == 2
    finally:
        combo.hidePopup()
        combo.close()
        combo.deleteLater()


@pytest.mark.parametrize('rol', ROLES)
def test_filtros_de_inventario_por_rol_incrustados_en_el_shell(app, rol):
    tema_sistema(app, True)
    servicio = MagicMock()
    servicio.listar_existencias.return_value = ()
    page = ProductsView(SesionUsuario(7, 'Persona', rol), servicio=servicio)
    apply_theme(page)
    scene = QGraphicsScene()
    scene.addWidget(page)
    contenedor = QGraphicsView(scene)
    page.resize(1280, 945)
    contenedor.resize(1350, 1000)
    contenedor.show()
    app.processEvents()
    try:
        for combo in page.findChildren(QComboBox):
            if not combo.isVisible():
                continue
            combo.showPopup()
            app.processEvents()
            assert combo.view().styleSheet() == COMBO_POPUP_STYLESHEET
            assert combo.view().palette().color(QPalette.Base).name() == '#ffffff'
            assert combo.view().palette().color(QPalette.Text).name() == APP_PALETTE['ink']
            assert not combo.view().viewport().grab().isNull()
            combo.hidePopup()
        servicio.listar_existencias.assert_not_called()
    finally:
        contenedor.close()
        contenedor.deleteLater()
        scene.deleteLater()
