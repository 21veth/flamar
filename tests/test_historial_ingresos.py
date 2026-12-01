from datetime import date, datetime
from decimal import Decimal

import pytest

from controllers.ingresos_inventario_controller import IngresosInventarioController
from models.importacion_inventario import IngresoHistorial
from repositories.importacion_repository import ImportacionRepository
from repositories.ingreso_inventario_repository import IngresoInventarioRepository
from services.importacion_inventarios_service import ImportacionIngresosService


class CursorFake:
    def __init__(self, filas=(), cabecera=None, detalles=()):
        self.filas = list(filas)
        self.cabecera = cabecera
        self.detalles = list(detalles)
        self.consultas = []
        self.parametros = []
        self.resultado = []
        self.rowcount = 0
        self.cerrado = False

    def execute(self, consulta, parametros=()):
        self.consultas.append(consulta)
        self.parametros.append(tuple(parametros))
        if 'COUNT(DISTINCT' in consulta:
            self.resultado = self.filas
        elif 'SELECT i.id_importacion' in consulta:
            self.resultado = self.filas
        elif 'SELECT 1 FROM public.importaciones' in consulta:
            self.resultado = self.filas
        elif 'FROM public.ingresos_inventario' in consulta:
            self.resultado = [self.cabecera] if self.cabecera else []
        elif consulta.lstrip().upper().startswith('SELECT'):
            self.resultado = self.detalles
        elif consulta.lstrip().upper().startswith(('UPDATE', 'DELETE')):
            self.resultado = []
            self.rowcount = 1
        else:
            self.resultado = self.detalles

    def fetchall(self):
        return list(self.resultado)

    def fetchone(self):
        return self.resultado[0] if self.resultado else None

    def __enter__(self):
        return self

    def __exit__(self, *argumentos):
        return False

    def close(self):
        self.cerrado = True


class ConexionFake:
    def __init__(self, cursor):
        self.cursor_fake = cursor
        self.cerrada = False
        self.confirmada = False
        self.revertida = False

    def __enter__(self):
        return self

    def __exit__(self, *argumentos):
        return False

    def cursor(self):
        return self.cursor_fake

    def commit(self):
        self.confirmada = True

    def rollback(self):
        self.revertida = True

    def close(self):
        self.cerrada = True


class PersistenciaHistorialFake:
    def __init__(self, ingresos=(), detalle=None):
        self.ingresos = list(ingresos)
        self.detalle = detalle
        self.filtros = None

    def listar_ingresos(self, busqueda='', proveedor='', responsable='', fecha=''):
        self.filtros = {
            'busqueda': busqueda,
            'proveedor': proveedor,
            'responsable': responsable,
            'fecha': fecha,
        }
        return self.ingresos

    def obtener_ingreso(self, id_ingreso):
        self.filtros = {'id_ingreso': id_ingreso}
        return self.detalle

    def actualizar_observacion(self, id_ingreso, observacion, id_usuario=None):
        self.filtros = (id_ingreso, observacion, id_usuario)
        return 1

    def eliminar_ingreso(self, id_ingreso, id_usuario=None):
        self.filtros = (id_ingreso, id_usuario)
        return 1


class ServicioHistorialFake:
    def __init__(self, ingresos=(), detalle=None):
        self.ingresos = list(ingresos)
        self.detalle = detalle
        self.llamadas = []

    def listar_ingresos(self, busqueda='', proveedor='', responsable='', fecha=''):
        self.llamadas.append(('listar', {
            'busqueda': busqueda,
            'proveedor': proveedor,
            'responsable': responsable,
            'fecha': fecha,
        }))
        return self.ingresos

    def obtener_ingreso(self, id_ingreso):
        self.llamadas.append(('detalle', id_ingreso))
        return self.detalle

    def editar_observacion(self, id_ingreso, observacion, id_usuario=None):
        self.llamadas.append(('editar', id_ingreso, observacion, id_usuario))
        return 1

    def eliminar_ingreso(self, id_ingreso, id_usuario=None):
        self.llamadas.append(('eliminar', id_ingreso, id_usuario))
        return 1


def test_repositorio_listar_es_solo_lectura_y_aplica_filtros(monkeypatch):
    fila = (
        7,
        datetime(2026, 11, 22, 10, 30),
        'LimpiaSur',
        'limpieza.xlsx',
        3,
        80,
        Decimal('812.00'),
        'completada',
        'admin',
        'Revisado',
    )
    cursor = CursorFake(filas=[fila])
    conexion = ConexionFake(cursor)
    monkeypatch.setattr(
        'repositories.ingreso_inventario_repository.obtener_conexion',
        lambda: conexion,
    )
    repositorio = IngresoInventarioRepository()

    resultado = repositorio.listar(
        busqueda='limpieza',
        proveedor='LimpiaSur',
        responsable='admin',
        fecha='2026-11-22',
    )

    consulta = cursor.consultas[0]
    assert consulta.lstrip().upper().startswith('SELECT')
    assert 'INSERT' not in consulta.upper()
    assert 'UPDATE' not in consulta.upper()
    assert 'DELETE' not in consulta.upper()
    assert cursor.parametros[0] == (
        'limpieza', '%limpieza%', '%limpieza%',
        'LimpiaSur', 'LimpiaSur',
        'admin', 'admin',
        '2026-11-22', '2026-11-22',
    )
    assert resultado == [IngresoHistorial(
        id_ingreso=7,
        creado_en=fila[1],
        proveedor='LimpiaSur',
        archivo='limpieza.xlsx',
        productos=3,
        unidades=80,
        costo_total=Decimal('812.00'),
        estado='completada',
        responsable='admin',
        observacion='Revisado',
    )]
    assert cursor.cerrado
    assert conexion.cerrada


def test_repositorio_obtener_detalle_incluye_marca_presentacion_y_costo(monkeypatch):
    cabecera = (
        7, 99, 'LimpiaSur', 'limpieza.xlsx',
        date(2026, 11, 15), 2, 80,
        datetime(2026, 11, 22, 10, 30), 'completada', 'admin', 'Revisado',
    )
    detalles = [
        (
            2, 'ZEY-L001', 'Lejía tradicional 1 L', 'Limpieza',
            37, 5, Decimal('5.20'), Decimal('8.00'), 'botella',
            date(2026, 11, 15), 'ZEYVER', 'Botella 1 L',
        ),
        (
            3, 'ZEY-D001', 'Detergente en polvo 1 kg', 'Limpieza',
            25, 4, Decimal('12.50'), Decimal('18.00'), 'bolsa',
            date(2026, 11, 15), 'ZEYVER', 'Bolsa 1 kg',
        ),
    ]
    cursor = CursorFake(cabecera=cabecera, detalles=detalles)
    conexion = ConexionFake(cursor)
    monkeypatch.setattr(
        'repositories.ingreso_inventario_repository.obtener_conexion',
        lambda: conexion,
    )
    repositorio = IngresoInventarioRepository()

    ingreso = repositorio.obtener_ingreso(7)

    assert all(
        consulta.lstrip().upper().startswith('SELECT')
        for consulta in cursor.consultas
    )
    assert ingreso.estado == 'completada'
    assert ingreso.responsable == 'admin'
    assert ingreso.observacion == 'Revisado'
    assert ingreso.costo_total == Decimal('504.90')
    assert ingreso.filas[0].marca == 'ZEYVER'
    assert ingreso.filas[0].presentacion == 'Botella 1 L'
    assert ingreso.filas[0].subtotal == Decimal('192.40')
    assert ingreso.filas[1].subtotal == Decimal('312.50')
    assert cursor.consultas[1].strip().endswith('WHERE d.id_ingreso = %s ORDER BY d.numero_fila_excel')


def test_servicio_delega_listado_al_persistencia():
    persistencia = PersistenciaHistorialFake(ingresos=[object()])
    servicio = ImportacionIngresosService(persistencia=persistencia)

    resultado = servicio.listar_ingresos(
        busqueda='dulce', proveedor='DulceSur', responsable='admin', fecha='2026-11-22'
    )

    assert resultado == persistencia.ingresos
    assert persistencia.filtros == {
        'busqueda': 'dulce',
        'proveedor': 'DulceSur',
        'responsable': 'admin',
        'fecha': '2026-11-22',
    }


def test_controller_emite_listado_y_detalle():
    servicio = ServicioHistorialFake(ingresos=[object()], detalle='detalle')
    controller = IngresosInventarioController(servicio=servicio)
    listado = []
    detalles = []
    detalles_edicion = []
    fallos = []
    editadas = []
    eliminadas = []
    controller.listado.connect(listado.append)
    controller.detalle_consultado.connect(detalles.append)
    controller.detalle_para_edicion.connect(detalles_edicion.append)
    controller.editada.connect(editadas.append)
    controller.eliminada.connect(eliminadas.append)
    controller.fallo.connect(fallos.append)

    assert controller.listar(
        busqueda='', proveedor='DulceSur', responsable='admin', fecha=''
    )
    assert controller.obtener_detalle(7)
    assert controller.obtener_detalle_para_edicion(7)
    assert controller.editar_observacion(7, 'Revisado', 3)
    assert controller.eliminar_ingreso(8, 3)
    assert not fallos
    assert len(listado) == 1
    assert detalles == ['detalle']
    assert detalles_edicion == ['detalle']
    assert editadas == [7]
    assert eliminadas == [8]
    assert servicio.llamadas == [
        ('listar', {
            'busqueda': '', 'proveedor': 'DulceSur',
            'responsable': 'admin', 'fecha': '',
        }),
        ('detalle', 7),
        ('detalle', 7),
        ('editar', 7, 'Revisado', 3),
        ('eliminar', 8, 3),
    ]


def test_repositorio_actualizar_observacion_solo_del_responsable(monkeypatch):
    cursor = CursorFake()
    conexion = ConexionFake(cursor)
    monkeypatch.setattr(
        'repositories.ingreso_inventario_repository.obtener_conexion',
        lambda: conexion,
    )

    repositorio = IngresoInventarioRepository()
    actualizadas = repositorio.actualizar_observacion(7, 'Revisado', 3)

    consulta = cursor.consultas[0]
    assert actualizadas == 1
    assert consulta.lstrip().upper().startswith('UPDATE')
    assert 'imp.id_usuario = %s' in consulta
    assert 'hash_archivo' not in consulta
    assert cursor.parametros[0] == ('Revisado', 7, 3)
    assert conexion.confirmada
    assert conexion.cerrada


def test_repositorio_eliminar_marca_importacion_y_borra_solo_ingreso(monkeypatch):
    cursor = CursorFake(filas=[(99,)])
    conexion = ConexionFake(cursor)
    monkeypatch.setattr(
        'repositories.ingreso_inventario_repository.obtener_conexion',
        lambda: conexion,
    )

    repositorio = IngresoInventarioRepository()
    eliminadas = repositorio.eliminar(7, 3)

    consultas = cursor.consultas
    assert eliminadas == 1
    assert len(consultas) == 4
    assert consultas[0].lstrip().upper().startswith('SELECT')
    assert 'imp.id_usuario = %s' in consultas[0]
    assert 'ingreso_eliminado = TRUE' in consultas[1]
    assert consultas[2].lstrip().upper().startswith(
        'DELETE FROM PUBLIC.DETALLE_INGRESO_INVENTARIO'
    )
    assert consultas[3].lstrip().upper().startswith(
        'DELETE FROM PUBLIC.INGRESOS_INVENTARIO'
    )
    assert all('hash_archivo' not in consulta for consulta in consultas)
    assert conexion.confirmada
    assert conexion.cerrada


def test_repositorio_eliminar_no_hace_nada_si_no_es_responsable(monkeypatch):
    cursor = CursorFake(filas=[])
    conexion = ConexionFake(cursor)
    monkeypatch.setattr(
        'repositories.ingreso_inventario_repository.obtener_conexion',
        lambda: conexion,
    )

    repositorio = IngresoInventarioRepository()
    eliminadas = repositorio.eliminar(7, 3)

    assert eliminadas == 0
    assert len(cursor.consultas) == 1
    assert not conexion.confirmada
    assert conexion.cerrada


def test_existe_hash_excluye_ingresos_eliminados(monkeypatch):
    cursor = CursorFake(filas=[(1,)])
    conexion = ConexionFake(cursor)
    monkeypatch.setattr(
        'repositories.importacion_repository.obtener_conexion',
        lambda: conexion,
    )

    assert ImportacionRepository().existe_hash('hash-unico') is True

    consulta = cursor.consultas[0]
    assert 'hash_archivo = %s' in consulta
    assert "estado = 'completada'" in consulta
    assert 'COALESCE(ingreso_eliminado, FALSE) = FALSE' in consulta
    assert cursor.parametros[0] == ('hash-unico',)


def test_servicio_delega_edicion_y_borrado():
    persistencia = PersistenciaHistorialFake()
    servicio = ImportacionIngresosService(persistencia=persistencia)

    assert servicio.editar_observacion(7, 'Revisado', 3) == 1
    assert persistencia.filtros == (7, 'Revisado', 3)
    assert servicio.eliminar_ingreso(8, 3) == 1
    assert persistencia.filtros == (8, 3)
