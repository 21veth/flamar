"""Regresiones de la integración: servicios falsos, sin PostgreSQL."""

import os
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtWidgets import QApplication

from config.roles import ROLES, permite
from controllers.ingresos_inventario_controller import IngresosInventarioController
from models.importacion_inventario import IngresoHistorial
from models.sesion_usuario import SesionUsuario
from services.acceso_service import OPERACIONES_INVENTARIO, ServicioAutorizado
from views.app_shell import AppShell
from views.core_inventory_views import ImportDataView
from views.historial_ingresos_view import HistorialIngresosView
from views.import_inventory_view import InventoryImportTab
from views.inventario_section_view import InventarioSectionView


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def servicio():
    servicio = MagicMock()
    servicio.listar_ingresos.return_value = []
    return servicio


@pytest.mark.parametrize('rol', ROLES)
def test_listado_y_detalle_respetan_matriz_en_fachada(rol, servicio):
    sesion = SesionUsuario(7, 'persona', rol)
    autorizado = ServicioAutorizado(servicio, sesion, 'importar.inventario', OPERACIONES_INVENTARIO)
    for metodo, argumentos in (('listar_ingresos', ()), ('obtener_ingreso', (42,))):
        if permite(rol, 'importar.inventario'):
            getattr(autorizado, metodo)(*argumentos)
            getattr(servicio, metodo).assert_called_once_with(*argumentos)
        else:
            with pytest.raises(PermissionError):
                getattr(autorizado, metodo)(*argumentos)
            getattr(servicio, metodo).assert_not_called()
    if not permite(rol, 'importar.inventario', 'gestionar'):
        for metodo in ('validar', 'confirmar', 'confirmar_y_guardar'):
            with pytest.raises(PermissionError):
                getattr(autorizado, metodo)('datos')
            getattr(servicio, metodo).assert_not_called()


@pytest.mark.parametrize('rol', ('administrador', 'gerente_comercial', 'logistica', 'almacen'))
def test_seccion_conserva_historial_y_solo_crea_registro_para_gestores(app, servicio, rol):
    sesion = SesionUsuario(7, 'persona', rol)
    vista = InventarioSectionView(sesion=sesion, servicio=servicio)
    try:
        gestionar = permite(rol, 'importar.inventario', 'gestionar')
        assert isinstance(vista.historial, HistorialIngresosView)
        assert (vista.registro is not None) == gestionar
        assert vista.registro_button.isHidden() == (not gestionar)
        assert vista.registro_button.isEnabled() == gestionar
        assert vista.paginas.currentIndex() == (0 if gestionar else 1)
        servicio.listar_ingresos.assert_not_called()
        vista._ir_historial()
        servicio.listar_ingresos.assert_called_once_with('', '', 'completada', '')
        if not gestionar:
            with pytest.raises(PermissionError):
                vista._set_segmento(0)
            with pytest.raises(PermissionError):
                vista.servicio.validar('archivo.xlsx')
            servicio.validar.assert_not_called()
        else:
            assert isinstance(vista.registro, InventoryImportTab)
            guardados = []
            vista.ingreso_guardado.connect(guardados.append)
            vista.registro.ingreso_guardado.emit(42)
            assert guardados == [42]
            assert servicio.listar_ingresos.call_count == 2
    finally:
        vista.close()
        vista.deleteLater()


@pytest.mark.parametrize('rol', ('caja', 'trabajador', 'invitado'))
def test_construccion_directa_rechaza_historial_y_seccion(app, servicio, rol):
    sesion = SesionUsuario(7, 'persona', rol)
    with pytest.raises(PermissionError):
        InventarioSectionView(sesion=sesion, servicio=servicio)
    with pytest.raises(PermissionError):
        HistorialIngresosView(sesion=sesion)
    with pytest.raises(PermissionError):
        IngresosInventarioController(servicio, sesion=sesion)
    servicio.listar_ingresos.assert_not_called()


def test_controlador_revalida_permiso_antes_de_consultar(servicio):
    sesion = SesionUsuario(7, 'persona', 'logistica')
    controlador = IngresosInventarioController(servicio, sesion=sesion)
    assert controlador.listar(busqueda='archivo', proveedor='Proveedor')
    assert controlador.obtener_detalle(42)
    servicio.reset_mock()
    sesion.rol = 'caja'
    fallos = []
    controlador.fallo.connect(fallos.append)
    assert not controlador.listar()
    assert not controlador.obtener_detalle(42)
    assert len(fallos) == 2
    servicio.listar_ingresos.assert_not_called()
    servicio.obtener_ingreso.assert_not_called()


def test_historial_conserva_filtros_columnas_y_dialogo_solo_consulta(app, servicio):
    sesion = SesionUsuario(7, 'persona', 'gerente_comercial')
    servicio.listar_ingresos.return_value = [IngresoHistorial(
        id_ingreso=42, creado_en=datetime(2026, 11, 22), proveedor='Proveedor',
        archivo='ingreso.xlsx', productos=2, unidades=10,
        costo_total=Decimal('50.00'), estado='completada', responsable='almacen',
    )]
    servicio.obtener_ingreso.return_value = SimpleNamespace(id_ingreso=42)
    controlador = IngresosInventarioController(servicio, sesion=sesion)
    vista = HistorialIngresosView(controlador)
    try:
        vista.recargar()
        assert vista.tabla.rowCount() == 1
        assert vista.tabla.item(0, 0).text() == '#42'
        assert vista.tabla.item(0, 6).text() == 'S/ 50.00'
        vista.busqueda.setText('ingreso')
        servicio.listar_ingresos.assert_called_with('ingreso', '', 'completada', '')
        with patch('views.historial_ingresos_view.IngresoHistorialDialog') as dialogo:
            vista._ver(0)
        servicio.obtener_ingreso.assert_called_once_with(42)
        dialogo.return_value.exec.assert_called_once_with()
        servicio.confirmar_y_guardar.assert_not_called()
        servicio.reset_mock()
        sesion.rol = 'caja'
        with pytest.raises(PermissionError):
            vista.recargar()
        with pytest.raises(PermissionError):
            vista._ver(0)
        servicio.listar_ingresos.assert_not_called()
        servicio.obtener_ingreso.assert_not_called()
    finally:
        vista.close()
        vista.deleteLater()


@pytest.mark.parametrize('rol', ('administrador', 'almacen'))
def test_importacion_con_sesion_conserva_guardado_y_responsable(app, servicio, rol):
    sesion = SesionUsuario(7, 'persona', rol)
    servicio.confirmar_y_guardar.return_value = SimpleNamespace(
        id_ingreso=42, proveedor='Proveedor', archivo='ingreso.xlsx',
        fecha_ingreso=None, productos=2, unidades=10, incidencias=0, estado='Completado',
    )
    vista = InventoryImportTab(sesion=sesion, servicio=servicio)
    try:
        vista.reporte = SimpleNamespace(es_valido=True, filas_validas=[object()])
        reporte = vista.reporte
        guardados = []
        vista.ingreso_guardado.connect(guardados.append)
        vista._confirmar()
        servicio.confirmar_y_guardar.assert_called_once_with(reporte, 7)
        assert guardados == [42]
        assert not vista.result_page.isHidden()
        assert 'N.º 42' in vista.result_detail.text()
    finally:
        vista.close()
        vista.deleteLater()


@pytest.mark.parametrize('rol', ROLES)
def test_shell_conserva_ruta_importar_y_filtra_modulos(rol):
    # La política del shell se comprueba sin crear controladores ni abrir conexiones.
    sesion = SesionUsuario(7, 'persona', rol)
    shell = SimpleNamespace(
        sesion=sesion, PAGE_ITEMS=AppShell.PAGE_ITEMS,
        INTELLIGENCE_ITEMS=AppShell.INTELLIGENCE_ITEMS,
        DECISION_ITEMS=AppShell.DECISION_ITEMS, ADMIN_ITEMS=AppShell.ADMIN_ITEMS,
    )
    items = AppShell._page_items(shell)
    assert next(item[3] for item in items if item[1] == 'importar') is ImportDataView
    todos = shell.PAGE_ITEMS + shell.INTELLIGENCE_ITEMS + shell.DECISION_ITEMS + shell.ADMIN_ITEMS
    assert {item[1] for item in items} == {item[1] for item in todos if sesion.puede(item[1])}
