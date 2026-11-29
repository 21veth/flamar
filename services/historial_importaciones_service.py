import psycopg

from config.roles import exigir_permiso
from repositories.historial_importaciones_repository import HistorialImportacionesRepository


class HistorialImportacionesService:
    def __init__(self, sesion, repositorio=None):
        self.sesion = sesion
        self._repositorio = repositorio if repositorio is not None else HistorialImportacionesRepository()

    def listar(self, tipo):
        exigir_permiso(self.sesion, f'importar.{tipo}')
        if tipo not in ('ventas', 'inventario', 'proveedores'):
            raise ValueError('Este tipo de importación todavía no tiene un historial persistido.')
        try:
            return self._repositorio.listar(tipo)
        except psycopg.Error:
            raise ValueError('No se pudo consultar el historial. Revisa la conexión y las migraciones de la base de datos.') from None
