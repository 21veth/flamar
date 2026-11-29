from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from services.historial_importaciones_service import HistorialImportacionesService
from views.import_shared import make_table, update_table


class ImportHistoryView(QWidget):
    HEADERS = ('ID', 'Archivo', 'Fecha', 'Registros', 'Válidos', 'Rechazados', 'Estado')

    def __init__(self, sesion, tipo, parent=None):
        sesion.exigir(f'importar.{tipo}')
        super().__init__(parent)
        self.tipo = tipo
        self.servicio = HistorialImportacionesService(sesion)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f'Historial de importaciones · {tipo}'))
        nota = QLabel('Modo consulta: no permite cargar, editar ni eliminar registros. '
                      'Se muestran hasta 500 importaciones con datos relacionados guardados. '
                      'Los intentos sin relación no pueden clasificarse con el esquema actual.')
        nota.setWordWrap(True)
        layout.addWidget(nota)
        self.actualizar = QPushButton('Consultar historial')
        self.actualizar.clicked.connect(self.cargar)
        layout.addWidget(self.actualizar)
        self.tabla = make_table(self.HEADERS, (), height=340)
        layout.addWidget(self.tabla)
        self.estado = QLabel('Pulsa Consultar historial para obtener los registros reales.')
        self.estado.setWordWrap(True)
        layout.addWidget(self.estado)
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
        self.estado.setText(f'{len(filas)} importación(es) guardada(s).' if filas else
                            'No hay importaciones guardadas de este tipo. Las demostraciones no generan historial.')
