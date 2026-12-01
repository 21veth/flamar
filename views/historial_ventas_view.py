"""Historial de importaciones de ventas y vistas de detalle."""

from decimal import Decimal

from PySide6.QtCore import QDate, QRectF, Qt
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
    QListView,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from controllers.ventas_historial_controller import VentasHistorialController
from views.app_theme import zeyver_stylesheet
from views.import_shared import IMPORT_STYLES


HISTORIAL_COLUMNS = (
    'N.º',
    'Fecha de registro',
    'Archivo',
    'Comprobantes',
    'Líneas',
    'Unidades',
    'Total vendido',
    'Responsable',
    'Acciones',
)
DETALLE_COLUMNS = (
    'Comprobante',
    'Fecha',
    'Hora',
    'Caja',
    'Cajero',
    'Medio de pago',
    'Línea',
    'Código',
    'Producto',
    'Categoría',
    'Cantidad',
    'Precio unitario',
    'Descuento',
    'Total',
)

HISTORIAL_STYLES = zeyver_stylesheet('''
QFrame#salesHistoryCard { background: white; border: 1px solid #dfe5ee; border-radius: 9px; }
QLabel#salesHistoryTitle { color: #09142f; font-size: 13px; font-weight: 800; }
QLabel#salesHistoryHint { color: #60708f; font-size: 10px; }
QLineEdit#salesHistoryInput, QDateEdit#salesHistoryDate { background: white; color: #263752; border: 1px solid #d4deea; border-radius: 6px; padding: 7px 9px; font-size: 10px; }
QTableWidget#salesHistoryTable { background: white; color: #273754; border: none; font-size: 10px; }
QTableWidget#salesHistoryTable::item { border-bottom: 1px solid #e5eaf1; padding: 4px; }
QTableWidget#salesHistoryTable QHeaderView::section { background: #f7f9fc; color: #12203a; border: none; border-bottom: 1px solid #dfe5ee; padding: 7px 5px; font-size: 10px; font-weight: 700; }
QPushButton#historyMostrarButton, QPushButton#historyEditarButton, QPushButton#historyBorrarButton { background: #ffffff; border: 1px solid #dfe5ee; border-radius: 6px; padding: 2px; width: 27px; height: 25px; }
QPushButton#historyMostrarButton:hover { background: #f4f1ff; border-color: #c9bcff; }
QPushButton#historyEditarButton:hover { background: #fff8e6; border-color: #e5b657; }
QPushButton#historyBorrarButton:hover { background: #fff1f0; border-color: #f0a9a3; }
QPlainTextEdit#salesHistoryNote { background: white; color: #273754; border: 1px solid #d4deea; border-radius: 6px; padding: 8px; font-size: 11px; }
''')

DETALLE_STYLES = zeyver_stylesheet('''
QDialog#DetalleImportacionVentaDialog, QDialog#EditarObservacionVentaDialog, QDialog#ConfirmarBorradoVentaDialog { background: #ffffff; color: #09142f; font-family: "Segoe UI"; }
''')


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


def _texto(valor, defecto='-'):
    return defecto if valor is None or valor == '' else str(valor)


def _dinero(valor):
    cantidad = Decimal(str(valor or 0))
    return f'S/ {cantidad:,.2f}'


def _item(valor, alineacion=Qt.AlignCenter):
    celda = QTableWidgetItem(str(valor))
    celda.setTextAlignment(Qt.AlignVCenter | alineacion)
    celda.setFlags(celda.flags() & ~Qt.ItemIsEditable)
    return celda


def _tabla(encabezados, altura, expandir=()):
    tabla = QTableWidget(0, len(encabezados), objectName='salesHistoryTable')
    tabla.setHorizontalHeaderLabels(encabezados)
    tabla.verticalHeader().hide()
    tabla.setEditTriggers(QAbstractItemView.NoEditTriggers)
    tabla.setSelectionMode(QAbstractItemView.NoSelection)
    tabla.setFocusPolicy(Qt.NoFocus)
    tabla.setShowGrid(False)
    tabla.setFrameShape(QFrame.NoFrame)
    tabla.setMinimumHeight(altura)
    tabla.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
    cabecera = tabla.horizontalHeader()
    cabecera.setMinimumSectionSize(65)
    for indice in range(len(encabezados)):
        modo = QHeaderView.Stretch if indice in expandir else QHeaderView.ResizeToContents
        cabecera.setSectionResizeMode(indice, modo)
    return tabla


class HistorialVentasView(QWidget):
    def __init__(self, controlador=None, parent=None, sesion=None):
        super().__init__(parent, objectName='historialVentas')
        self.setStyleSheet(IMPORT_STYLES + HISTORIAL_STYLES)
        self.controlador = controlador or VentasHistorialController(
            _ServicioNoConfigurado()
        )
        self.sesion = sesion
        self.importaciones = []
        self.controlador.listado.connect(self._al_listar)
        self.controlador.detalle_consultado.connect(self._al_detalle)
        self.controlador.editada.connect(self._al_editada)
        self.controlador.eliminada.connect(self._al_eliminada)
        self.controlador.fallo.connect(self._al_fallo)
        self._construir()

    def _construir(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(8)

        tarjeta = QFrame(objectName='salesHistoryCard')
        tarjeta_layout = QVBoxLayout(tarjeta)
        tarjeta_layout.setContentsMargins(13, 11, 13, 11)
        tarjeta_layout.setSpacing(8)

        cabecera = QHBoxLayout()
        cabecera.addWidget(QLabel(
            'Historial de ventas', objectName='salesHistoryTitle'
        ))
        cabecera.addStretch()
        self.contador = QLabel('0 importaciones', objectName='salesHistoryHint')
        cabecera.addWidget(self.contador)
        tarjeta_layout.addLayout(cabecera)
        tarjeta_layout.addWidget(QLabel(
            'Revisa los comprobantes, agrega observaciones o elimina una importación.',
            objectName='salesHistoryHint',
        ))

        filtros = QHBoxLayout()
        filtros.setSpacing(8)
        self.busqueda = QLineEdit(objectName='salesHistoryInput')
        self.busqueda.setPlaceholderText('Buscar por archivo, comprobante o cajero')
        self.responsable = QComboBox(objectName='salesHistoryInput')
        self.responsable.setView(QListView())
        self.responsable.addItem('Todos los responsables')
        self.fecha = QDateEdit(objectName='salesHistoryDate')
        self.fecha.setCalendarPopup(True)
        self.fecha.setDisplayFormat('dd/MM/yyyy')
        self.fecha.setMinimumDate(QDate(2000, 1, 1))
        self.fecha.setSpecialValueText('Todas las fechas')
        self.fecha.setDate(self.fecha.minimumDate())
        self.actualizar = QPushButton('Actualizar', objectName='secondaryButton')
        self.actualizar.clicked.connect(self.recargar)
        filtros.addWidget(self.busqueda, 2)
        filtros.addWidget(self.responsable, 1)
        filtros.addWidget(self.fecha, 1)
        filtros.addWidget(self.actualizar)
        tarjeta_layout.addLayout(filtros)

        self.tabla = _tabla(HISTORIAL_COLUMNS, 320, (2, 7))
        tarjeta_layout.addWidget(self.tabla)
        layout.addWidget(tarjeta)
        self.estado_texto = QLabel('', objectName='salesHistoryHint')
        self.estado_texto.setWordWrap(True)
        layout.addWidget(self.estado_texto)

        self.busqueda.textChanged.connect(self.recargar)
        self.responsable.currentTextChanged.connect(self.recargar)
        self.fecha.dateChanged.connect(self.recargar)

    def _id_usuario(self):
        return getattr(self.sesion, 'id_usuario', None)

    def _responsable_filtro(self):
        valor = self.responsable.currentText()
        if valor == 'Todos los responsables':
            return ''
        return valor

    def _fecha_filtro(self):
        if self.fecha.date() == self.fecha.minimumDate():
            return ''
        return self.fecha.date().toString('yyyy-MM-dd')

    def _sin_filtros(self):
        return (
            not self.busqueda.text().strip()
            and not self._responsable_filtro()
            and not self._fecha_filtro()
        )

    def _actualizar_responsables(self):
        anterior = self.responsable.currentText()
        opciones = sorted({
            str(registro.responsable)
            for registro in self.importaciones
            if getattr(registro, 'responsable', None)
        })
        self.responsable.blockSignals(True)
        self.responsable.clear()
        self.responsable.addItem('Todos los responsables')
        self.responsable.addItems(opciones)
        indice = self.responsable.findText(anterior)
        self.responsable.setCurrentIndex(indice if indice >= 0 else 0)
        self.responsable.blockSignals(False)

    def recargar(self):
        self.estado_texto.clear()
        self.controlador.listar(
            self._id_usuario(), self.busqueda.text(),
            self._responsable_filtro(), self._fecha_filtro()
        )

    def _al_listar(self, importaciones):
        self.importaciones = list(importaciones or ())
        if self._sin_filtros():
            self._actualizar_responsables()
        self.contador.setText(f'{len(self.importaciones)} importación(es)')
        self.tabla.setRowCount(len(self.importaciones))
        for fila, registro in enumerate(self.importaciones):
            fecha = getattr(registro, 'fecha_importacion', None)
            fecha_texto = (
                fecha.strftime('%d/%m/%Y %H:%M')
                if hasattr(fecha, 'strftime') else _texto(fecha)
            )
            valores = (
                f'#{registro.id_importacion}',
                fecha_texto,
                _texto(registro.archivo),
                registro.comprobantes,
                registro.lineas,
                registro.unidades,
                _dinero(registro.total),
                _texto(registro.responsable),
            )
            for columna, valor in enumerate(valores):
                alineacion = Qt.AlignLeft if columna in (2, 7) else Qt.AlignCenter
                self.tabla.setItem(fila, columna, _item(valor, alineacion))
            acciones = QWidget()
            acciones_layout = QHBoxLayout(acciones)
            acciones_layout.setContentsMargins(2, 0, 2, 0)
            acciones_layout.setSpacing(4)
            for icono, nombre, tooltip, accion in (
                (_icono_ver(), 'historyMostrarButton', 'Ver detalle', self._ver),
                (_icono_editar(), 'historyEditarButton', 'Editar observación', self._editar),
                (_icono_borrar(), 'historyBorrarButton', 'Eliminar importación', self._eliminar),
            ):
                boton = QPushButton(objectName=nombre)
                boton.setIcon(icono)
                boton.setToolTip(tooltip)
                boton.clicked.connect(
                    lambda checked=False, indice=fila, funcion=accion: funcion(indice)
                )
                acciones_layout.addWidget(boton)
            self.tabla.setCellWidget(fila, 8, acciones)
        self.tabla.resizeRowsToContents()
        if not self.importaciones:
            self.estado_texto.setText('No hay importaciones de ventas registradas.')

    def _seleccion(self, indice):
        return self.importaciones[indice] if 0 <= indice < len(self.importaciones) else None

    def _ver(self, indice):
        registro = self._seleccion(indice)
        if registro is not None:
            self.controlador.obtener_detalle(registro.id_importacion, self._id_usuario())

    def _editar(self, indice):
        registro = self._seleccion(indice)
        if registro is None:
            return
        dialogo = EditarObservacionVentaDialog(registro, self.window() or self)
        if dialogo.exec() == QDialog.DialogCode.Accepted:
            self.controlador.editar_observacion(
                registro.id_importacion,
                dialogo.observacion,
                self._id_usuario(),
            )

    def _eliminar(self, indice):
        registro = self._seleccion(indice)
        if registro is None:
            return
        if confirmar_borrado_ventas(registro.archivo, self.window() or self):
            self.controlador.eliminar_importacion(
                registro.id_importacion, self._id_usuario()
            )

    def _al_detalle(self, detalle):
        if detalle is None:
            self.estado_texto.setText('No se pudo encontrar el detalle de la importación.')
            return
        dialogo = DetalleImportacionVentaDialog(detalle, self.window() or self)
        dialogo.exec()

    def _al_editada(self, id_importacion):
        if not id_importacion:
            self.estado_texto.setText('No se pudo guardar la observación.')
            return
        self.recargar()
        self.estado_texto.setText(
            f'Observación de la importación #{id_importacion} actualizada.'
        )

    def _al_eliminada(self, id_importacion):
        if not id_importacion:
            self.estado_texto.setText('No se pudo eliminar la importación.')
            return
        self.recargar()
        self.estado_texto.setText(
            f'Importación #{id_importacion} eliminada del historial de ventas.'
        )

    def _al_fallo(self, mensaje):
        self.estado_texto.setText(f'No se pudo completar la operación: {mensaje}')


class EditarObservacionVentaDialog(QDialog):
    def __init__(self, importacion, parent=None):
        super().__init__(parent, objectName='EditarObservacionVentaDialog')
        self.setWindowTitle(f'Editar observación · Importación #{importacion.id_importacion}')
        self.setModal(True)
        self.setStyleSheet(IMPORT_STYLES + HISTORIAL_STYLES + DETALLE_STYLES)
        self.resize(500, 300)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)
        layout.addWidget(QLabel(
            f'{importacion.archivo} · {importacion.comprobantes} comprobante(s) · '
            f'{_dinero(importacion.total)}',
            objectName='salesHistoryTitle',
        ))
        layout.addWidget(QLabel(
            'Los datos del Excel y de los comprobantes se conservan sin cambios.',
            objectName='salesHistoryHint',
        ))
        self.texto = QPlainTextEdit(
            importacion.observacion or '', objectName='salesHistoryNote'
        )
        self.texto.setPlaceholderText('Escribe una observación opcional')
        layout.addWidget(self.texto, 1)
        botones = QHBoxLayout()
        botones.addStretch()
        cancelar = QPushButton('Cancelar', objectName='secondaryButton')
        cancelar.clicked.connect(self.reject)
        guardar = QPushButton('Guardar', objectName='primaryButton')
        guardar.clicked.connect(self.accept)
        botones.addWidget(cancelar)
        botones.addWidget(guardar)
        layout.addLayout(botones)

    @property
    def observacion(self):
        return self.texto.toPlainText().strip()


class DetalleImportacionVentaDialog(QDialog):
    def __init__(self, importacion, parent=None):
        super().__init__(parent, objectName='DetalleImportacionVentaDialog')
        self.setWindowTitle(f'Detalle de ventas · Importación #{importacion.id_importacion}')
        self.setModal(True)
        self.setStyleSheet(IMPORT_STYLES + HISTORIAL_STYLES + DETALLE_STYLES)
        self.resize(1280, 640)
        self.setMinimumSize(980, 500)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(9)
        layout.addWidget(QLabel(
            f'{importacion.archivo} · {importacion.comprobantes} comprobante(s) · '
            f'{importacion.lineas} línea(s) · {importacion.unidades} unidad(es) · '
            f'{_dinero(importacion.total)}',
            objectName='salesHistoryTitle',
        ))
        layout.addWidget(QLabel(
            f'Responsable: {_texto(importacion.responsable)} · '
            f'Observación: {_texto(importacion.observacion, "Sin observación.")}',
            objectName='salesHistoryHint',
        ))
        self.tabla = _tabla(DETALLE_COLUMNS, 420)
        self.tabla.setRowCount(len(importacion.detalle))
        for fila, linea in enumerate(importacion.detalle):
            valores = (
                linea.ticket,
                linea.fecha.strftime('%d/%m/%Y'),
                linea.hora.strftime('%H:%M:%S'),
                linea.caja,
                linea.cajero,
                linea.metodo_pago,
                linea.numero_linea,
                linea.codigo,
                linea.producto,
                linea.categoria or '-',
                linea.cantidad,
                _dinero(linea.precio_unitario),
                _dinero(linea.descuento),
                _dinero(linea.total),
            )
            for columna, valor in enumerate(valores):
                alineacion = Qt.AlignLeft if columna in (0, 3, 4, 5, 7, 8, 9) else Qt.AlignCenter
                self.tabla.setItem(fila, columna, _item(valor, alineacion))
        layout.addWidget(self.tabla, 1)
        cerrar = QPushButton('Cerrar', objectName='primaryButton')
        cerrar.clicked.connect(self.accept)
        pie = QHBoxLayout()
        pie.addStretch()
        pie.addWidget(cerrar)
        layout.addLayout(pie)


def confirmar_borrado_ventas(archivo, parent=None):
    dialogo = QDialog(parent, objectName='ConfirmarBorradoVentaDialog')
    dialogo.setWindowTitle('Eliminar importación de ventas')
    dialogo.setModal(True)
    dialogo.setStyleSheet(IMPORT_STYLES + HISTORIAL_STYLES + DETALLE_STYLES)
    dialogo.resize(460, 190)
    contenido = QVBoxLayout(dialogo)
    contenido.setContentsMargins(20, 18, 20, 18)
    contenido.setSpacing(12)
    contenido.addWidget(QLabel(
        f'¿Eliminar la importación "{archivo}"?', objectName='salesHistoryTitle'
    ))
    contenido.addWidget(QLabel(
        'Las ventas dejarán de aparecer en el historial y en los análisis. '
        'El registro del archivo se conservará y podrás volver a importarlo.',
        objectName='salesHistoryHint',
    ))
    botones = QHBoxLayout()
    botones.addStretch()
    cancelar = QPushButton('Cancelar', objectName='secondaryButton')
    cancelar.clicked.connect(dialogo.reject)
    botones.addWidget(cancelar)
    confirmar = QPushButton('Sí, eliminar', objectName='primaryButton')
    confirmar.clicked.connect(dialogo.accept)
    botones.addWidget(confirmar)
    contenido.addLayout(botones)
    return dialogo.exec() == QDialog.Accepted


class _ServicioNoConfigurado:
    def listar_historial(self, *_):
        raise RuntimeError('No se configuró el servicio de ventas.')

    def obtener_historial(self, *_):
        raise RuntimeError('No se configuró el servicio de ventas.')

    def editar_observacion(self, *_):
        raise RuntimeError('No se configuró el servicio de ventas.')

    def eliminar_importacion(self, *_):
        raise RuntimeError('No se configuró el servicio de ventas.')


__all__ = [
    'HISTORIAL_COLUMNS',
    'DETALLE_COLUMNS',
    'HistorialVentasView',
    'DetalleImportacionVentaDialog',
    'EditarObservacionVentaDialog',
    'confirmar_borrado_ventas',
]
