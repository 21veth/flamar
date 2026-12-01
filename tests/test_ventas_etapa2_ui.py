import os
from datetime import date, time
from decimal import Decimal
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from openpyxl import Workbook
from PySide6.QtWidgets import QApplication

from models.importacion_venta import (
    ArchivoVenta,
    AvisoVenta,
    ComprobanteVenta,
    LineaVenta,
    ReporteValidacionVenta,
    ResultadoGuardadoVenta,
)
from services.importacion_ventas_service import COLUMNS, ImportacionVentasService
from views import import_sales_view as modulo_sales
from views.import_sales_view import SalesImportTab


class ServicioVentaFalso:
    def __init__(self, reporte, resultado=None, error=None):
        self.reporte = reporte
        self.resultado = resultado or ResultadoGuardadoVenta(77, 1, 1, 0)
        self.error = error
        self.guardados = []

    def validar(self, _ruta, _id_usuario=None):
        if self.error:
            raise RuntimeError(self.error)
        return self.reporte

    def construir_resumen(self, reporte):
        return ImportacionVentasService.construir_resumen(reporte)

    def construir_comprobantes_vista_previa(self, reporte):
        return ImportacionVentasService.construir_comprobantes_vista_previa(reporte)

    def confirmar_y_guardar(self, reporte, id_usuario=None):
        self.guardados.append((reporte, id_usuario))
        return self.resultado


def _linea(ticket, fila=2, estado='Válido', precio='10.00'):
    precio_dec = Decimal(precio)
    return LineaVenta(
        numero_fila=fila,
        comprobante=ticket,
        fecha=date(2026, 11, 25),
        hora=time(14, 35, 12),
        caja='Caja 01',
        cajero='Ana',
        metodo_pago='Efectivo',
        codigo='ZEY-L001',
        producto='Lejía 1 L',
        categoria='Limpieza',
        cantidad=1,
        precio_unitario=precio_dec,
        subtotal=precio_dec,
        descuento=Decimal('0.00'),
        total_linea=precio_dec,
        estado=estado,
    )


def _comprobante(ticket, estado='Válido', fila=2):
    return ComprobanteVenta(
        ticket=ticket,
        fecha=date(2026, 11, 25),
        hora=time(14, 35, 12),
        caja='Caja 01',
        cajero='Ana',
        metodo_pago='Efectivo',
        lineas=(_linea(ticket, fila, estado),),
        estado=estado,
    )


def _reporte(comprobantes, errores=(), advertencias=()):
    validas = []
    for comprobante in comprobantes:
        if comprobante.estado == 'Válido':
            validas.extend(comprobante.lineas)
    return ReporteValidacionVenta(
        archivo=ArchivoVenta('ventas.xlsx', 512, 'hash'),
        total_filas=len(comprobantes),
        lineas_validas=validas,
        comprobantes=list(comprobantes),
        errores=list(errores),
        advertencias=list(advertencias),
    )


def _tablero(reporte, tmp_path, error=None):
    app = QApplication.instance() or QApplication([])
    ruta = Path(tmp_path) / 'ventas.xlsx'
    workbook = Workbook()
    hoja = workbook.active
    hoja.append(list(COLUMNS))
    hoja.append([
        'V-20261125-001', '2026-11-25', '14:35:12', 'Caja 01', 'Ana',
        'Efectivo', 'ZEY-L001', 'Lejía 1 L', 'Limpieza', 1, 10.00, 10.00,
        0.00, 10.00,
    ])
    workbook.save(ruta)
    workbook.close()
    tab = SalesImportTab(servicio=ServicioVentaFalso(reporte, error=error))
    tab.load_file(str(ruta))
    tab.validate_button.click()
    return app, tab


def test_ui_con_errores_bloquea_confirmar_y_muestra_error_en_la_tabla(tmp_path):
    reporte = _reporte(
        [
            _comprobante('V-001'),
            _comprobante('V-002', estado='Error', fila=3),
        ],
        errores=[AvisoVenta(3, 'Código producto', 'ZEY-X', 'No existe en el catálogo')],
    )

    _, tab = _tablero(reporte, tmp_path)

    assert tab.validation_status.text() == 'Pendiente'
    assert tab.validation_status.objectName() == 'warningChip'
    assert tab.preview_summary_values['comprobantes'].text() == '2'
    assert tab.preview_summary_values['lineas'].text() == '1'
    assert tab.confirm_table.rowCount() == 2
    assert [
        tab.confirm_table.item(fila, 15).text() for fila in range(2)
    ] == ['Listo', 'Revisar']
    assert tab.confirm_table.item(1, 16).text() == (
        'Código producto: No existe en el catálogo'
    )
    assert not tab.confirm_button.isEnabled()
    mensaje = tab.confirm_status.text()
    assert 'Validación con 1 error(es) bloqueante(s)' in mensaje
    assert 'No existe en el catálogo' in mensaje

    tab.confirm_button.click()

    assert tab.preparado_para_guardar is None
    assert tab.stepper.labels[1].objectName() == 'stepTitleActive'


def test_ui_sin_errores_habilita_confirmar_y_guarda_ventas(tmp_path):
    reporte = _reporte([_comprobante('V-001')])

    _, tab = _tablero(reporte, tmp_path)

    assert tab.validation_status.text() == 'Listo'
    assert tab.validation_status.objectName() == 'goodChip'
    assert tab.preview_summary_values['total'].text() == 'S/ 10.00'
    assert tab.confirm_table.item(0, 0).text() == 'V-001'
    assert tab.confirm_table.item(0, 7).text() == 'ZEY-L001'
    assert tab.confirm_button.isEnabled()
    assert tab.preparado_para_guardar is None

    tab.confirm_button.click()

    assert tab.servicio.guardados == []
    assert tab.stepper.labels[2].objectName() == 'stepTitleActive'
    assert tab.preview_page.isHidden()
    assert tab.stage3_stack.currentWidget() is tab.confirmation_page
    assert tab.confirmation_chip.text() == 'Listo para confirmar'
    assert tab.confirmation_status.text() == (
        'Revisa el resumen: 1 comprobante(s) y 1 línea(s) listas para confirmar.'
    )
    assert tab.confirmation_table.rowCount() == 1
    assert tab.confirmation_table.item(0, 0).text() == 'V-001'
    assert tab.confirmation_table.item(0, 7).text() == 'S/ 10.00'
    assert tab.stage3_save.text() == 'Confirmar'

    tab.stage3_back.click()

    assert tab.stepper.labels[1].objectName() == 'stepTitleActive'
    assert not tab.preview_page.isHidden()

    tab.confirm_button.click()
    tab.stage3_save.click()

    assert tab.servicio.guardados == [(reporte, None)]
    assert tab.preparado_para_guardar is reporte
    assert tab.resultado_guardado.id_importacion == 77
    assert tab.stage3_stack.currentWidget() is tab.result_page
    assert tab.result_metric_values['comprobantes'].text() == '1'
    assert tab.result_metric_values['lineas'].text() == '1'
    assert tab.result_metric_values['pendientes'].text() == '0'
    assert tab.result_metric_values['estado'].text() == 'completada'
    assert 'N.º 77' in tab.result_detail.text()


def test_ui_error_de_validacion_se_muestra_inline_sin_ventana_modal(
    tmp_path, monkeypatch
):
    avisos = []
    monkeypatch.setattr(
        modulo_sales.QMessageBox,
        'critical',
        lambda *argumentos: avisos.append(argumentos),
    )
    reporte = _reporte([_comprobante('V-001')])

    _, tab = _tablero(
        reporte,
        tmp_path,
        error='column "grave" of relation "errores_importacion" does not exist',
    )

    assert not tab.upload_error.isHidden()
    assert 'No se pudo validar el archivo' in tab.upload_error.text()
    assert 'grave' in tab.upload_error.text()
    assert 'No se pudo validar el archivo' in tab.footer_message.text()
    assert avisos == []


def test_ui_muestra_observaciones_sin_bloquear_el_guardado(tmp_path):
    reporte = _reporte(
        [_comprobante('V-001')],
        advertencias=[
            AvisoVenta(
                2, 'Producto', 'Lejía 1 L',
                'El nombre no coincide con el código registrado; '
                'se usará el producto del catálogo', grave=False,
            )
        ],
    )

    _, tab = _tablero(reporte, tmp_path)

    assert tab.validation_status.text() == 'Listo'
    assert tab.confirm_button.isEnabled()
    assert tab.confirm_table.item(0, 16).text() == (
        'Observación: Producto: '
        'El nombre no coincide con el código registrado; '
        'se usará el producto del catálogo'
    )
    assert 'observación(es) de nombre/categoría no bloquean' in tab.confirm_status.text()


def test_ui_busca_comprobante_y_mantiene_paginación(tmp_path):
    comprobantes = [
        _comprobante(f'V-{numero:03d}') for numero in range(1, 10)
    ]
    reporte = _reporte(comprobantes)

    _, tab = _tablero(reporte, tmp_path)

    assert tab.confirm_table.rowCount() == 9
    assert tab.confirm_table.total_paginas == 2
    assert tab.preview_summary_values['comprobantes'].text() == '9'
    assert tab.preview_summary_values['unidades'].text() == '9'
    assert tab.preview_summary_values['total'].text() == 'S/ 90.00'

    tab.confirm_search.setText('V-009')

    assert tab.confirm_table.rowCount() == 1
    assert tab.confirm_table.item(0, 0).text() == 'V-009'
    assert '1 de 9 líneas' in tab.confirm_caption.text()

    tab.confirm_search.clear()

    assert tab.confirm_table.rowCount() == 9
    tab.confirm_table.ir_a_pagina(1)
    assert tab.confirm_table.pagina_actual == 1
