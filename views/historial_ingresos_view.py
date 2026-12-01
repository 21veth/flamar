from decimal import Decimal

from PySide6.QtCore import QDate, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDateEdit,
    QDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListView,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from controllers.ingresos_inventario_controller import IngresosInventarioController
from views.app_theme import zeyver_stylesheet
from views.import_shared import IMPORT_STYLES


def _icono_editar():
    pixmap = QPixmap(20, 20)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setPen(QPen(QColor('#8b5e12'), 2))
    painter.setBrush(Qt.transparent)
    painter.drawLine(3, 17, 5, 12)
    painter.drawLine(5, 12, 13, 4)
    painter.drawLine(13, 4, 16, 7)
    painter.drawLine(16, 7, 8, 15)
    painter.drawLine(8, 15, 3, 17)
    painter.end()
    return QIcon(pixmap)


def _icono_borrar():
    pixmap = QPixmap(20, 20)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setPen(QPen(QColor('#b42318'), 2))
    painter.setBrush(Qt.transparent)
    painter.drawLine(4, 6, 16, 6)
    painter.drawLine(7, 6, 8, 4)
    painter.drawLine(12, 4, 13, 6)
    painter.drawLine(6, 6, 7, 17)
    painter.drawLine(14, 6, 13, 17)
    painter.drawLine(7, 17, 13, 17)
    painter.drawLine(8, 9, 8, 14)
    painter.drawLine(10, 9, 10, 14)
    painter.drawLine(12, 9, 12, 14)
    painter.end()
    return QIcon(pixmap)


def _icono_candado():
    pixmap = QPixmap(20, 20)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor('#4c5b76'), 2, Qt.SolidLine, Qt.RoundCap))
    painter.setBrush(Qt.transparent)
    painter.drawArc(QRectF(5, 2, 10, 11), 180 * 16, -180 * 16)
    painter.drawRect(4, 9, 12, 9)
    painter.drawEllipse(9, 12, 2, 2)
    painter.end()
    return QIcon(pixmap)


HISTORIAL_COLUMNS = (
    'N.º de ingreso',
    'Fecha de registro',
    'Proveedor',
    'Archivo',
    'Productos',
    'Unidades ingresadas',
    'Costo total',
    'Responsable',
    'Acciones',
)

DETALLE_COLUMNS = (
    'Fila',
    'Código',
    'Producto',
    'Marca',
    'Categoría',
    'Presentación',
    'Cantidad',
    'Unidad medida',
    'Precio compra',
    'Subtotal',
    'Precio venta',
    'Stock mínimo',
    'Fecha ingreso',
)

HISTORIAL_STYLES = zeyver_stylesheet('''
QFrame#supplierCard { background: white; border: 1px solid #dfe5ee; border-radius: 9px; }
QLabel#cardTitle { color: #09142f; font-size: 13px; font-weight: 800; }
QLabel#cardHint { color: #60708f; font-size: 10px; }
QTableWidget#supplierTable { background: white; color: #273754; border: none; border-radius: 0px; font-size: 10px; }
QTableWidget#supplierTable::item { border-bottom: 1px solid #e5eaf1; padding: 4px; }
QTableWidget#supplierTable QHeaderView::section { background: #f7f9fc; color: #12203a; border: none; border-bottom: 1px solid #dfe5ee; padding: 7px 5px; font-size: 10px; font-weight: 700; }
QLineEdit#supplierInput, QComboBox#supplierCombo, QDateEdit#supplierCombo { background: white; color: #263752; border: 1px solid #d4deea; border-radius: 6px; padding: 7px 9px; font-size: 10px; }
QComboBox#supplierCombo::drop-down { border: none; width: 22px; subcontrol-origin: padding; subcontrol-position: center right; }
QComboBox#supplierCombo QAbstractItemView { background: #ffffff; color: #263752; border: 1px solid #dfe5ee; border-radius: 6px; outline: 0; padding: 4px; selection-background-color: #ede9fe; selection-color: #5133f5; }
QComboBox#supplierCombo QAbstractItemView::item { padding: 6px 10px; min-height: 24px; border-radius: 4px; }
QPushButton#supplierSecondary { background: white; color: #5133f5; border: 1px solid #c9bcff; border-radius: 7px; padding: 8px 14px; font-size: 11px; font-weight: 700; }
QPushButton#supplierPrimary { background: #5133f5; color: white; border: 0; border-radius: 7px; padding: 9px 18px; font-size: 11px; font-weight: 700; }
QPushButton#historyMostrarButton, QPushButton#historyEditarButton, QPushButton#historyBorrarButton { background: #ffffff; border: 1px solid #dfe5ee; border-radius: 6px; padding: 2px; width: 27px; height: 25px; }
QPushButton#historyMostrarButton:hover { background: #f4f1ff; border-color: #c9bcff; }
QPushButton#historyEditarButton:hover { background: #fff8e6; border-color: #e5b657; }
QPushButton#historyBorrarButton:hover { background: #fff1f0; border-color: #f0a9a3; }
QPlainTextEdit#observacionEdit { background: #ffffff; color: #273754; border: 1px solid #d4deea; border-radius: 6px; padding: 8px; font-size: 11px; }
QLabel#goodChip { background: #e8f8f1; color: #087a51; border-radius: 6px; padding: 5px 8px; font-size: 10px; font-weight: 700; }
QLabel#miniLabel { color: #60708f; font-size: 9px; font-weight: 700; }
QLabel#miniValue { color: #09142f; font-size: 13px; font-weight: 800; }
''')

DETALLE_STYLES = zeyver_stylesheet('''
QDialog#IngresoHistorialDialog, QDialog#IngresoObservacionDialog, QDialog#ConfirmarBorradoIngresoDialog { background: #ffffff; color: #09142f; font-family: "Segoe UI"; }
QLabel#detalleTitulo { color: #09142f; font-size: 17px; font-weight: 800; }
QLabel#detalleSubtitulo { color: #60708f; font-size: 10px; }
QFrame#lockedChip { background: #eef2f8; border: 1px solid #dfe5ee; border-radius: 6px; }
QLabel#lockedText { color: #4c5b76; font-size: 10px; font-weight: 700; }
''')


def _texto(valor, defecto='-'):
    if valor is None or valor == '':
        return defecto
    if isinstance(valor, Decimal):
        return f'{valor:,.2f}'
    return str(valor)


def _money(valor):
    if valor is None:
        return 'S/ 0.00'
    if isinstance(valor, Decimal):
        return f'S/ {valor:,.2f}'
    try:
        return f'S/ {Decimal(str(valor)):,.2f}'
    except (TypeError, ValueError):
        return f'S/ {valor}'


def _item(valor, alineacion=Qt.AlignLeft):
    celda = QTableWidgetItem(str(valor))
    celda.setTextAlignment(Qt.AlignVCenter | alineacion)
    celda.setFlags(celda.flags() & ~Qt.ItemIsEditable)
    return celda


def _icono_ver():
    pixmap = QPixmap(20, 20)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor('#5133f5'), 1.6, Qt.SolidLine, Qt.RoundCap))
    painter.setBrush(Qt.NoBrush)
    painter.drawEllipse(QRectF(2, 6, 16, 8))
    painter.drawEllipse(QRectF(7, 8, 6, 4))
    painter.end()
    return QIcon(pixmap)


def _make_table(encabezados, altura, expandir=()):
    tabla = QTableWidget(0, len(encabezados), objectName='supplierTable')
    tabla.setHorizontalHeaderLabels(encabezados)
    tabla.verticalHeader().hide()
    tabla.setEditTriggers(QAbstractItemView.NoEditTriggers)
    tabla.setSelectionMode(QAbstractItemView.NoSelection)
    tabla.setSelectionBehavior(QAbstractItemView.SelectRows)
    tabla.setFocusPolicy(Qt.NoFocus)
    tabla.setShowGrid(False)
    tabla.setFrameShape(QFrame.NoFrame)
    tabla.setMinimumHeight(altura)
    tabla.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
    cabecera = tabla.horizontalHeader()
    cabecera.setMinimumSectionSize(70)
    for indice in range(len(encabezados)):
        modo = QHeaderView.Stretch if indice in expandir else QHeaderView.ResizeToContents
        cabecera.setSectionResizeMode(indice, modo)
    return tabla


def _estado_visible(estado):
    return {
        'completada': 'Completado',
        'completado': 'Completado',
        'fallida': 'Fallido',
        'con_errores': 'Con errores',
    }.get(estado or '', _texto(estado))


class HistorialIngresosView(QWidget):
    def __init__(self, controlador=None, parent=None, sesion=None):
        sesion = sesion or getattr(controlador, 'sesion', None)
        if sesion is not None:
            sesion.exigir('importar.inventario')
        super().__init__(parent, objectName='historialIngresos')
        self.setStyleSheet(IMPORT_STYLES + HISTORIAL_STYLES)
        self.controlador = controlador or IngresosInventarioController(sesion=sesion)
        self.sesion = sesion
        self.controlador.listado.connect(self._al_listar)
        self.controlador.detalle_consultado.connect(self._al_detalle)
        self.controlador.detalle_para_edicion.connect(self._al_detalle_para_editar)
        self.controlador.editada.connect(self._al_editada)
        self.controlador.eliminada.connect(self._al_eliminada)
        self.controlador.fallo.connect(self._al_fallo)
        self.ingresos = []
        self._construir()

    def _construir(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(10)

        tarjeta = QFrame(objectName='supplierCard')
        tarjeta_layout = QVBoxLayout(tarjeta)
        tarjeta_layout.setContentsMargins(13, 11, 13, 11)
        tarjeta_layout.setSpacing(8)

        cabecera = QHBoxLayout()
        cabecera.addWidget(
            QLabel('Historial de ingresos de inventario', objectName='cardTitle')
        )
        cabecera.addStretch()
        self.contador = QLabel('0 ingresos', objectName='cardHint')
        cabecera.addWidget(self.contador)
        tarjeta_layout.addLayout(cabecera)
        tarjeta_layout.addWidget(
            QLabel('Consulta la mercadería registrada anteriormente', objectName='cardHint')
        )

        filtros = QHBoxLayout()
        filtros.setSpacing(8)
        self.busqueda = QLineEdit(objectName='supplierInput')
        self.busqueda.setPlaceholderText('Buscar por proveedor o archivo')
        self.proveedor = QComboBox(objectName='supplierCombo')
        self.proveedor.setView(QListView())
        self.proveedor.addItem('Todos los proveedores')
        self.responsable = QComboBox(objectName='supplierCombo')
        self.responsable.setView(QListView())
        self.responsable.addItem('Todos los responsables')
        self.fecha = QDateEdit(objectName='supplierCombo')
        self.fecha.setCalendarPopup(True)
        self.fecha.setDisplayFormat('dd/MM/yyyy')
        self.fecha.setMinimumDate(QDate(2000, 1, 1))
        self.fecha.setSpecialValueText('Todas las fechas')
        self.fecha.setDate(self.fecha.minimumDate())
        self.actualizar = QPushButton('Actualizar', objectName='supplierSecondary')
        self.actualizar.clicked.connect(self.recargar)
        filtros.addWidget(self.busqueda, 2)
        filtros.addWidget(self.proveedor, 1)
        filtros.addWidget(self.responsable, 1)
        filtros.addWidget(self.fecha, 1)
        filtros.addWidget(self.actualizar)
        tarjeta_layout.addLayout(filtros)

        self.tabla = _make_table(HISTORIAL_COLUMNS, 320, (2, 3))
        tarjeta_layout.addWidget(self.tabla)
        layout.addWidget(tarjeta)

        self.estado_texto = QLabel('', objectName='cardHint')
        layout.addWidget(self.estado_texto)

        self.busqueda.textChanged.connect(self.recargar)
        self.proveedor.currentTextChanged.connect(self.recargar)
        self.responsable.currentTextChanged.connect(self.recargar)
        self.fecha.dateChanged.connect(self.recargar)

    def recargar(self):
        if self.sesion is not None:
            self.sesion.exigir('importar.inventario')
        self.estado_texto.setText('')
        self.controlador.listar(
            busqueda=self.busqueda.text(),
            proveedor=self._proveedor_filtro(),
            responsable=self._responsable_filtro(),
            fecha=self._fecha_filtro(),
        )

    def _proveedor_filtro(self):
        valor = self.proveedor.currentText()
        return '' if valor.startswith('Todos') else valor

    def _responsable_filtro(self):
        valor = self.responsable.currentText()
        return '' if valor.startswith('Todos') else valor

    def _fecha_filtro(self):
        if self.fecha.date() == self.fecha.minimumDate():
            return ''
        return self.fecha.date().toString('yyyy-MM-dd')

    def _sin_filtros(self):
        return (
            not self.busqueda.text().strip()
            and not self._proveedor_filtro()
            and not self._responsable_filtro()
            and not self._fecha_filtro()
        )

    def _al_listar(self, ingresos):
        self.ingresos = list(ingresos or [])
        if self._sin_filtros():
            self._actualizar_proveedores()
            self._actualizar_responsables()
        self.contador.setText(f'{len(self.ingresos)} ingreso(s)')
        self._llenar_tabla()
        if not self.ingresos:
            self.estado_texto.setText('No hay ingresos registrados.')

    def _actualizar_proveedores(self):
        anterior = self.proveedor.currentText()
        opciones = sorted({
            str(ingreso.proveedor)
            for ingreso in self.ingresos
            if getattr(ingreso, 'proveedor', None)
        })
        self.proveedor.blockSignals(True)
        self.proveedor.clear()
        self.proveedor.addItem('Todos los proveedores')
        self.proveedor.addItems(opciones)
        indice = self.proveedor.findText(anterior)
        self.proveedor.setCurrentIndex(indice if indice >= 0 else 0)
        self.proveedor.blockSignals(False)

    def _actualizar_responsables(self):
        anterior = self.responsable.currentText()
        opciones = sorted({
            str(ingreso.responsable)
            for ingreso in self.ingresos
            if getattr(ingreso, 'responsable', None)
        })
        self.responsable.blockSignals(True)
        self.responsable.clear()
        self.responsable.addItem('Todos los responsables')
        self.responsable.addItems(opciones)
        indice = self.responsable.findText(anterior)
        self.responsable.setCurrentIndex(indice if indice >= 0 else 0)
        self.responsable.blockSignals(False)

    def _llenar_tabla(self):
        self.tabla.setRowCount(len(self.ingresos))
        for fila_actual, ingreso in enumerate(self.ingresos):
            fecha = getattr(ingreso, 'creado_en', None)
            fecha_texto = (
                fecha.strftime('%d/%m/%Y')
                if hasattr(fecha, 'strftime') else _texto(fecha)
            )
            valores = (
                f"#{getattr(ingreso, 'id_ingreso', '-')}",
                fecha_texto,
                _texto(getattr(ingreso, 'proveedor', None)),
                _texto(getattr(ingreso, 'archivo', None)),
                _texto(getattr(ingreso, 'productos', 0), '0'),
                _texto(getattr(ingreso, 'unidades', 0), '0'),
                _money(getattr(ingreso, 'costo_total', None)),
                _texto(getattr(ingreso, 'responsable', None)),
            )
            for columna, valor in enumerate(valores):
                alineacion = Qt.AlignLeft if columna in (2, 3) else Qt.AlignCenter
                self.tabla.setItem(fila_actual, columna, _item(valor, alineacion))
            acciones = QWidget()
            disposicion = QHBoxLayout(acciones)
            disposicion.setContentsMargins(2, 0, 2, 0)
            disposicion.setSpacing(4)
            for nombre, icono, tooltip, funcion in (
                ('Mostrar', _icono_ver(), 'Ver detalle', self._ver),
                ('Editar', _icono_editar(), 'Editar observación', self._editar),
                ('Borrar', _icono_borrar(), 'Borrar ingreso', self._borrar),
            ):
                if nombre != 'Mostrar' and self.sesion is not None and not self.sesion.puede('importar.inventario', 'gestionar'):
                    continue
                boton = QPushButton(objectName=f'history{nombre}Button')
                boton.setIcon(icono)
                boton.setToolTip(tooltip)
                boton.clicked.connect(
                    lambda checked=False, fila=fila_actual, accion=funcion: accion(fila)
                )
                disposicion.addWidget(boton)
            self.tabla.setCellWidget(fila_actual, 8, acciones)
        self.tabla.resizeRowsToContents()

    def _ver(self, indice):
        if self.sesion is not None:
            self.sesion.exigir('importar.inventario')
        try:
            ingreso = self.ingresos[indice]
        except IndexError:
            return
        self.controlador.obtener_detalle(ingreso.id_ingreso)

    def _id_usuario(self):
        return getattr(self.sesion, 'id_usuario', None)

    def _editar(self, indice):
        if self.sesion is not None:
            self.sesion.exigir('importar.inventario', 'gestionar')
        try:
            ingreso = self.ingresos[indice]
        except IndexError:
            return
        self.controlador.obtener_detalle_para_edicion(ingreso.id_ingreso)

    def _borrar(self, indice):
        if self.sesion is not None:
            self.sesion.exigir('importar.inventario', 'gestionar')
        try:
            ingreso = self.ingresos[indice]
        except IndexError:
            return
        if confirmar_borrado_ingreso(
            f'ingreso N.º {ingreso.id_ingreso}', parent=self.window() or self
        ):
            self.controlador.eliminar_ingreso(ingreso.id_ingreso, self._id_usuario())

    def _al_editada(self, id_ingreso):
        if not id_ingreso:
            self.estado_texto.setText('No se pudo editar la observación.')
            return
        self.recargar()
        self.estado_texto.setText(
            f'Observación del ingreso #{id_ingreso} actualizada.'
        )

    def _al_eliminada(self, id_ingreso):
        if not id_ingreso:
            self.estado_texto.setText('No se pudo borrar el ingreso.')
            return
        self.recargar()
        self.estado_texto.setText(
            f'Ingreso #{id_ingreso} eliminado; el Excel se conservó.'
        )

    def _al_detalle(self, detalle):
        if detalle is None:
            self.estado_texto.setText('No se pudo abrir el detalle del ingreso.')
            return
        dialogo = IngresoHistorialDialog(detalle, parent=self.window() or self)
        dialogo.exec()

    def _al_detalle_para_editar(self, detalle):
        if detalle is None:
            self.estado_texto.setText('No se pudo abrir la edición del ingreso.')
            return
        dialogo = IngresoObservacionDialog(detalle, parent=self.window() or self)

        def guardar(texto):
            self.controlador.editar_observacion(
                detalle.id_ingreso, texto, self._id_usuario()
            )

        dialogo.guardada.connect(guardar)
        dialogo.exec()

    def _al_fallo(self, mensaje):
        self.estado_texto.setText(f'No se pudo cargar el historial: {mensaje}')


def confirmar_borrado_ingreso(nombre, parent=None):
    dialogo = QDialog(parent, objectName='ConfirmarBorradoIngresoDialog')
    dialogo.setWindowTitle('Borrar ingreso')
    dialogo.setModal(True)
    dialogo.setStyleSheet(IMPORT_STYLES + HISTORIAL_STYLES + DETALLE_STYLES)
    dialogo.resize(460, 190)
    contenido = QVBoxLayout(dialogo)
    contenido.setContentsMargins(20, 18, 20, 18)
    contenido.setSpacing(12)
    contenido.addWidget(QLabel(f'¿Borrar {nombre}?', objectName='cardTitle'))
    contenido.addWidget(QLabel(
        'Se eliminará solo el ingreso y su detalle. Los Excel, importaciones y '
        'errores se conservarán y podrás volver a subir el archivo.',
        objectName='cardHint',
    ))
    botones = QHBoxLayout()
    botones.addStretch()
    cancelar = QPushButton('Cancelar', objectName='supplierSecondary')
    cancelar.clicked.connect(dialogo.reject)
    botones.addWidget(cancelar)
    confirmar = QPushButton('Sí, borrar', objectName='supplierPrimary')
    confirmar.setStyleSheet('background: #b42318;')
    confirmar.clicked.connect(dialogo.accept)
    botones.addWidget(confirmar)
    contenido.addLayout(botones)
    return dialogo.exec() == QDialog.Accepted


def _armar_detalle(layout, ingreso, observacion_widget=None, chip_widget=None):
    layout.addWidget(QLabel(
        f'Ingreso N.º {ingreso.id_ingreso:03d} — {ingreso.proveedor}',
        objectName='detalleTitulo',
    ))
    if chip_widget is not None:
        layout.addWidget(chip_widget)
    fecha = getattr(ingreso, 'creado_en', None)
    fecha_texto = (
        fecha.strftime('%d/%m/%Y %H:%M')
        if hasattr(fecha, 'strftime') else _texto(fecha)
    )
    layout.addWidget(QLabel(
        f'{ingreso.archivo} · Registrado: {fecha_texto} · '
        f'Responsable: {_texto(getattr(ingreso, "responsable", None))} · '
        f'Estado: {_estado_visible(getattr(ingreso, "estado", None))}',
        objectName='detalleSubtitulo',
    ))
    if observacion_widget is None:
        layout.addWidget(QLabel(
            f'Observación: {_texto(getattr(ingreso, "observacion", None), "Sin observación.")}',
            objectName='detalleSubtitulo',
        ))
    else:
        layout.addWidget(QLabel('Observación editable', objectName='lockedText'))
        layout.addWidget(observacion_widget)

    resumen = QFrame(objectName='supplierCard')
    resumen_layout = QHBoxLayout(resumen)
    resumen_layout.setContentsMargins(14, 12, 14, 12)
    resumen_layout.setSpacing(14)
    for titulo, valor in (
        ('Productos distintos', _texto(ingreso.numero_productos, '0')),
        ('Unidades ingresadas', _texto(ingreso.total_unidades, '0')),
        ('Costo total', _money(getattr(ingreso, 'costo_total', None))),
        ('Estado', _estado_visible(getattr(ingreso, 'estado', None))),
    ):
        bloque = QVBoxLayout()
        bloque.setSpacing(2)
        bloque.addWidget(QLabel(titulo, objectName='miniLabel'))
        bloque.addWidget(QLabel(valor, objectName='miniValue'))
        resumen_layout.addLayout(bloque, 1)
    layout.addWidget(resumen)

    tabla = _make_table(DETALLE_COLUMNS, 300, (2,))
    tabla.setRowCount(len(ingreso.filas))
    for fila_actual, fila in enumerate(ingreso.filas):
        fecha_ingreso = (
            fila.fecha_ingreso.strftime('%d/%m/%Y')
            if hasattr(fila.fecha_ingreso, 'strftime')
            else _texto(fila.fecha_ingreso)
        )
        valores = (
            fila.numero_fila,
            _texto(fila.codigo),
            _texto(fila.producto),
            _texto(fila.marca),
            _texto(fila.categoria),
            _texto(fila.presentacion),
            fila.cantidad,
            _texto(fila.unidad_medida),
            _money(fila.precio_compra),
            _money(fila.subtotal),
            _money(fila.precio_venta),
            fila.stock_minimo,
            fecha_ingreso,
        )
        for columna, valor in enumerate(valores):
            alineacion = Qt.AlignLeft if columna in (1, 2, 3, 4, 5) else Qt.AlignCenter
            tabla.setItem(fila_actual, columna, _item(valor, alineacion))
    layout.addWidget(tabla, 1)
    return tabla


class IngresoObservacionDialog(QDialog):
    guardada = Signal(str)

    def __init__(self, ingreso, parent=None):
        super().__init__(parent, objectName='IngresoObservacionDialog')
        self.ingreso = ingreso
        self.setModal(True)
        self.setWindowTitle(
            f'Editar observación del ingreso N.º {ingreso.id_ingreso}'
        )
        self.setStyleSheet(IMPORT_STYLES + HISTORIAL_STYLES + DETALLE_STYLES)
        self.resize(1180, 700)
        self.setMinimumSize(980, 540)

        contenido = QVBoxLayout(self)
        contenido.setContentsMargins(18, 16, 18, 16)
        contenido.setSpacing(10)

        bloqueo = QFrame(objectName='lockedChip')
        bloqueo_layout = QHBoxLayout(bloqueo)
        bloqueo_layout.setContentsMargins(6, 4, 6, 4)
        bloqueo_layout.setSpacing(6)
        icono = QLabel()
        icono.setPixmap(_icono_candado().pixmap(14, 14))
        bloqueo_layout.addWidget(icono)
        bloqueo_layout.addWidget(QLabel(
            'Solo lectura: Excel, productos y precios no se editan',
            objectName='lockedText',
        ))
        bloqueo_layout.addStretch()

        self.texto = QPlainTextEdit(
            getattr(ingreso, 'observacion', '') or '', objectName='observacionEdit'
        )
        self.texto.setPlaceholderText('Escribe una observación opcional')
        self.tabla = _armar_detalle(
            contenido, ingreso, observacion_widget=self.texto,
            chip_widget=bloqueo,
        )

        pie = QHBoxLayout()
        pie.addStretch()
        cancelar = QPushButton('Cancelar', objectName='supplierSecondary')
        cancelar.clicked.connect(self.reject)
        pie.addWidget(cancelar)
        guardar = QPushButton('Guardar', objectName='supplierPrimary')
        guardar.clicked.connect(self._guardar)
        pie.addWidget(guardar)
        contenido.addLayout(pie)
        self.texto.setFocus()

    def _guardar(self):
        self.guardada.emit(self.texto.toPlainText().strip())
        self.accept()


class IngresoHistorialDialog(QDialog):
    def __init__(self, ingreso, parent=None):
        super().__init__(parent, objectName='IngresoHistorialDialog')
        self.setModal(True)
        self.setWindowTitle(f'Detalle del ingreso N.º {ingreso.id_ingreso}')
        self.setStyleSheet(IMPORT_STYLES + HISTORIAL_STYLES + DETALLE_STYLES)
        self.resize(1180, 640)
        self.setMinimumSize(980, 540)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)
        self.tabla = _armar_detalle(layout, ingreso)

        pie = QHBoxLayout()
        pie.addStretch()
        cerrar = QPushButton('Cerrar', objectName='supplierPrimary')
        cerrar.clicked.connect(self.accept)
        pie.addWidget(cerrar)
        layout.addLayout(pie)


__all__ = [
    'HistorialIngresosView',
    'IngresoHistorialDialog',
    'IngresoObservacionDialog',
    'confirmar_borrado_ingreso',
]
