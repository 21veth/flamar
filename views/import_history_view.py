from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from services.historial_importaciones_service import HistorialImportacionesService
from views.app_theme import APP_STYLESHEET
from views.import_shared import IMPORT_STYLES, make_table, update_table


class ImportHistoryView(QWidget):
    HEADERS = ('ID', 'Archivo', 'Fecha', 'Registros', 'Válidos', 'Rechazados', 'Estado', 'Responsable')

    def __init__(self, sesion, tipo, parent=None):
        sesion.exigir(f'importar.{tipo}')
        super().__init__(parent, objectName='importHistoryView')
        self.setStyleSheet(APP_STYLESHEET + IMPORT_STYLES + '''
            QWidget#importHistoryView { background: transparent; }
        ''')
        self.tipo = tipo
        self.servicio = HistorialImportacionesService(sesion)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(10)
        self.tarjeta = QFrame(objectName='card')
        contenido = QVBoxLayout(self.tarjeta)
        contenido.setContentsMargins(14, 12, 14, 12)
        contenido.setSpacing(10)
        cabecera = QHBoxLayout()
        cabecera.addWidget(QLabel(f'Historial de importaciones · {tipo}', objectName='sectionTitle'))
        cabecera.addStretch()
        cabecera.addWidget(QLabel('Solo consulta', objectName='purpleChip'))
        contenido.addLayout(cabecera)
        nota = QLabel('Modo consulta: no permite cargar, editar ni eliminar registros. '
                      'Se muestran hasta 500 importaciones con datos relacionados guardados. '
                      'Los intentos sin relación no pueden clasificarse con el esquema actual.',
                      objectName='muted')
        nota.setWordWrap(True)
        contenido.addWidget(nota)
        acciones = QHBoxLayout()
        self.contador = QLabel('Sin cargar', objectName='muted')
        acciones.addWidget(self.contador)
        acciones.addStretch()
        self.actualizar = QPushButton('Actualizar', objectName='primaryButton')
        self.actualizar.clicked.connect(self.cargar)
        acciones.addWidget(self.actualizar)
        contenido.addLayout(acciones)
        self.tabla = make_table(self.HEADERS, (), height=340)
        contenido.addWidget(self.tabla)
        self.estado = QLabel('El historial se carga automáticamente al entrar a esta pestaña.', objectName='muted')
        self.estado.setWordWrap(True)
        contenido.addWidget(self.estado)
        layout.addWidget(self.tarjeta)
        layout.addStretch()

    def cargar(self):
        try:
            filas = self.servicio.listar(self.tipo)
        except (ValueError, PermissionError) as error:
            self.estado.setText(str(error))
            return
        filas = [tuple(valor.strftime('%d/%m/%Y %H:%M') if hasattr(valor, 'strftime') else str(valor)
                       for valor in fila) for fila in filas]
        update_table(self.tabla, self.HEADERS, filas)
        self.contador.setText(f'{len(filas)} importación(es)')
        self.estado.setText(f'{len(filas)} importación(es) guardada(s).' if filas else
                            'No hay importaciones guardadas de este tipo. Las demostraciones no generan historial.')
