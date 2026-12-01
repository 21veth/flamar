"""Carga al entrar a la ruta/pestaña y responsables, sin PostgreSQL."""

import os
from datetime import datetime
from unittest.mock import MagicMock, patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtWidgets import QApplication

from models.sesion_usuario import SesionUsuario
from repositories.historial_importaciones_repository import HistorialImportacionesRepository
from views.app_shell import AppShell


@pytest.fixture(autouse=True)
def sin_postgres(monkeypatch):
    def prohibido(*args, **kwargs):
        raise AssertionError('Estas pruebas no pueden conectarse a PostgreSQL')
    monkeypatch.setattr('psycopg.connect', prohibido)


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def shell_consulta(app):
    creados = []

    def crear(rol):
        historial = MagicMock()
        historial.listar.return_value = [(
            42, 'ventas_turno.xlsx', datetime(2026, 12, 1, 9, 30),
            15, 15, 0, 'completada', 'angel',
        )]
        ingresos = MagicMock()
        ingresos.listar_ingresos.return_value = []
        items = tuple(i for i in AppShell.PAGE_ITEMS if i[1] in ('dashboard', 'importar'))
        with patch.object(AppShell, 'PAGE_ITEMS', items), \
                patch.object(AppShell, 'INTELLIGENCE_ITEMS', ()), \
                patch.object(AppShell, 'DECISION_ITEMS', ()), \
                patch.object(AppShell, 'ADMIN_ITEMS', ()), \
                patch('views.import_history_view.HistorialImportacionesService', return_value=historial), \
                patch('views.inventario_section_view.ImportacionIngresosService', return_value=ingresos), \
                patch('views.import_suppliers_view.ProveedoresImportController'), \
                patch('views.import_suppliers_view.ComparacionesController'):
            shell = AppShell(SesionUsuario(7, 'Persona', rol))
        creados.append(shell)
        return shell, historial, ingresos

    yield crear
    for shell in creados:
        shell.close()
        shell.deleteLater()


@pytest.mark.parametrize('rol', ('logistica', 'gerente_comercial'))
def test_abrir_importar_carga_solo_historial_visible_con_responsable(shell_consulta, rol):
    shell, servicio, ingresos = shell_consulta(rol)
    pagina = shell.page_views['importar'].page
    servicio.listar.assert_not_called()
    ingresos.listar_ingresos.assert_not_called()
    shell._show_page('importar')
    servicio.listar.assert_called_once_with('ventas')
    assert pagina.tabs[0].tabla.rowCount() == 1
    assert pagina.tabs[0].tabla.item(0, 7).text() == 'angel'
    assert pagina.tabs[0].actualizar.text() == 'Actualizar'
    ingresos.listar_ingresos.assert_not_called()
    assert not pagina.sesion.puede('importar.ventas', 'gestionar')
    assert not pagina.sesion.puede('importar.inventario', 'gestionar')


@pytest.mark.parametrize('rol', ('logistica', 'gerente_comercial'))
def test_seleccionar_inventario_carga_sin_otro_clic(shell_consulta, rol):
    shell, servicio, ingresos = shell_consulta(rol)
    shell._show_page('importar')
    servicio.reset_mock()
    pagina = shell.page_views['importar'].page
    pagina._select_type(1)
    ingresos.listar_ingresos.assert_called_once_with('', '', '', '')
    servicio.listar.assert_not_called()
    assert pagina.tabs[1].registro is None
    assert pagina.tabs[1].historial.estado_texto.text() == 'No hay ingresos registrados.'


def test_gerente_carga_proveedores_al_cambiar_pestana(shell_consulta):
    shell, servicio, _ = shell_consulta('gerente_comercial')
    shell._show_page('importar')
    servicio.reset_mock()
    pagina = shell.page_views['importar'].page
    pagina._select_type(2)
    servicio.listar.assert_called_once_with('proveedores')
    assert pagina.tabs[2].tabla.item(0, 7).text() == 'angel'


@pytest.mark.parametrize('rol', ('logistica', 'gerente_comercial'))
def test_volver_a_importar_y_actualizar_refrescan_sin_consultar_ocultos(shell_consulta, rol):
    shell, servicio, _ = shell_consulta(rol)
    shell._show_page('importar')
    pagina = shell.page_views['importar'].page
    shell._show_page('dashboard')
    servicio.reset_mock()
    pagina._select_type(0)
    servicio.listar.assert_not_called()
    servicio.listar.return_value = []
    shell._show_page('importar')
    servicio.listar.assert_called_once_with('ventas')
    assert pagina.tabs[0].tabla.rowCount() == 0
    pagina.tabs[0].actualizar.click()
    assert servicio.listar.call_count == 2


def test_fallo_automatico_informa_y_permite_reintentar(shell_consulta):
    shell, servicio, _ = shell_consulta('gerente_comercial')
    servicio.listar.side_effect = ValueError('No se pudo consultar el historial.')
    shell._show_page('importar')
    vista = shell.page_views['importar'].page.tabs[0]
    assert vista.estado.text() == 'No se pudo consultar el historial.'
    servicio.listar.side_effect = None
    servicio.listar.return_value = []
    vista.actualizar.click()
    assert 'No hay importaciones' in vista.estado.text()


@pytest.mark.parametrize('tipo,tabla', (
    ('ventas', 'ventas'), ('inventario', 'ingresos_inventario'), ('proveedores', 'cotizaciones'),
))
def test_repositorio_consulta_responsable_con_relacion_existente(tipo, tabla):
    conexion = MagicMock()
    conexion.__enter__.return_value = conexion
    cursor = conexion.cursor.return_value.__enter__.return_value
    cursor.fetchall.return_value = [(42, 'archivo.xlsx', None, 1, 1, 0, 'completada', 'angel')]
    with patch('repositories.historial_importaciones_repository.obtener_conexion', return_value=conexion):
        filas = HistorialImportacionesRepository().listar(tipo)
    sql = cursor.execute.call_args.args[0]
    assert sql.startswith('SELECT ')
    assert 'LEFT JOIN public.usuarios u ON u.id_usuario = i.id_usuario' in sql
    assert "COALESCE(u.usuario, '')" in sql
    assert f'FROM public.{tabla} d' in sql
    assert filas[0][-1] == 'angel'
    assert all(c.args[0].startswith(('SET LOCAL', 'SELECT ')) for c in cursor.execute.call_args_list)
