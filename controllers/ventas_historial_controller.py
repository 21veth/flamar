"""Controller para consultar y administrar el historial de importaciones de ventas."""

from PySide6.QtCore import QObject, Signal


class VentasHistorialController(QObject):
    listado = Signal(object)
    detalle_consultado = Signal(object)
    editada = Signal(int)
    eliminada = Signal(int)
    fallo = Signal(str)

    def __init__(self, servicio, parent=None):
        super().__init__(parent)
        self._servicio = servicio

    def listar(self, id_usuario, busqueda='', responsable='', fecha=''):
        return self._ejecutar(
            self._servicio.listar_historial,
            (id_usuario, busqueda, responsable, fecha),
            self.listado,
        )

    def obtener_detalle(self, id_importacion, id_usuario):
        return self._ejecutar(
            self._servicio.obtener_historial,
            (id_importacion, id_usuario),
            self.detalle_consultado,
        )

    def editar_observacion(self, id_importacion, observacion, id_usuario):
        return self._ejecutar(
            self._servicio.editar_observacion,
            (id_importacion, observacion, id_usuario),
            self.editada,
            id_importacion,
        )

    def eliminar_importacion(self, id_importacion, id_usuario):
        return self._ejecutar(
            self._servicio.eliminar_importacion,
            (id_importacion, id_usuario),
            self.eliminada,
            id_importacion,
        )

    def _ejecutar(self, operacion, argumentos, señal, id_importacion=None):
        try:
            resultado = operacion(*argumentos)
        except Exception as error:
            self.fallo.emit(str(error) or error.__class__.__name__)
            return False
        señal.emit(resultado if id_importacion is None else (
            id_importacion if resultado else 0
        ))
        return True


__all__ = ['VentasHistorialController']
