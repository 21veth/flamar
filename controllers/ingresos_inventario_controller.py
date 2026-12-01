from PySide6.QtCore import QObject, Signal

from services.importacion_inventarios_service import ImportacionIngresosService
from services.acceso_service import ServicioAutorizado, OPERACIONES_INVENTARIO


class IngresosInventarioController(QObject):
    listado = Signal(object)
    detalle_consultado = Signal(object)
    detalle_para_edicion = Signal(object)
    editada = Signal(int)
    eliminada = Signal(int)
    fallo = Signal(str)

    def __init__(self, servicio=None, parent=None, sesion=None):
        if sesion is not None:
            sesion.exigir('importar.inventario')
        super().__init__(parent)
        self.sesion = sesion
        self._servicio = servicio if servicio is not None else ImportacionIngresosService()
        if sesion is not None:
            self._servicio = ServicioAutorizado(
                self._servicio, sesion, 'importar.inventario', OPERACIONES_INVENTARIO,
            )

    def listar(self, busqueda='', proveedor='', responsable='', fecha=''):
        return self._ejecutar(
            self._servicio.listar_ingresos,
            (busqueda, proveedor, responsable, fecha),
            self.listado,
        )

    def obtener_detalle(self, id_ingreso):
        return self._ejecutar(
            self._servicio.obtener_ingreso,
            (id_ingreso,),
            self.detalle_consultado,
        )

    def obtener_detalle_para_edicion(self, id_ingreso):
        return self._ejecutar(
            self._servicio.obtener_ingreso,
            (id_ingreso,),
            self.detalle_para_edicion,
        )

    def editar_observacion(self, id_ingreso, observacion, id_usuario=None):
        return self._ejecutar(
            self._servicio.editar_observacion,
            (id_ingreso, observacion, id_usuario),
            self.editada,
            id_ingreso,
        )

    def eliminar_ingreso(self, id_ingreso, id_usuario=None):
        return self._ejecutar(
            self._servicio.eliminar_ingreso,
            (id_ingreso, id_usuario),
            self.eliminada,
            id_ingreso,
        )

    def _ejecutar(self, operacion, argumentos, señal, id_ingreso=None):
        try:
            resultado = operacion(*argumentos)
        except Exception as error:
            self.fallo.emit(str(error) or error.__class__.__name__)
            return False
        señal.emit(resultado if id_ingreso is None else id_ingreso)
        return True


__all__ = ['IngresosInventarioController']
