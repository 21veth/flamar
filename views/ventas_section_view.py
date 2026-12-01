"""Sección de importación e historial de ventas."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QButtonGroup
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from controllers.ventas_historial_controller import VentasHistorialController
from services.importacion_ventas_pg import (
    ContextoPostgresVentas,
    PersistenciaPostgresVentas,
)
from services.importacion_ventas_service import ImportacionVentasService
from views.app_theme import zeyver_stylesheet
from views.historial_ventas_view import HistorialVentasView
from views.import_sales_view import SalesImportTab


SECTION_STYLES = zeyver_stylesheet('''
QPushButton#segment { background: #eef2f8; color: #4c5b76; border: 0; border-radius: 7px; padding: 9px 16px; font-size: 11px; font-weight: 700; }
QPushButton#segmentActive { background: #5133f5; color: white; border: 0; border-radius: 7px; padding: 9px 16px; font-size: 11px; font-weight: 700; }
''')


class VentasSectionView(QWidget):
    importacion_guardada = Signal(object)

    def __init__(self, parent=None, sesion=None, servicio=None):
        if sesion is not None:
            sesion.exigir('importar.ventas', 'gestionar')
        super().__init__(parent, objectName='ventasSection')
        self.sesion = sesion
        if servicio is None:
            contexto = ContextoPostgresVentas()
            servicio = ImportacionVentasService(
                contexto=contexto,
                persistencia=PersistenciaPostgresVentas(contexto=contexto),
            )
        self.servicio = servicio
        self.controlador = VentasHistorialController(servicio)
        self.setStyleSheet(SECTION_STYLES)
        self._construir()

    def _construir(self):
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 8, 0, 0)
        raiz.setSpacing(10)

        segmentos = QFrame()
        disposicion = QHBoxLayout(segmentos)
        disposicion.setContentsMargins(0, 0, 0, 0)
        disposicion.setSpacing(7)
        self.grupo_segmentos = QButtonGroup(self)
        self.grupo_segmentos.setExclusive(True)
        self.importar_button = QPushButton('Importar ventas', objectName='segment')
        self.importar_button.setCheckable(True)
        self.historial_button = QPushButton('Historial', objectName='segment')
        self.historial_button.setCheckable(True)
        self.grupo_segmentos.addButton(self.importar_button)
        self.grupo_segmentos.addButton(self.historial_button)
        self.importar_button.clicked.connect(lambda: self._set_segmento(0))
        self.historial_button.clicked.connect(self._ir_historial)
        disposicion.addWidget(self.importar_button)
        disposicion.addWidget(self.historial_button)
        disposicion.addStretch()
        raiz.addWidget(segmentos)

        self.importar = SalesImportTab(self, self.sesion, servicio=self.servicio)
        self.historial = HistorialVentasView(
            self.controlador, self, sesion=self.sesion
        )
        self.importar.importacion_guardada.connect(self._al_guardar)

        self.paginas = QStackedWidget()
        self.paginas.addWidget(self.importar)
        self.paginas.addWidget(self.historial)
        raiz.addWidget(self.paginas, 1)
        self._set_segmento(0)

    def _set_segmento(self, indice):
        boton = self.importar_button if indice == 0 else self.historial_button
        boton.setChecked(True)
        self._pulir_segmentos()
        self.paginas.setCurrentIndex(indice)

    def _pulir_segmentos(self):
        for boton in (self.importar_button, self.historial_button):
            boton.setObjectName(
                'segmentActive' if boton.isChecked() else 'segment'
            )
            boton.style().unpolish(boton)
            boton.style().polish(boton)

    def _ir_historial(self):
        self._set_segmento(1)
        self.historial.recargar()

    def _al_guardar(self, _id_importacion):
        self.importacion_guardada.emit(_id_importacion)
        self.historial.recargar()


__all__ = ['VentasSectionView']
