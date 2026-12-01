"""Consulta de existencias compartida por productos, indicadores y alertas."""

from config.roles import exigir_permiso
from repositories.inventario_repository import InventarioRepository


class InventarioService:
    def __init__(self, sesion, repositorio=None):
        self._sesion = sesion
        self._repositorio = repositorio or InventarioRepository()

    def listar_existencias(self):
        exigir_permiso(self._sesion, 'productos')
        # No modifica productos ni concede permisos de inventario a Caja.
        return self._repositorio.listar_existencias()
