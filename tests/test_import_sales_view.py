import os
from datetime import date, time
from decimal import Decimal
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from openpyxl import Workbook
from PySide6.QtWidgets import QApplication, QLabel, QAbstractItemView, QTableWidget

from models.importacion_venta import (
    ArchivoVenta,
    ComprobanteVenta,
    LineaVenta,
    ReporteValidacionVenta,
    ResultadoGuardadoVenta,
)
from models.sesion_usuario import SesionUsuario
from services.importacion_ventas_service import ImportacionVentasService
from views import import_sales_view as modulo_sales
from views.import_sales_view import SalesImportTab, VentasDropZone


_APP = None


@pytest.fixture(scope='session')
def aplicacion():
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


def _crear_xlsx(path, nombre='Ventas.xlsx'):
    workbook = Workbook()
    hoja = workbook.active
    hoja.title = 'Ventas'
    hoja.append([
        'Fecha', 'Comprobante', 'Producto', 'Cantidad', 'Precio unitario',
    ])
    hoja.append(['25/11/2026', 'V-20261125-001', 'Lejía 1 L', 10, 7.5])
    workbook.save(path)
    workbook.close()
    return Path(path)


def _capturar_avisos(monkeypatch):
    avisos = []
    monkeypatch.setattr(
        modulo_sales.QMessageBox,
        'warning',
        lambda parent, titulo, texto: avisos.append((titulo, texto)),
    )
    return avisos


class SesionFalsa(SesionUsuario):
    def __init__(self):
        super().__init__(7, 'Caja', 'caja')


class ServicioVentaFalso:
    def __init__(self, reporte):
        self.reporte = reporte
        self.llamadas = []
        self.guardados = []

    def validar(self, ruta, id_usuario=None):
        self.llamadas.append((Path(ruta), id_usuario))
        return self.reporte

    def construir_resumen(self, reporte):
        return ImportacionVentasService.construir_resumen(reporte)

    def construir_comprobantes_vista_previa(self, reporte):
        return ImportacionVentasService.construir_comprobantes_vista_previa(reporte)

    def confirmar_y_guardar(self, reporte, id_usuario=None):
        self.guardados.append((reporte, id_usuario))
        return ResultadoGuardadoVenta(77, 1, 2, 0)


class ServicioVentaFalsoErrorGuardado(ServicioVentaFalso):
    def confirmar_y_guardar(self, reporte, id_usuario=None):
        self.guardados.append((reporte, id_usuario))
        raise RuntimeError('hash duplicado')


def _reporte_valido():
    lineas = []
    for numero, codigo, cantidad, precio, descuento in (
        (2, 'ZEY-L001', 10, Decimal('7.50'), Decimal('0.00')),
        (3, 'ZEY-A001', 4, Decimal('18.00'), Decimal('2.00')),
    ):
        subtotal = Decimal(cantidad) * precio
        lineas.append(LineaVenta(
            numero_fila=numero,
            comprobante='V-20261125-001',
            fecha=date(2026, 11, 25),
            hora=time(14, 35, 12),
            caja='Caja 01',
            cajero='Ana',
            metodo_pago='Efectivo',
            codigo=codigo,
            producto='Producto',
            categoria='Categoría',
            cantidad=cantidad,
            precio_unitario=precio,
            subtotal=subtotal,
            descuento=descuento,
            total_linea=subtotal - descuento,
        ))
    comprobante = ComprobanteVenta(
        ticket='V-20261125-001',
        fecha=date(2026, 11, 25),
        hora=time(14, 35, 12),
        caja='Caja 01',
        cajero='Ana',
        metodo_pago='Efectivo',
        lineas=tuple(lineas),
    )
    return ReporteValidacionVenta(
        archivo=ArchivoVenta('ventas.xlsx', 128, 'hash'),
        total_filas=2,
        lineas_validas=list(lineas),
        comprobantes=[comprobante],
    )


def test_etapa1_acepta_xlsx_y_muestra_informacion_del_archivo(aplicacion, tmp_path):
    ruta = _crear_xlsx(tmp_path / 'ZEYVER_Ventas_Caja_Pruebas.xlsx')
    tab = SalesImportTab()

    tab.load_file(str(ruta))

    assert tab.archivo is not None
    assert tab.archivo.name == 'ZEYVER_Ventas_Caja_Pruebas.xlsx'
    assert tab.archivo.extension == '.xlsx'
    assert tab.archivo.size_bytes == ruta.stat().st_size
    assert tab.data is None
    assert tab.details.file_name.text() == 'ZEYVER_Ventas_Caja_Pruebas.xlsx'
    assert tab.details.file_type.text() == 'XLSX'
    assert tab.details.file_size.text() != '-'
    assert tab.details.record_count.text() == 'Pendiente de validación'
    assert tab.validate_button.text() == 'Continuar a validación'
    assert tab.validate_button.isEnabled()
    assert not tab.process_button.isVisible()
    assert 'Continuar a validación' in tab.footer_message.text()


def test_etapa1_rechaza_extensiones_distintas_de_xlsx(aplicacion, tmp_path, monkeypatch):
    avisos = _capturar_avisos(monkeypatch)
    tab = SalesImportTab()

    for nombre in ('ventas.csv', 'ventas.xls'):
        ruta = tmp_path / nombre
        ruta.write_text('fecha,producto,cantidad\n25/11/2026,Lejía,10\n', encoding='utf-8')
        tab.load_file(str(ruta))

    assert tab.archivo is None
    assert not tab.validate_button.isEnabled()
    assert [titulo for titulo, _ in avisos] == [
        'Formato no permitido',
        'Formato no permitido',
    ]


def test_etapa1_rechaza_archivo_vacio(aplicacion, tmp_path, monkeypatch):
    avisos = _capturar_avisos(monkeypatch)
    ruta = tmp_path / 'ventas_vacio.xlsx'
    ruta.write_bytes(b'')
    tab = SalesImportTab()

    tab.load_file(str(ruta))

    assert tab.archivo is None
    assert avisos[0][0] == 'Archivo vacío'


def test_etapa1_rechaza_archivo_mayor_a_10mb(aplicacion, tmp_path, monkeypatch):
    avisos = _capturar_avisos(monkeypatch)
    ruta = tmp_path / 'ventas_grande.xlsx'
    with ruta.open('wb') as archivo:
        archivo.truncate(modulo_sales.MAX_FILE_BYTES + 1)
    tab = SalesImportTab()

    tab.load_file(str(ruta))

    assert tab.archivo is None
    assert avisos[0][0] == 'Archivo demasiado grande'
    assert '10 MB' in avisos[0][1]


def test_etapa1_rechaza_xlsx_corrupto(aplicacion, tmp_path, monkeypatch):
    avisos = _capturar_avisos(monkeypatch)
    ruta = tmp_path / 'ventas_corrupto.xlsx'
    ruta.write_bytes(b'no es un archivo xlsx')
    tab = SalesImportTab()

    tab.load_file(str(ruta))

    assert tab.archivo is None
    assert avisos[0][0] == 'Archivo XLSX no válido'


def test_etapa2_continuar_a_validacion_muestra_vista_previa_sin_guardar(
    aplicacion, tmp_path
):
    ruta = _crear_xlsx(tmp_path / 'ventas.xlsx')
    servicio = ServicioVentaFalso(_reporte_valido())
    tab = SalesImportTab(sesion=SesionFalsa(), servicio=servicio)
    tab.load_file(str(ruta))

    tab.validate_button.click()

    assert servicio.llamadas == [(ruta, 7)]
    assert tab.stepper.labels[1].objectName() == 'stepTitleActive'
    assert tab.validation_status.text() == 'Listo'
    assert tab.preview_summary_values['comprobantes'].text() == '1'
    assert tab.preview_summary_values['lineas'].text() == '2'
    assert tab.preview_summary_values['unidades'].text() == '14'
    assert tab.preview_summary_values['total'].text() == 'S/ 145.00'
    assert tab.confirm_table.rowCount() == 2
    assert tab.confirm_table.columnCount() == len(modulo_sales.VENTAS_COLUMNS)
    assert tab.confirm_table.horizontalHeaderItem(0).text() == 'Comprobante'
    assert tab.confirm_table.horizontalHeaderItem(16).text() == 'Error'
    assert tab.confirm_table.item(1, 7).text() == 'ZEY-A001'
    assert (
        tab.confirm_table.horizontalHeader().sectionResizeMode(0)
        == modulo_sales.QHeaderView.Interactive
    )
    assert 'Desplázate horizontalmente' in tab.confirm_caption.text()
    assert tab.confirm_button.isEnabled()
    assert tab.confirm_button.text() == 'Continuar a confirmación'
    assert tab.preparado_para_guardar is None
    assert tab.upload_page.isHidden()
    assert not tab.preview_page.isHidden()

    tab.confirm_button.click()

    assert servicio.guardados == []
    assert tab.preparado_para_guardar is None
    assert tab.stepper.labels[2].objectName() == 'stepTitleActive'
    assert tab.preview_page.isHidden()
    assert not tab.stage3_stack.isHidden()
    assert tab.stage3_stack.currentWidget() is tab.confirmation_page
    assert tab.confirmation_chip.text() == 'Listo para confirmar'
    assert tab.confirmation_chip.objectName() == 'goodChip'
    assert tab.confirmation_summary_values['comprobantes'].text() == '1'
    assert tab.confirmation_summary_values['total'].text() == 'S/ 145.00'
    assert tab.confirmation_table.rowCount() == 1
    assert tab.confirmation_table.item(0, 0).text() == 'V-20261125-001'
    assert tab.confirmation_table.item(0, 7).text() == 'S/ 145.00'
    assert tab.confirmation_table.item(0, 8).text() == 'Listo'
    assert tab.confirmation_table.columnCount() == len(modulo_sales.CONFIRMACION_COLUMNS)
    assert tab.confirmation_table.selectionMode() == QAbstractItemView.NoSelection
    assert isinstance(tab.confirmation_table, QTableWidget)
    assert not tab.confirmation_table.verticalHeader().isVisible()
    assert not tab.confirmation_table.alternatingRowColors()
    assert tab.stage3_save.isEnabled()
    assert tab.stage3_save.text() == 'Confirmar'

    tab.stage3_save.click()

    assert servicio.guardados == [(servicio.reporte, 7)]
    assert tab.preparado_para_guardar is servicio.reporte
    assert tab.resultado_guardado.id_importacion == 77
    assert tab.stage3_stack.currentWidget() is tab.result_page
    assert not tab.result_page.isHidden()
    assert 'N.º 77' in tab.result_detail.text()
    assert tab.result_metric_values['comprobantes'].text() == '1'
    assert tab.result_metric_values['lineas'].text() == '2'
    assert tab.result_metric_values['estado'].text() == 'completada'

    tab.result_finish.click()

    assert tab.archivo is None
    assert tab.resultado_guardado is None
    assert tab.stepper.labels[0].objectName() == 'stepTitleActive'
    assert not tab.upload_page.isHidden()


def test_etapa3_fallo_al_guardar_permanece_en_confirmacion(aplicacion, tmp_path):
    ruta = _crear_xlsx(tmp_path / 'ventas.xlsx')
    servicio = ServicioVentaFalsoErrorGuardado(_reporte_valido())
    tab = SalesImportTab(sesion=SesionFalsa(), servicio=servicio)
    tab.load_file(str(ruta))
    tab.validate_button.click()
    tab.confirm_button.click()

    tab.stage3_save.click()

    assert len(servicio.guardados) == 1
    assert tab.resultado_guardado is None
    assert tab.stage3_stack.currentWidget() is tab.confirmation_page
    assert tab.stage3_save.isEnabled()
    assert tab.stage3_save.text() == 'Confirmar'
    assert tab.confirmation_status.objectName() == 'validationError'
    assert 'hash duplicado' in tab.confirmation_status.text()


def test_etapa1_permite_reemplazar_y_quitar_archivo(aplicacion, tmp_path, monkeypatch):
    primera = _crear_xlsx(tmp_path / 'primera.xlsx')
    segunda = _crear_xlsx(tmp_path / 'segunda.xlsx')
    tab = SalesImportTab()
    tab.load_file(str(primera))

    monkeypatch.setattr(
        modulo_sales.QFileDialog,
        'getOpenFileName',
        lambda *args, **kwargs: (str(segunda), ''),
    )
    tab.details.replace_button.click()

    assert tab.archivo.name == 'segunda.xlsx'

    tab.details.delete_button.click()

    assert tab.archivo is None
    assert tab.data is None
    assert not tab.validate_button.isEnabled()
    assert tab.details.file_name.text() == 'Sin archivo seleccionado'


def test_etapa1_zona_de_carga_indica_formato_y_tamano(aplicacion):
    zona = VentasDropZone()
    textos = [etiqueta.text() for etiqueta in zona.findChildren(QLabel)]

    assert any('Formato permitido: XLSX' in texto for texto in textos)
    assert any('10 MB' in texto for texto in textos)
    assert any('reporte de caja' in texto for texto in textos)
