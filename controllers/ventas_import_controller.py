"""Controller de la importacion de ventas."""

import logging

from PySide6.QtCore import QObject, Signal

from services.importacion_ventas_service import ImportacionVentasService
from services.acceso_service import ServicioAutorizado, OPERACIONES_VENTAS


class VentasImportController(QObject):
    validada = Signal(object)
    guardada = Signal(object)
    fallo = Signal(str)
    fallo_guardado = Signal(str)

    def __init__(self, servicio=None, parent=None, sesion=None):
        if sesion is not None:
            sesion.exigir('importar.ventas', 'gestionar')
        super().__init__(parent)
        self._servicio = servicio if servicio is not None else ImportacionVentasService()
        if sesion is not None:
            self._servicio = ServicioAutorizado(self._servicio, sesion, 'importar.ventas', OPERACIONES_VENTAS)

    def validar(self, ruta, id_usuario=None):
        return self._ejecutar(
            self._servicio.validar, (ruta, id_usuario), self.validada
        )

    def guardar(self, reporte, id_usuario=None):
        return self._ejecutar(
            self._servicio.confirmar_y_guardar,
            (reporte, id_usuario),
            self.guardada,
            señal_fallo=self.fallo_guardado,
        )

    def _ejecutar(self, operacion, argumentos, señal, señal_fallo=None):
        try:
            resultado = operacion(*argumentos)
        except Exception as error:
            logging.getLogger(__name__).exception(
                'Fallo en %s', getattr(operacion, '__name__', 'operacion de ventas')
            )
            (señal_fallo or self.fallo).emit(str(error) or error.__class__.__name__)
            return False
        señal.emit(resultado)
        return True


__all__ = ['VentasImportController']
