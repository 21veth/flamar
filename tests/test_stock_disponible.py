"""Integración aislada: SQL real en memoria, nunca la base de demostración.

SQLite verifica consultas, acumulación y rollback; no simula los bloqueos de
PostgreSQL. Solo se adaptan parámetros, esquema y ANY para este doble de conexión.
"""

import os
import sqlite3
from datetime import date, time
from decimal import Decimal
from unittest.mock import MagicMock, patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from openpyxl import Workbook
from PySide6.QtWidgets import QApplication

from config.roles import ROLES, permite
from models.importacion_inventario import ConfirmacionIngreso, FilaIngreso, ResumenIngreso
from models.importacion_venta import ArchivoVenta, ComprobanteVenta, LineaVenta, ReporteValidacionVenta
from models.producto_stock import ProductoStock
from models.sesion_usuario import SesionUsuario
from repositories.importacion_repository import ImportacionRepository
from repositories.inventario_repository import InventarioRepository
from services.acceso_service import OPERACIONES_VENTAS, ServicioAutorizado
from services.importacion_inventarios_pg import ContextoPostgresIngresos, PersistenciaPostgresIngresos
from services.importacion_inventarios_service import COLUMNS as COLUMNAS_INVENTARIO, ImportacionIngresosService
from services.importacion_ventas_pg import ContextoPostgresVentas, PersistenciaPostgresVentas
from services.importacion_ventas_service import COLUMNS as COLUMNAS_VENTAS, ImportacionVentasService
from services.inventario_service import InventarioService
from views.app_shell import AppShell
from views.core_inventory_views import DashboardView, ImportDataView, ProductsView
from views.import_history_view import ImportHistoryView
from views.import_sales_view import SalesImportTab
from views.inventario_section_view import InventarioSectionView
from views.ventas_section_view import VentasSectionView


@pytest.fixture(autouse=True)
def sin_postgres(monkeypatch):
    def prohibido(*args, **kwargs):
        raise AssertionError('Estas pruebas no pueden conectarse a PostgreSQL')
    monkeypatch.setattr('psycopg.connect', prohibido)


class CursorMemoria:
    def __init__(self, conexion):
        self.conexion = conexion
        self.cursor = conexion.db.cursor()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.cursor.close()

    @staticmethod
    def parametros(valores):
        return tuple(str(v) if isinstance(v, (Decimal, date, time)) else v for v in valores)

    def execute(self, sql, valores=()):
        self.conexion.consultas.append(sql)
        if 'pg_advisory_xact_lock' in sql:
            return
        sql = sql.replace('public.', '').replace(' FOR UPDATE', '')
        if '= ANY(%s)' in sql:
            lista = valores[0]
            sql = sql.replace('= ANY(%s)', 'IN (' + ','.join('?' for _ in lista) + ')')
            valores = lista
        self.cursor.execute(sql.replace('%s', '?'), self.parametros(valores))

    def executemany(self, sql, filas):
        for fila in filas:
            self.execute(sql, fila)

    def fetchone(self):
        return self.cursor.fetchone()

    def fetchall(self):
        return self.cursor.fetchall()


    def close(self):
        self.cursor.close()


class ConexionMemoria:
    def __init__(self):
        self.db = sqlite3.connect(':memory:')
        self.consultas = []
        self.reversiones = 0
        self.db.executescript('''
            CREATE TABLE categorias (id_categoria INTEGER PRIMARY KEY, nombre TEXT UNIQUE);
            CREATE TABLE proveedores (id_proveedor INTEGER PRIMARY KEY, nombre TEXT UNIQUE, activo BOOLEAN);
            CREATE TABLE productos (
                id_producto INTEGER PRIMARY KEY, codigo TEXT UNIQUE, nombre TEXT,
                id_categoria INTEGER, activo BOOLEAN, marca TEXT, presentacion TEXT,
                unidad_medida TEXT, stock_minimo INTEGER, precio_venta_actual NUMERIC,
                fecha_ultimo_precio_venta TEXT, fecha_ultimo_stock_minimo TEXT);
            CREATE TABLE importaciones (
                id_importacion INTEGER PRIMARY KEY, id_usuario INTEGER, nombre_archivo TEXT,
                hash_archivo TEXT, registros_totales INTEGER, registros_validos INTEGER,
                registros_rechazados INTEGER, estado TEXT,
                ingreso_eliminado BOOLEAN DEFAULT FALSE, ventas_eliminada BOOLEAN DEFAULT FALSE);
            CREATE TABLE ingresos_inventario (
                id_ingreso INTEGER PRIMARY KEY, id_importacion INTEGER, id_proveedor INTEGER,
                fecha_ingreso TEXT, numero_productos INTEGER, total_unidades INTEGER, observacion TEXT);
            CREATE TABLE detalle_ingreso_inventario (
                id_ingreso INTEGER, id_producto INTEGER, numero_fila_excel INTEGER,
                cantidad INTEGER, stock_minimo INTEGER, precio_compra NUMERIC,
                precio_venta NUMERIC, unidad_medida TEXT, fecha_ingreso TEXT);
            CREATE TABLE ventas (
                id_venta INTEGER PRIMARY KEY, ticket TEXT UNIQUE, fecha TEXT, hora TEXT,
                metodo_pago TEXT, caja TEXT, cajero TEXT, id_importacion INTEGER);
            CREATE TABLE detalle_venta (
                id_venta INTEGER, numero_linea INTEGER, producto_codigo TEXT, id_producto INTEGER,
                cantidad INTEGER, precio_unitario NUMERIC, descuento NUMERIC,
                resolucion_estado TEXT, resuelto_en TEXT);
            CREATE TABLE errores_importacion (
                id_importacion INTEGER, numero_fila INTEGER, campo TEXT,
                valor_original TEXT, problema TEXT, grave BOOLEAN);
        ''')

    def cursor(self):
        return CursorMemoria(self)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def commit(self):
        self.db.commit()

    def rollback(self):
        self.reversiones += 1
        self.db.rollback()

    def close(self):
        pass  # La memoria pertenece a la fixture, no a los servicios.


@pytest.fixture
def memoria():
    conexion = ConexionMemoria()
    yield conexion
    conexion.db.close()


def intento(conexion, hash_archivo):
    with conexion.cursor() as cursor:
        id_importacion = ImportacionRepository().crear_importacion(
            7, hash_archivo + '.xlsx', hash_archivo, 1, cursor, 'validado')
    conexion.commit()
    return id_importacion


def ingreso(conexion, cantidad=100, hash_archivo='ingreso-1', codigo='P001', minimo=10):
    fila = FilaIngreso(2, 'Proveedor', codigo, 'Producto ' + codigo, 'General',
                      'Marca', 'Unidad', 'unidad', cantidad, minimo,
                      Decimal('5'), Decimal('10'), date(2026, 12, 1))
    return ConfirmacionIngreso(
        intento(conexion, hash_archivo), hash_archivo, 'Proveedor', hash_archivo + '.xlsx',
        ResumenIngreso('Proveedor', hash_archivo + '.xlsx', 1, cantidad,
                       fila.fecha_ingreso, fila.fecha_ingreso), (fila,), id_usuario=7)


def venta(conexion, cantidad=20, hash_archivo='venta-1', ticket='V001', caja='Caja 1', hora=9):
    producto = InventarioRepository(lambda: conexion).listar_existencias()[0]
    importe = Decimal(cantidad * 10)
    linea = LineaVenta(2, ticket, date(2026, 12, 1), time(hora), caja, 'Cajero',
                       'Efectivo', producto.codigo, producto.nombre, producto.categoria,
                       cantidad, Decimal('10'), importe, Decimal('0'), importe,
                       producto.id_producto, 'resuelto')
    comprobante = ComprobanteVenta(ticket, linea.fecha, linea.hora, caja, 'Cajero', 'Efectivo', (linea,))
    return ReporteValidacionVenta(ArchivoVenta(hash_archivo + '.xlsx', 1, hash_archivo),
                                  1, [linea], [comprobante], id_importacion=intento(conexion, hash_archivo))


def guardar_ingreso(conexion, confirmacion):
    return PersistenciaPostgresIngresos(conexion_factory=lambda: conexion).guardar(confirmacion)


def guardar_venta(conexion, reporte):
    return PersistenciaPostgresVentas(conexion_factory=lambda: conexion).guardar(reporte, 7)


def stock(conexion):
    return InventarioRepository(lambda: conexion).listar_existencias()[0]


def test_ingreso_nuevo_existente_y_ventas_intercaladas(memoria):
    guardar_ingreso(memoria, ingreso(memoria))
    assert stock(memoria).stock == 100
    guardar_venta(memoria, venta(memoria))
    assert stock(memoria).stock == 80
    guardar_ingreso(memoria, ingreso(memoria, 50, 'ingreso-2', minimo=15))
    assert stock(memoria).stock == 130
    guardar_venta(memoria, venta(memoria, 10, 'venta-2', 'V002', hora=18))
    producto = stock(memoria)
    assert (producto.ingresadas, producto.vendidas, producto.stock) == (150, 30, 120)
    assert producto.stock_minimo == 15  # Se conserva la regla existente del ingreso.
    assert memoria.db.execute('SELECT COUNT(*) FROM productos').fetchone()[0] == 1


def test_varias_cajas_y_dos_turnos_acumulan_sin_multiplicar_joins(memoria):
    guardar_ingreso(memoria, ingreso(memoria))
    for caja in (1, 2):
        for hora in (9, 18):
            clave = f'caja{caja}-turno{hora}'
            guardar_venta(memoria, venta(memoria, 5, clave, clave, f'Caja {caja}', hora))
    assert (stock(memoria).stock, stock(memoria).vendidas) == (80, 20)
    guardar_ingreso(memoria, ingreso(memoria, 40, 'reingreso'))
    assert stock(memoria).stock == 120


def test_ingresos_de_dos_productos_independientes(memoria):
    guardar_ingreso(memoria, ingreso(memoria))
    guardar_ingreso(memoria, ingreso(memoria, 25, 'otro-producto', 'P002'))
    guardar_venta(memoria, venta(memoria))
    productos = InventarioRepository(lambda: memoria).listar_existencias()
    assert {p.codigo: p.stock for p in productos} == {'P001': 80, 'P002': 25}


def test_duplicados_validados_antes_del_guardado_no_afectan_stock(memoria):
    original = ingreso(memoria)
    copia = ingreso(memoria)
    guardar_ingreso(memoria, original)
    with pytest.raises(ValueError, match='ya fue importado'):
        guardar_ingreso(memoria, copia)
    primera = venta(memoria)
    copia_ventas = venta(memoria, ticket='OTRO-TICKET')
    guardar_venta(memoria, primera)
    with pytest.raises(ValueError, match='ya fue importado'):
        guardar_venta(memoria, copia_ventas)
    assert stock(memoria).stock == 80
    assert memoria.reversiones == 2


def test_reporte_con_otro_hash_pero_ticket_repetido_no_descuenta(memoria):
    guardar_ingreso(memoria, ingreso(memoria))
    guardar_venta(memoria, venta(memoria))
    with pytest.raises(ValueError, match='Ya existen comprobantes'):
        guardar_venta(memoria, venta(memoria, hash_archivo='archivo-reexportado'))
    assert stock(memoria).stock == 80


def test_fallo_de_reintento_no_marca_como_fallido_el_ingreso_completado(memoria):
    confirmacion = ingreso(memoria)
    guardar_ingreso(memoria, confirmacion)
    PersistenciaPostgresIngresos(conexion_factory=lambda: memoria).registrar_fallo(
        confirmacion, 'Confirmación repetida', 7)
    assert stock(memoria).stock == 100
    assert memoria.db.execute('SELECT estado FROM importaciones WHERE id_importacion = ?',
                              (confirmacion.id_importacion,)).fetchone()[0] == 'completada'


@pytest.mark.parametrize('tipo', ('inventario', 'ventas'))
def test_fallo_despues_de_insertar_detalles_revierte_todo(memoria, monkeypatch, tipo):
    guardar_ingreso(memoria, ingreso(memoria))
    if tipo == 'inventario':
        reporte = ingreso(memoria, 50, 'fallo', minimo=99)
        persistencia = PersistenciaPostgresIngresos(conexion_factory=lambda: memoria)
        repo = persistencia._importaciones
    else:
        reporte = venta(memoria)
        persistencia = PersistenciaPostgresVentas(conexion_factory=lambda: memoria)
        repo = persistencia._ventas

    def fallar(*args, **kwargs):
        raise RuntimeError('fallo antes de commit')
    monkeypatch.setattr(repo, 'confirmar_importacion', fallar)
    with pytest.raises(RuntimeError):
        persistencia.guardar(reporte, 7)
    assert stock(memoria).stock == 100
    assert stock(memoria).stock_minimo == 10
    assert memoria.reversiones == 1


@pytest.mark.parametrize('estado', ('validado', 'fallida', 'con_errores', 'pendiente'))
def test_solo_movimientos_confirmados_cuentan(memoria, estado):
    confirmacion = ingreso(memoria)
    guardar_ingreso(memoria, confirmacion)
    reporte = venta(memoria)
    guardar_venta(memoria, reporte)
    memoria.db.execute('UPDATE importaciones SET estado = ? WHERE id_importacion = ?',
                       (estado, reporte.id_importacion))
    memoria.commit()
    assert stock(memoria).stock == 100
    memoria.db.execute('UPDATE importaciones SET estado = ? WHERE id_importacion = ?',
                       (estado, confirmacion.id_importacion))
    memoria.commit()
    assert stock(memoria).stock == 0


def test_borrados_existentes_y_productos_inactivos_se_respetan(memoria):
    confirmacion = ingreso(memoria)
    guardar_ingreso(memoria, confirmacion)
    reporte = venta(memoria)
    guardar_venta(memoria, reporte)
    memoria.db.execute('UPDATE importaciones SET ventas_eliminada = TRUE WHERE id_importacion = ?', (reporte.id_importacion,))
    assert stock(memoria).stock == 100
    memoria.db.execute('UPDATE importaciones SET ingreso_eliminado = TRUE WHERE id_importacion = ?', (confirmacion.id_importacion,))
    assert stock(memoria).stock == 0
    memoria.db.execute('UPDATE productos SET activo = FALSE')
    assert InventarioRepository(lambda: memoria).listar_existencias() == ()


def test_bloqueo_archivo_precede_lectura_y_confirmacion(memoria):
    confirmacion = ingreso(memoria)
    memoria.consultas.clear()
    guardar_ingreso(memoria, confirmacion)
    assert 'pg_advisory_xact_lock' in memoria.consultas[0]
    assert 'FOR UPDATE' in memoria.consultas[1]
    reporte = venta(memoria)
    memoria.consultas.clear()
    guardar_venta(memoria, reporte)
    assert 'pg_advisory_xact_lock' in memoria.consultas[0]
    assert 'FOR UPDATE' in memoria.consultas[1]


def test_archivos_excel_con_servicios_reales_y_duplicado_renombrado(memoria, tmp_path):
    contexto_ingresos = ContextoPostgresIngresos(conexion_factory=lambda: memoria)
    contexto_ventas = ContextoPostgresVentas(conexion_factory=lambda: memoria)
    ingresos = ImportacionIngresosService(
        contexto=contexto_ingresos,
        persistencia=PersistenciaPostgresIngresos(conexion_factory=lambda: memoria, contexto=contexto_ingresos))
    ventas = ImportacionVentasService(
        contexto=contexto_ventas,
        persistencia=PersistenciaPostgresVentas(conexion_factory=lambda: memoria, contexto=contexto_ventas))

    def archivo(nombre, columnas, valores):
        libro = Workbook()
        hoja = libro.active
        hoja.append(columnas)
        hoja.append(valores)
        ruta = tmp_path / nombre
        libro.save(ruta)
        libro.close()
        return ruta

    for numero, cantidad in ((1, 100), (2, 50)):
        ruta = archivo(f'ingreso-{numero}.xlsx', COLUMNAS_INVENTARIO,
                       ['Proveedor', 'P001', 'Producto P001', 'General', 'Marca', 'Unidad',
                        'unidad', cantidad, 10, 5, 10, '2026-12-01'])
        reporte = ingresos.validar(ruta, 7)
        assert reporte.es_valido, reporte.errores
        ingresos.confirmar_y_guardar(reporte, 7)
        assert stock(memoria).stock == (100 if numero == 1 else 130)
        cantidad_venta = 20 if numero == 1 else 10
        ruta_venta = archivo(f'ventas-{numero}.xlsx', COLUMNAS_VENTAS,
                             [f'V{numero:03}', '2026-12-01', '09:00:00' if numero == 1 else '18:00:00',
                              f'Caja {numero}', 'Cajero', 'Efectivo', 'P001', 'Producto P001',
                              'General', cantidad_venta, 10, cantidad_venta * 10, 0, cantidad_venta * 10])
        reporte = ventas.validar(ruta_venta, 7)
        assert reporte.es_valido, reporte.errores
        ventas.confirmar_y_guardar(reporte, 7)
    assert stock(memoria).stock == 120
    copia = tmp_path / 'archivo-renombrado.xlsx'
    copia.write_bytes(ruta_venta.read_bytes())
    duplicado = ventas.validar(copia, 7)
    assert not duplicado.es_valido
    with pytest.raises(ValueError):
        ventas.confirmar_y_guardar(duplicado, 7)
    assert stock(memoria).stock == 120
    contexto_ingresos.cerrar()
    contexto_ventas.cerrar()


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def producto(cantidad=100):
    return ProductoStock(1, 'P001', 'Producto', 'General', 10, Decimal('10'), cantidad, 0,
                          'Proveedor', Decimal('5'))


@pytest.mark.parametrize('cantidad,estado', ((120, 'Óptimo'), (26, 'Óptimo'), (25, 'Bajo'), (12, 'Bajo'), (11, 'Bajo'), (10, 'Crítico'), (9, 'Crítico'), (0, 'Crítico'), (-2, 'Crítico')))
def test_alertas_usan_saldo_sin_ocultar_negativos(cantidad, estado):
    p = producto(cantidad)
    assert p.stock == cantidad
    assert p.estado == estado
    assert bool(p.alerta) == (cantidad <= 25)


@pytest.mark.parametrize('rol', ROLES)
def test_vista_productos_datos_reales_y_acciones_por_rol(app, rol):
    servicio = MagicMock()
    servicio.listar_existencias.return_value = (producto(9),)
    vista = ProductsView(SesionUsuario(7, 'Persona', rol), servicio=servicio)
    dashboard = DashboardView(vista.sesion)
    vista.stock_actualizado.connect(dashboard.actualizar_inventario)
    try:
        assert vista.recargar()
        assert vista.tabla.item(0, 3).text() == '9'
        assert vista.alertas.item(0, 2).text() == '9'
        assert vista.indicadores[1].text() == dashboard.stock_critico.text() == '1'
        assert dashboard.stock_alert_table.item(0, 1).text() == '9'
        assert hasattr(vista, 'ingreso_button') == permite(rol, 'importar.inventario', 'gestionar')
        assert vista.tabla.isColumnHidden(6) == (rol == 'caja')
        servicio.listar_existencias.return_value = (producto(120),)
        assert vista.recargar()
        assert vista.tabla.item(0, 3).text() == '120'
        assert vista.alertas.rowCount() == dashboard.stock_alert_table.rowCount() == 0
        vista.search.setText('no-existe')
        assert vista.tabla.rowCount() == 0
        vista._limpiar()
        assert vista.tabla.rowCount() == 1
    finally:
        vista.close()
        dashboard.close()


def test_fallo_de_lectura_conserva_snapshot_y_avisa(app):
    servicio = MagicMock()
    servicio.listar_existencias.return_value = (producto(),)
    vista = ProductsView(SesionUsuario(7, 'Caja', 'caja'), servicio=servicio)
    try:
        vista.recargar()
        servicio.listar_existencias.side_effect = RuntimeError('sin conexión')
        assert not vista.recargar()
        assert vista.tabla.item(0, 3).text() == '100'
        assert 'desactualizados' in vista.estado_texto.text()
    finally:
        vista.close()


@pytest.mark.parametrize('rol', ROLES)
def test_importaciones_no_construyen_cargas_prohibidas(app, rol):
    with patch('views.import_suppliers_view.ProveedoresImportController'), patch('views.import_suppliers_view.ComparacionesController'):
        vista = ImportDataView(SesionUsuario(7, 'Persona', rol))
    try:
        for i, tipo in enumerate(vista.IMPORT_TYPES):
            if not permite(rol, f'importar.{tipo}'):
                assert not vista.type_cards[i].isEnabled()
                with pytest.raises(PermissionError):
                    vista._select_type(i)
            elif tipo == 'inventario':
                tab = vista.tabs[i]
                assert isinstance(tab, InventarioSectionView)
                assert (tab.registro is not None) == permite(rol, 'importar.inventario', 'gestionar')
            elif not permite(rol, f'importar.{tipo}', 'gestionar'):
                assert isinstance(vista.tabs[i], ImportHistoryView)
        if rol == 'caja':
            assert isinstance(vista.tabs[0], VentasSectionView)
            eventos = []
            vista.inventario_actualizado.connect(lambda: eventos.append(True))
            vista.tabs[0].historial.recargar = MagicMock()
            vista.tabs[0].importar.importacion_guardada.emit(1)
            assert eventos == [True]
    finally:
        vista.close()


@pytest.mark.parametrize('rol', ROLES)
def test_frontera_ventas_conserva_permisos_y_no_otorga_inventario(app, rol):
    sesion = SesionUsuario(7, 'Persona', rol)
    servicio = MagicMock()
    autorizado = ServicioAutorizado(servicio, sesion, 'importar.ventas', OPERACIONES_VENTAS)
    if permite(rol, 'importar.ventas', 'gestionar'):
        autorizado.confirmar_y_guardar('reporte', 7)
        servicio.confirmar_y_guardar.assert_called_once_with('reporte', 7)
    else:
        with pytest.raises(PermissionError):
            autorizado.confirmar_y_guardar('reporte', 7)
        with pytest.raises(PermissionError):
            SalesImportTab(sesion=sesion, servicio=servicio)
        servicio.confirmar_y_guardar.assert_not_called()
    if rol == 'caja':
        assert not sesion.puede('productos', 'gestionar')
        assert not sesion.puede('importar.inventario')
    repositorio = MagicMock()
    InventarioService(sesion, repositorio).listar_existencias()
    repositorio.listar_existencias.assert_called_once_with()
    sesion.rol = 'invitado'
    with pytest.raises(PermissionError):
        InventarioService(sesion, repositorio).listar_existencias()


def test_shell_refresca_tras_importar_navegar_y_recibir_cambios_de_otras_cajas(app):
    items = tuple(i for i in AppShell.PAGE_ITEMS if i[1] in ('dashboard', 'productos', 'importar'))
    with patch.object(AppShell, 'PAGE_ITEMS', items), patch.object(AppShell, 'INTELLIGENCE_ITEMS', ()), patch.object(AppShell, 'DECISION_ITEMS', ()), patch.object(AppShell, 'ADMIN_ITEMS', ()):
        shell = AppShell(SesionUsuario(7, 'Caja', 'caja'))
    try:
        vista = shell.page_views['productos'].page
        vista.servicio = MagicMock()
        vista.servicio.listar_existencias.return_value = (producto(100),)
        shell._show_page('productos')
        assert vista.tabla.item(0, 3).text() == '100'
        vista.servicio.listar_existencias.return_value = (producto(80),)
        shell.page_views['importar'].page.inventario_actualizado.emit()
        assert vista.tabla.item(0, 3).text() == '80'
        vista.servicio.listar_existencias.return_value = (producto(120),)
        with patch.object(shell, 'isVisible', return_value=True):
            shell._refresh_visible_inventory()
        assert vista.tabla.item(0, 3).text() == '120'
    finally:
        shell.close()
