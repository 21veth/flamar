"""Pestana de importacion de ventas."""

import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from controllers.ventas_import_controller import VentasImportController
from services.importacion_ventas_pg import (
    ContextoPostgresVentas,
    PersistenciaPostgresVentas,
)
from services.importacion_ventas_service import ImportacionVentasService
from views.app_theme import zeyver_stylesheet
from views.import_shared import (
    IMPORT_STYLES,
    FileDropZone,
    FileInfoCard,
    ImportTab,
    update_table,
)
from views.tabla_paginada import TablaPaginada


MAX_FILE_BYTES = 10 * 1024 * 1024
FILE_FILTER = 'Archivos Excel (*.xlsx)'
VENTAS_COLUMNS = (
    'Comprobante', 'Fecha', 'Hora', 'Caja', 'Cajero', 'Medio de pago',
    'Fila', 'Código', 'Producto', 'Categoría', 'Cantidad', 'Precio (S/)',
    'Subtotal (S/)', 'Descuento (S/)', 'Total línea (S/)', 'Estado', 'Error',
)
VENTAS_COLUMN_WIDTHS = (
    150, 105, 90, 90, 110, 125, 65, 120, 180, 120, 85, 100,
    115, 115, 125, 85, 330,
)
CONFIRMACION_COLUMNS = (
    'Comprobante', 'Fecha', 'Hora', 'Caja', 'Cajero', 'Medio de pago',
    'Líneas', 'Total (S/)', 'Estado',
)


VENTAS_STYLES = zeyver_stylesheet('''
QLabel#validationHeading { color: #08132d; font-size: 17px; font-weight: 800; }
QLabel#validationLead { color: #60708f; font-size: 11px; }
QLabel#validationError { color: #ef334e; font-size: 11px; font-weight: 700; }
QLabel#warningChip { background: #fff5e5; color: #b66a00; border-radius: 6px; padding: 5px 8px; font-size: 10px; font-weight: 700; }
QLabel#goodChip { background: #e8f8f1; color: #087a51; border-radius: 6px; padding: 5px 8px; font-size: 10px; font-weight: 700; }
QFrame#summaryCard { background: white; border: 1px solid #dfe5ee; border-radius: 9px; }
QFrame#summaryDivider { background: #e5e7eb; border: none; min-width: 1px; max-width: 1px; }
QLabel#confirmSummaryKey { color: #60708f; font-size: 10px; font-weight: 700; }
QLabel#confirmSummaryValue { color: #12203a; font-size: 11px; font-weight: 700; }
QLabel#confirmReadOnly { color: #60708f; font-size: 10px; }
QLabel#confirmCaption { color: #60708f; font-size: 10px; }
QLineEdit#confirmSearch { background: white; border: 1px solid #dfe5ee; border-radius: 6px; padding: 7px 10px; font-size: 11px; }
QFrame#resultHero { background: #e8f8f1; border: 1px solid #bfe8d7; border-radius: 9px; }
QLabel#resultHeroTitle { color: #087a51; font-size: 18px; font-weight: 800; }
QLabel#resultHeroText { color: #155b43; font-size: 11px; }
QPushButton#primaryButton:disabled { background: #c7cfda; color: #f4f7fb; }
''')


@dataclass
class ArchivoVentaSeleccionado:
    path: Path
    name: str
    extension: str
    size_bytes: int
    modified: datetime | None
    total: int = 0


class VentasDropZone(FileDropZone):
    def __init__(self, parent=None):
        super().__init__(parent)
        for label in self.findChildren(QLabel):
            if label.objectName() == 'uploadTitle':
                label.setText('Arrastra el reporte de caja o selecciónalo desde tu computadora.')
            elif label.text().startswith('Formatos soportados'):
                label.setText('Formato permitido: XLSX · Tamaño máximo: 10 MB')
        for button in self.findChildren(QPushButton):
            if button.text() == 'Seleccionar archivo':
                button.setText('Seleccionar Excel de ventas')

    def dragEnterEvent(self, event):
        urls = event.mimeData().urls()
        if urls and Path(urls[0].toLocalFile()).suffix.lower() == '.xlsx':
            event.acceptProposedAction()


class VentasFileInfoCard(FileInfoCard):
    def set_data(self, data):
        super().set_data(data)
        self.record_count.setText('Pendiente de validación' if data is not None else '-')


class SalesImportTab(ImportTab):
    importacion_guardada = Signal(object)
    TITLE = 'Importar registros de ventas'
    SUBTITLE = 'Carga los archivos exportados desde la caja registradora de ZEYVER.'
    STEP_TITLES = (
        'Seleccionar archivo Excel',
        'Vista previa y validación',
        'Confirmar y guardar',
    )

    def __init__(self, parent=None, sesion=None, servicio=None, controller=None):
        if sesion is not None:
            sesion.exigir('importar.ventas', 'gestionar')
        self.sesion = sesion
        self.archivo = None
        self.reporte = None
        self.preparado_para_guardar = None
        self.resultado_guardado = None
        self._comprobantes = ()
        self._comprobantes_filtrados = []
        self._errores_por_fila = {}
        self._errores_generales = []
        self._ultimo_fallo = ''
        self._ultimo_fallo_guardado = ''
        if servicio is None:
            contexto = ContextoPostgresVentas()
            servicio = ImportacionVentasService(
                contexto=contexto,
                persistencia=PersistenciaPostgresVentas(contexto=contexto),
            )
        self.servicio = servicio
        self.controller = controller or VentasImportController(servicio, sesion=sesion)
        super().__init__(parent)
        self.setStyleSheet(IMPORT_STYLES + VENTAS_STYLES)
        self.controller.validada.connect(self._render_reporte)
        self.controller.guardada.connect(self._guardado_exitoso)
        self.controller.fallo.connect(self._fallo_validacion)
        self.controller.fallo_guardado.connect(self._fallo_guardado)
        self.validate_button.setText('Continuar a validación')
        self.reset()

    def preview_headers(self):
        return ('Archivo',)

    def sample_rows(self):
        return ()

    def _build_header(self):
        self.header_block = QWidget()
        block = QVBoxLayout(self.header_block)
        block.setContentsMargins(0, 0, 0, 0)
        block.setSpacing(2)
        block.addWidget(QLabel(self.TITLE, objectName='importTabTitle'))
        if self.SUBTITLE:
            block.addWidget(QLabel(self.SUBTITLE, objectName='subtitle'))
        self.root.addWidget(self.header_block)

    def _build_top(self):
        self.upload_page = QWidget()
        grid = QGridLayout(self.upload_page)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(12)
        self.drop = VentasDropZone()
        self.drop.file_dropped.connect(self.load_file)
        self.drop.clicked.connect(self.choose_file)
        self.details = VentasFileInfoCard()
        self.details.replace_requested.connect(self.choose_file)
        self.details.delete_requested.connect(self.clear_file)
        grid.addWidget(self.drop, 0, 0)
        grid.addWidget(self.details, 0, 1)
        self.upload_error = QLabel('', objectName='validationError')
        self.upload_error.setWordWrap(True)
        self.upload_error.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.upload_error.setVisible(False)
        grid.addWidget(self.upload_error, 1, 0, 1, 2)
        grid.setColumnStretch(0, 11)
        grid.setColumnStretch(1, 10)
        self.root.addWidget(self.upload_page)

    def _build_preview(self):
        super()._build_preview()
        self.upload_actions = self.root.itemAt(self.root.count() - 1).widget()

    def _build_extra(self):
        self._build_preview_page()
        self._build_stage3_page()

    def _build_preview_page(self):
        self.preview_page = QFrame(objectName='card')
        layout = QVBoxLayout(self.preview_page)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        cabecera = QHBoxLayout()
        textos = QVBoxLayout()
        textos.setSpacing(2)
        textos.addWidget(QLabel('Vista previa de las ventas', objectName='validationHeading'))
        self.validation_lead = QLabel(
            'Líneas de venta y validación en una sola tabla. Desplázate horizontalmente '
            'para ver todas las columnas.',
            objectName='validationLead',
        )
        textos.addWidget(self.validation_lead)
        cabecera.addLayout(textos, 1)
        self.validation_status = QLabel('Sin revisar', objectName='warningChip')
        cabecera.addWidget(self.validation_status)
        layout.addLayout(cabecera)

        resumen = QFrame(objectName='summaryCard')
        resumen_layout = QHBoxLayout(resumen)
        resumen_layout.setContentsMargins(14, 12, 14, 12)
        resumen_layout.setSpacing(14)
        self.preview_summary_values = {}
        bloques = []
        for clave, titulo in (
            ('archivo', 'Archivo Excel'),
            ('comprobantes', 'Comprobantes'),
            ('lineas', 'Líneas válidas'),
            ('unidades', 'Unidades vendidas'),
            ('total', 'Total (S/)'),
            ('fecha', 'Rango de fechas'),
        ):
            columna = QVBoxLayout()
            columna.setSpacing(2)
            columna.addWidget(QLabel(titulo, objectName='confirmSummaryKey'))
            valor = QLabel('-', objectName='confirmSummaryValue')
            valor.setWordWrap(True)
            columna.addWidget(valor)
            self.preview_summary_values[clave] = valor
            bloques.append(columna)
        for indice, bloque in enumerate(bloques):
            resumen_layout.addLayout(bloque, 1)
            if indice < len(bloques) - 1:
                divisor = QFrame(objectName='summaryDivider')
                divisor.setFixedWidth(1)
                resumen_layout.addWidget(divisor)
        layout.addWidget(resumen)

        herramientas = QHBoxLayout()
        herramientas.setSpacing(8)
        self.confirm_search = QLineEdit(objectName='confirmSearch')
        self.confirm_search.setPlaceholderText('Buscar por N° de comprobante...')
        self.confirm_search.setFixedWidth(260)
        self.confirm_search.textChanged.connect(self._filtrar_comprobantes)
        herramientas.addWidget(self.confirm_search)
        herramientas.addStretch()
        herramientas.addWidget(QLabel(
            'Solo lectura · Vuelve a cargar el Excel desde el paso 1 para actualizar la vista.',
            objectName='confirmReadOnly',
        ))
        layout.addLayout(herramientas)

        self.confirm_table = TablaPaginada(
            0, len(VENTAS_COLUMNS), objectName='importTable'
        )
        self.confirm_table.setHorizontalHeaderLabels(VENTAS_COLUMNS)
        self.confirm_table.verticalHeader().hide()
        header = self.confirm_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Interactive)
        header.setMinimumSectionSize(65)
        header.setStretchLastSection(False)
        for indice, ancho in enumerate(VENTAS_COLUMN_WIDTHS):
            self.confirm_table.setColumnWidth(indice, ancho)
        self.confirm_table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.confirm_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.confirm_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.confirm_table.setFocusPolicy(Qt.NoFocus)
        self.confirm_table.setShowGrid(False)
        self.confirm_table.setMinimumHeight(260)
        self.confirm_table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        layout.addWidget(self.confirm_table)

        self.confirm_status = QLabel('', objectName='validationLead')
        self.confirm_status.setWordWrap(True)
        layout.addWidget(self.confirm_status)

        pie = QHBoxLayout()
        self.confirm_caption = QLabel(
            'Mostrando 0 de 0 líneas · Desplázate horizontalmente para ver más columnas',
            objectName='confirmCaption',
        )
        pie.addWidget(self.confirm_caption)
        pie.addStretch()
        self.confirm_back = QPushButton('Volver', objectName='secondaryButton')
        self.confirm_back.clicked.connect(self._volver_paso_1)
        self.confirm_button = QPushButton('Confirmar y guardar', objectName='primaryButton')
        self.confirm_button.setEnabled(False)
        self.confirm_button.clicked.connect(self._confirmar)
        for boton in (self.confirm_back, self.confirm_button):
            boton.setMinimumHeight(38)
        pie.addWidget(self.confirm_back)
        pie.addWidget(self.confirm_button)
        layout.addLayout(pie)
        self.root.addWidget(self.preview_page)

    def _build_stage3_page(self):
        self.confirmation_page = self._build_confirmation_page()
        self.result_page = self._build_result_page()
        self.stage3_stack = QStackedWidget()
        self.stage3_stack.addWidget(self.confirmation_page)
        self.stage3_stack.addWidget(self.result_page)
        self.root.addWidget(self.stage3_stack)

    @staticmethod
    def _build_stage3_summary(layout, titulos):
        resumen = QFrame(objectName='summaryCard')
        resumen_layout = QHBoxLayout(resumen)
        resumen_layout.setContentsMargins(14, 12, 14, 12)
        resumen_layout.setSpacing(14)
        valores = {}
        bloques = []
        for clave, titulo in titulos:
            columna = QVBoxLayout()
            columna.setSpacing(2)
            columna.addWidget(QLabel(titulo, objectName='confirmSummaryKey'))
            valor = QLabel('-', objectName='confirmSummaryValue')
            valor.setWordWrap(True)
            columna.addWidget(valor)
            valores[clave] = valor
            bloques.append(columna)
        for indice, bloque in enumerate(bloques):
            resumen_layout.addLayout(bloque, 1)
            if indice < len(bloques) - 1:
                divisor = QFrame(objectName='summaryDivider')
                divisor.setFixedWidth(1)
                resumen_layout.addWidget(divisor)
        layout.addWidget(resumen)
        return valores

    def _build_confirmation_page(self):
        page = QFrame(objectName='card')
        layout = QVBoxLayout(page)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        cabecera = QHBoxLayout()
        textos = QVBoxLayout()
        textos.setSpacing(2)
        textos.addWidget(QLabel(
            'Confirma y guarda las ventas', objectName='validationHeading'
        ))
        self.confirmation_lead = QLabel(
            'Revisa el resumen y los comprobantes validados antes de confirmar '
            'la importación.',
            objectName='validationLead',
        )
        self.confirmation_lead.setWordWrap(True)
        textos.addWidget(self.confirmation_lead)
        cabecera.addLayout(textos, 1)
        self.confirmation_chip = QLabel(
            'Listo para confirmar', objectName='goodChip'
        )
        cabecera.addWidget(self.confirmation_chip)
        layout.addLayout(cabecera)

        self.confirmation_summary_values = self._build_stage3_summary(
            layout,
            (
                ('archivo', 'Archivo Excel'),
                ('comprobantes', 'Comprobantes'),
                ('lineas', 'Líneas válidas'),
                ('unidades', 'Unidades vendidas'),
                ('total', 'Total (S/)'),
                ('fecha', 'Rango de fechas'),
            ),
        )

        self.confirmation_table = QTableWidget(
            0, len(CONFIRMACION_COLUMNS), objectName='importTable'
        )
        self.confirmation_table.setHorizontalHeaderLabels(CONFIRMACION_COLUMNS)
        self.confirmation_table.verticalHeader().hide()
        self.confirmation_table.setCornerButtonEnabled(False)
        self.confirmation_table.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        confirmation_header = self.confirmation_table.horizontalHeader()
        confirmation_header.setSectionResizeMode(QHeaderView.Interactive)
        confirmation_header.setMinimumSectionSize(65)
        confirmation_header.setStretchLastSection(True)
        for indice, ancho in enumerate((150, 105, 90, 90, 110, 125, 65, 115, 85)):
            self.confirmation_table.setColumnWidth(indice, ancho)
        self.confirmation_table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.confirmation_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.confirmation_table.setSelectionMode(QAbstractItemView.NoSelection)
        self.confirmation_table.setFocusPolicy(Qt.NoFocus)
        self.confirmation_table.setShowGrid(False)
        self.confirmation_table.setAlternatingRowColors(False)
        self.confirmation_table.setMinimumHeight(220)
        self.confirmation_table.setSizePolicy(
            QSizePolicy.Expanding, QSizePolicy.Expanding
        )
        layout.addWidget(self.confirmation_table)

        self.confirmation_status = QLabel(
            'Revisa el resumen antes de confirmar.', objectName='validationLead'
        )
        self.confirmation_status.setWordWrap(True)
        layout.addWidget(self.confirmation_status)

        pie = QHBoxLayout()
        self.confirmation_caption = QLabel(
            '0 comprobante(s) validados antes de confirmar.',
            objectName='confirmCaption',
        )
        pie.addWidget(self.confirmation_caption)
        pie.addStretch()
        self.stage3_back = QPushButton(
            'Volver a vista previa', objectName='secondaryButton'
        )
        self.stage3_back.clicked.connect(self._volver_paso_2)
        self.stage3_save = QPushButton('Confirmar', objectName='primaryButton')
        self.stage3_save.setEnabled(False)
        self.stage3_save.clicked.connect(self._guardar_ventas)
        for boton in (self.stage3_back, self.stage3_save):
            boton.setMinimumHeight(38)
        pie.addWidget(self.stage3_back)
        pie.addWidget(self.stage3_save)
        layout.addLayout(pie)
        return page

    def _build_result_page(self):
        page = QFrame(objectName='card')
        layout = QVBoxLayout(page)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        hero = QFrame(objectName='resultHero')
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(16, 14, 16, 14)
        hero_layout.setSpacing(4)
        hero_layout.addWidget(QLabel(
            'Ventas guardadas correctamente', objectName='resultHeroTitle'
        ))
        hero_layout.addWidget(QLabel(
            'La importación quedó registrada correctamente. No necesitas volver '
            'a confirmar este archivo.',
            objectName='resultHeroText',
        ))
        layout.addWidget(hero)

        self.result_detail = QLabel('', objectName='validationLead')
        self.result_detail.setWordWrap(True)
        layout.addWidget(self.result_detail)

        self.result_metric_values = {}
        metricas = QGridLayout()
        metricas.setSpacing(10)
        for columna, (clave, titulo) in enumerate((
            ('comprobantes', 'Comprobantes guardados'),
            ('lineas', 'Líneas guardadas'),
            ('pendientes', 'Pendientes'),
            ('estado', 'Estado'),
        )):
            tarjeta = QFrame(objectName='summaryCard')
            tarjeta_layout = QVBoxLayout(tarjeta)
            tarjeta_layout.setContentsMargins(12, 10, 12, 10)
            tarjeta_layout.setSpacing(4)
            tarjeta_layout.addWidget(QLabel(titulo, objectName='confirmSummaryKey'))
            valor = QLabel('-', objectName='confirmSummaryValue')
            self.result_metric_values[clave] = valor
            tarjeta_layout.addWidget(valor)
            metricas.addWidget(tarjeta, 0, columna)
        layout.addLayout(metricas)

        self.result_status = QLabel('', objectName='confirmReadOnly')
        self.result_status.setWordWrap(True)
        layout.addWidget(self.result_status)

        pie = QHBoxLayout()
        pie.addStretch()
        self.result_finish = QPushButton(
            'Importar otro Excel', objectName='primaryButton'
        )
        self.result_finish.setMinimumHeight(38)
        self.result_finish.clicked.connect(self.reset)
        pie.addWidget(self.result_finish)
        layout.addLayout(pie)
        return page

    def _mostrar_paso(self, paso):
        self.header_block.setVisible(paso == 1)
        self.upload_page.setVisible(paso == 1)
        self.upload_actions.setVisible(paso == 1)
        self.preview_page.setVisible(paso == 2)
        self.stage3_stack.setVisible(paso == 3)
        self.stepper.set_step(paso)

    def _volver_paso_1(self):
        self._mostrar_paso(1)

    def _volver_paso_2(self):
        self._mostrar_paso(2)

    def _reset_vista_previa(self):
        self.validation_status.setText('Sin revisar')
        self.validation_status.setObjectName('warningChip')
        self.validation_status.style().unpolish(self.validation_status)
        self.validation_status.style().polish(self.validation_status)
        self.validation_lead.setText(
            'Líneas de venta y validación en una sola tabla. Desplázate horizontalmente '
            'para ver todas las columnas.'
        )
        for valor in self.preview_summary_values.values():
            valor.setText('-')
        self._set_confirm_status('')
        self.confirm_caption.setText(
            'Mostrando 0 de 0 líneas · Desplázate horizontalmente para ver más columnas'
        )
        self.confirm_button.setEnabled(False)
        self.confirm_button.setText('Continuar a confirmación')
        self.confirm_search.blockSignals(True)
        self.confirm_search.clear()
        self.confirm_search.blockSignals(False)
        self._comprobantes = ()
        self._comprobantes_filtrados = []
        self._errores_por_fila = {}
        self._errores_generales = []
        update_table(self.confirm_table, VENTAS_COLUMNS, ())
        self.confirm_table.actualizar_paginacion()
        self._reset_stage3()

    def _reset_stage3(self):
        self.stage3_stack.setCurrentWidget(self.confirmation_page)
        self.confirmation_chip.setText('Listo para confirmar')
        self.confirmation_lead.setText(
            'Revisa el resumen y los comprobantes validados antes de confirmar '
            'la importación.'
        )
        for valor in self.confirmation_summary_values.values():
            valor.setText('-')
        update_table(self.confirmation_table, CONFIRMACION_COLUMNS, ())
        self._set_stage3_status('Revisa el resumen antes de confirmar.')
        self.confirmation_caption.setText(
            '0 comprobante(s) validados antes de confirmar.'
        )
        self.stage3_back.setEnabled(True)
        self.stage3_save.setEnabled(False)
        self.stage3_save.setText('Confirmar')
        self.result_detail.clear()
        self.result_status.clear()
        for valor in self.result_metric_values.values():
            valor.setText('-')

    def _set_stage3_status(self, mensaje, error=False):
        object_name = 'validationError' if error else 'validationLead'
        self.confirmation_status.setObjectName(object_name)
        self.confirmation_status.setText(mensaje)
        self.confirmation_status.style().unpolish(self.confirmation_status)
        self.confirmation_status.style().polish(self.confirmation_status)

    def _set_confirm_status(self, mensaje, error=False):
        object_name = 'validationError' if error else 'validationLead'
        self.confirm_status.setObjectName(object_name)
        self.confirm_status.setText(mensaje)
        self.confirm_status.style().unpolish(self.confirm_status)
        self.confirm_status.style().polish(self.confirm_status)

    @staticmethod
    def _estado_visible(estado):
        return {'Válido': 'Listo', 'Error': 'Revisar'}.get(estado, estado)

    def _filtrar_comprobantes(self):
        termino = self.confirm_search.text().strip().casefold()
        self._comprobantes_filtrados = [
            vista for vista in self._comprobantes
            if not termino or termino in vista.ticket.casefold()
        ]
        filas = []
        for vista in self._comprobantes_filtrados:
            for detalle in vista.detalles:
                problemas = list(dict.fromkeys(
                    self._errores_por_fila.get(detalle.numero_fila, ())
                ))
                filas.append((
                    vista.ticket,
                    vista.fecha,
                    vista.hora,
                    vista.caja,
                    vista.cajero,
                    vista.metodo_pago,
                    detalle.numero_fila,
                    detalle.codigo,
                    detalle.producto,
                    detalle.categoria,
                    detalle.cantidad,
                    detalle.precio_unitario,
                    detalle.subtotal,
                    detalle.descuento,
                    detalle.total_linea,
                    self._estado_visible(detalle.estado),
                    '; '.join(problemas) if problemas else '-',
                ))
        for problema in self._errores_generales:
            filas.append((
                '-', '-', '-', '-', '-', '-', '-', '-', '-', '-',
                '-', '-', '-', '-', '-', 'Revisar', problema,
            ))
        update_table(self.confirm_table, VENTAS_COLUMNS, filas)
        self.confirm_table.actualizar_paginacion()
        self.confirm_caption.setText(
            f'Mostrando {len(filas)} de {sum(len(v.detalles) for v in self._comprobantes)} '
            'líneas · Desplázate horizontalmente para ver más columnas'
        )

    def _indexar_errores(self, reporte):
        self._errores_por_fila = {}
        self._errores_generales = []
        avisos = (
            [(aviso, False) for aviso in reporte.errores]
            + [(aviso, True) for aviso in reporte.advertencias]
        )
        for aviso, observacion in avisos:
            prefijo = 'Observación: ' if observacion else ''
            mensaje = f'{prefijo}{aviso.campo}: {aviso.problema}'
            destino = (
                self._errores_por_fila.setdefault(aviso.numero_fila, [])
                if aviso.numero_fila else self._errores_generales
            )
            if mensaje not in destino:
                destino.append(mensaje)

    @staticmethod
    def _mensaje_errores(reporte):
        if not reporte.errores:
            return ''
        detalles = []
        for aviso in reporte.errores[:3]:
            fila = f'Fila {aviso.numero_fila} · ' if aviso.numero_fila else ''
            valor = f' "{aviso.valor_original}"' if aviso.valor_original else ''
            detalles.append(f'{fila}{aviso.campo}:{valor} {aviso.problema}')
        if len(reporte.errores) > 3:
            detalles.append(f'+{len(reporte.errores) - 3} más')
        return (
            f'Validación con {len(reporte.errores)} error(es) bloqueante(s): '
            + '; '.join(detalles)
            + '. Vuelve a cargar un Excel corregido para continuar.'
        )

    @staticmethod
    def _mensaje_observaciones(reporte):
        cantidad = len(getattr(reporte, 'advertencias', ()))
        if not cantidad:
            return ''
        return (
            f'{cantidad} observación(es) de nombre/categoría no bloquean la '
            'importación y quedan registradas.'
        )

    def reset(self):
        self.archivo = None
        self.reporte = None
        self.preparado_para_guardar = None
        self.resultado_guardado = None
        self.data = None
        self.errors = []
        self._ultimo_fallo = ''
        self._ultimo_fallo_guardado = ''
        self._limpiar_error_validacion()
        self.details.set_data(None)
        self._mostrar_paso(1)
        self.validate_button.setEnabled(False)
        self.validate_button.setText('Continuar a validación')
        self.process_button.setEnabled(False)
        self.process_button.setVisible(False)
        self.full_button.setEnabled(False)
        self.full_button.setVisible(False)
        self.preview.setVisible(False)
        self.preview_caption.clear()
        self.footer_message.setText('Selecciona un Excel de ventas para comenzar.')
        self._reset_vista_previa()

    def choose_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            'Seleccionar Excel de ventas',
            '',
            FILE_FILTER,
        )
        if path:
            self.load_file(path)

    def load_file(self, path):
        archivo = self._validar_archivo(path)
        if archivo is None:
            return
        self.archivo = archivo
        self.reporte = None
        self.preparado_para_guardar = None
        self.resultado_guardado = None
        self.data = None
        self.errors = []
        self._ultimo_fallo_guardado = ''
        self._limpiar_error_validacion()
        self._reset_vista_previa()
        self.details.set_data(archivo)
        self._mostrar_paso(1)
        self.validate_button.setEnabled(True)
        self.validate_button.setText('Continuar a validación')
        self.process_button.setEnabled(False)
        self.full_button.setEnabled(False)
        self.preview.setVisible(False)
        self.preview_caption.clear()
        self.footer_message.setText(
            f'Archivo listo: {archivo.name}. Pulsa "Continuar a validación" '
            'para revisar su contenido.'
        )

    def _validar_archivo(self, path):
        candidate = Path(path)
        if candidate.suffix.lower() != '.xlsx':
            QMessageBox.warning(
                self,
                'Formato no permitido',
                'Solo se aceptan archivos .xlsx.',
            )
            return None

        try:
            stat = candidate.stat()
        except OSError as exc:
            QMessageBox.warning(self, 'No se pudo leer el archivo', str(exc))
            return None

        if stat.st_size == 0:
            QMessageBox.warning(
                self,
                'Archivo vacío',
                'El archivo seleccionado está vacío.',
            )
            return None
        if stat.st_size > MAX_FILE_BYTES:
            QMessageBox.warning(
                self,
                'Archivo demasiado grande',
                'El archivo supera el límite de 10 MB.',
            )
            return None

        workbook = None
        try:
            from openpyxl import load_workbook

            workbook = load_workbook(candidate, read_only=True, data_only=True)
            if not workbook.sheetnames:
                raise ValueError('El archivo no contiene hojas.')
        except Exception:
            QMessageBox.warning(
                self,
                'Archivo XLSX no válido',
                'No se pudo abrir el archivo; verifica que sea un Excel XLSX válido.',
            )
            return None
        finally:
            if workbook is not None:
                workbook.close()

        return ArchivoVentaSeleccionado(
            path=candidate,
            name=candidate.name,
            extension=candidate.suffix.lower(),
            size_bytes=stat.st_size,
            modified=datetime.fromtimestamp(stat.st_mtime),
        )

    def clear_file(self):
        self.reset()

    def validate_file(self):
        if self.archivo is None:
            return
        self._ultimo_fallo = ''
        self._limpiar_error_validacion()
        self.validate_button.setEnabled(False)
        self.footer_message.setText('Validando comprobantes y productos...')
        id_usuario = getattr(self.sesion, 'id_usuario', None)
        exito = self.controller.validar(self.archivo.path, id_usuario)
        self.validate_button.setEnabled(True)
        if not exito:
            self._mostrar_error_validacion(
                self._ultimo_fallo or 'Ocurrió un error inesperado.'
            )

    def _mostrar_error_validacion(self, mensaje):
        self.upload_error.setText(f'No se pudo validar el archivo: {mensaje}')
        self.upload_error.setVisible(True)
        self.footer_message.setText(
            'No se pudo validar el archivo. El detalle del error está arriba; '
            'corrige el problema y vuelve a intentarlo.'
        )
        self.validate_button.setEnabled(True)

    def _limpiar_error_validacion(self):
        self.upload_error.clear()
        self.upload_error.setVisible(False)

    def _fallo_validacion(self, mensaje):
        self._ultimo_fallo = str(mensaje or 'Error inesperado.')

    def _render_reporte(self, reporte):
        self.reporte = reporte
        resumen = self.servicio.construir_resumen(reporte)
        self._comprobantes = self.servicio.construir_comprobantes_vista_previa(reporte)
        valores = self.preview_summary_values
        valores['archivo'].setText(reporte.archivo.nombre or '-')
        valores['comprobantes'].setText(str(resumen.comprobantes))
        valores['lineas'].setText(str(resumen.lineas))
        valores['unidades'].setText(str(resumen.unidades))
        valores['total'].setText(f'S/ {resumen.total:.2f}')
        valores['fecha'].setText(resumen.fecha_rango)

        if reporte.es_valido:
            self.validation_status.setText('Listo')
            self.validation_status.setObjectName('goodChip')
            self.validation_lead.setText(
                f'Validación completada. {len(reporte.comprobantes)} comprobante(s) listos.'
            )
            observaciones = self._mensaje_observaciones(reporte)
            mensaje = 'Validación correcta. El archivo está listo para continuar.'
            if observaciones:
                mensaje = f'{mensaje} {observaciones}'
            self._set_confirm_status(mensaje)
            self.footer_message.setText(
                f'Validación correcta: {len(reporte.comprobantes)} comprobantes y '
                f'{reporte.correctas} líneas listas.'
                + (f' {observaciones}' if observaciones else '')
            )
        else:
            self.validation_status.setText('Pendiente')
            self.validation_status.setObjectName('warningChip')
            self.validation_lead.setText('Revisa los errores antes de continuar.')
            self._set_confirm_status(self._mensaje_errores(reporte), error=True)
            self.footer_message.setText(
                f'Validación con {reporte.total_errores} error(es) bloqueante(s). '
                'Corrige el Excel y vuelve a cargarlo.'
            )
        self.validation_status.style().unpolish(self.validation_status)
        self.validation_status.style().polish(self.validation_status)

        self.confirm_search.blockSignals(True)
        self.confirm_search.clear()
        self.confirm_search.blockSignals(False)
        self._indexar_errores(reporte)
        self._filtrar_comprobantes()
        self.confirm_button.setEnabled(reporte.es_valido and bool(self._comprobantes))
        self.confirm_button.setText('Continuar a confirmación')
        self._mostrar_paso(2)

    def _confirmar(self):
        if (
            self.reporte is None
            or not self.reporte.es_valido
            or not self._comprobantes
        ):
            self._set_confirm_status(
                self._mensaje_errores(self.reporte) if self.reporte else
                'No hay una validación disponible. Carga el archivo de nuevo.',
                error=True,
            )
            return
        resumen = self.servicio.construir_resumen(self.reporte)
        valores = self.confirmation_summary_values
        valores['archivo'].setText(self.reporte.archivo.nombre or '-')
        valores['comprobantes'].setText(str(resumen.comprobantes))
        valores['lineas'].setText(str(resumen.lineas))
        valores['unidades'].setText(str(resumen.unidades))
        valores['total'].setText(f'S/ {resumen.total:.2f}')
        valores['fecha'].setText(resumen.fecha_rango)
        filas = [
            (
                vista.ticket,
                vista.fecha,
                vista.hora,
                vista.caja,
                vista.cajero,
                vista.metodo_pago,
                str(vista.lineas),
                vista.total,
                self._estado_visible(vista.estado),
            )
            for vista in self._comprobantes
        ]
        update_table(self.confirmation_table, CONFIRMACION_COLUMNS, filas)
        self.confirmation_caption.setText(
            f'{len(self._comprobantes)} comprobante(s) validados antes de confirmar.'
        )
        observaciones = self._mensaje_observaciones(self.reporte)
        mensaje = (
            f'Revisa el resumen: {len(self.reporte.comprobantes)} comprobante(s) y '
            f'{self.reporte.correctas} línea(s) listas para confirmar.'
        )
        if observaciones:
            mensaje = f'{mensaje} {observaciones}'
        self._set_stage3_status(mensaje)
        self.stage3_back.setEnabled(True)
        self.stage3_save.setEnabled(True)
        self.stage3_save.setText('Confirmar')
        self.stage3_stack.setCurrentWidget(self.confirmation_page)
        self._mostrar_paso(3)

    def _guardar_ventas(self):
        if self.reporte is None or not self.reporte.es_valido:
            self._set_stage3_status(
                'No hay una validación disponible. Vuelve a cargar el archivo.',
                error=True,
            )
            return
        id_usuario = getattr(self.sesion, 'id_usuario', None)
        self._ultimo_fallo_guardado = ''
        self.stage3_save.setEnabled(False)
        self.stage3_save.setText('Confirmando...')
        self._set_stage3_status('Confirmando importación...')
        if not self.controller.guardar(self.reporte, id_usuario):
            self.stage3_save.setEnabled(True)
            self.stage3_save.setText('Confirmar')
            if not self._ultimo_fallo_guardado:
                self._set_stage3_status(
                    'No se pudo confirmar la importación. Vuelve a intentarlo.',
                    error=True,
                )

    def _guardado_exitoso(self, resultado):
        self.resultado_guardado = resultado
        self.preparado_para_guardar = self.reporte
        archivo = self.reporte.archivo.nombre if self.reporte else '-'
        self.result_detail.setText(
            f'Archivo: {archivo}\n'
            f'Importación: N.º {resultado.id_importacion}'
        )
        self.result_status.setText('Importación completada.')
        self.result_metric_values['comprobantes'].setText(str(resultado.ventas))
        self.result_metric_values['lineas'].setText(str(resultado.lineas))
        self.result_metric_values['pendientes'].setText(str(resultado.pendientes))
        self.result_metric_values['estado'].setText(resultado.estado)
        self.stage3_stack.setCurrentWidget(self.result_page)
        self._mostrar_paso(3)
        mensaje = (
            f'Guardado correcto: {resultado.ventas} comprobantes y '
            f'{resultado.lineas} líneas.'
        )
        if resultado.pendientes:
            mensaje += (
                f' {resultado.pendientes} línea(s) de producto quedaron pendientes '
                'para la comparación.'
            )
        self.footer_message.setText(mensaje)
        logging.getLogger(__name__).info(
            'Ventas guardadas: importación %s, %s comprobantes, %s líneas',
            resultado.id_importacion, resultado.ventas, resultado.lineas,
        )
        self.importacion_guardada.emit(resultado.id_importacion)

    def _fallo_guardado(self, mensaje):
        self._ultimo_fallo_guardado = str(mensaje or 'Error inesperado.')
        self.stage3_stack.setCurrentWidget(self.confirmation_page)
        self.stage3_save.setEnabled(True)
        self.stage3_save.setText('Confirmar')
        self._set_stage3_status(
            f'No se pudo confirmar la importación: {self._ultimo_fallo_guardado} '
            'Vuelve a revisar el resumen e inténtalo de nuevo.',
            error=True,
        )

    def process_file(self):
        return self._confirmar()
