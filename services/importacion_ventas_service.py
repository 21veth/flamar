"""Validacion de archivos de ventas de caja."""

import hashlib
from collections import OrderedDict
from dataclasses import replace
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from pathlib import Path

from models.importacion_venta import (
    ArchivoVenta,
    AvisoVenta,
    ComprobanteVenta,
    ComprobanteVistaPreviaVenta,
    LineaVenta,
    LineaVistaPreviaVenta,
    ReporteValidacionVenta,
    ResumenVenta,
)
from views.import_shared import (
    ImportFileError,
    cell_to_text,
    header_indexes,
    normalize_header,
    read_table_file,
)


COLUMNS = (
    'N° comprobante',
    'Fecha venta',
    'Hora venta',
    'Caja',
    'Cajero',
    'Medio de pago',
    'Código producto',
    'Producto',
    'Categoría',
    'Cantidad vendida',
    'Precio unitario (S/)',
    'Subtotal (S/)',
    'Descuento (S/)',
    'Total línea (S/)',
)
ALIASES = {
    'N° comprobante': (
        'N.º comprobante', 'Nº comprobante', 'N° de comprobante',
        'N.° de comprobante', 'Número de comprobante', 'Nro comprobante',
        'Comprobante', 'Ticket',
    ),
    'Fecha venta': ('Fecha', 'Fecha de venta'),
    'Hora venta': ('Hora', 'Hora de venta'),
    'Caja': ('Caja registradora', 'Punto de venta'),
    'Cajero': ('Operador', 'Usuario cajero'),
    'Medio de pago': ('Método de pago', 'Metodo de pago', 'Forma de pago'),
    'Código producto': (
        'Codigo producto', 'Código del producto', 'Codigo del producto',
        'Codigo', 'SKU',
    ),
    'Producto': ('Descripción', 'Descripcion', 'Nombre producto'),
    'Categoría': ('Categoria',),
    'Cantidad vendida': ('Cantidad', 'Unidades', 'Unidades vendidas'),
    'Precio unitario (S/)': ('Precio unitario', 'Precio', 'Precio unitario S/'),
    'Subtotal (S/)': ('Subtotal', 'Subtotal S/'),
    'Descuento (S/)': ('Descuento', 'Descuento S/'),
    'Total línea (S/)': (
        'Total línea', 'Total linea (S/)', 'Total línea S/', 'Importe',
        'Total',
    ),
}
METODOS_PAGO = ('Efectivo', 'Yape', 'Plin', 'Tarjeta')
TOLERANCIA = Decimal('0.01')


class ContextoValidacionVenta:
    def __init__(
        self,
        existe_hash=None,
        tickets_existentes=None,
        productos_por_codigos=None,
        obtener_importacion=None,
    ):
        self.existe_hash = existe_hash or (lambda _hash: False)
        self.tickets_existentes = tickets_existentes or (lambda _tickets: ())
        self.productos_por_codigos = productos_por_codigos or (lambda _codigos: {})
        self.obtener_importacion = obtener_importacion or (lambda **_filtros: None)


class PersistenciaValidacionVenta:
    def crear_intento(self, reporte, estado, id_usuario=None):
        return None

    def registrar_errores(self, id_intento, errores):
        return None

    def listar_historial(self, id_usuario, busqueda='', responsable='', fecha=''):
        return ()

    def obtener_historial(self, id_importacion, id_usuario):
        return None

    def actualizar_observacion(self, id_importacion, observacion, id_usuario):
        return 0

    def eliminar_importacion(self, id_importacion, id_usuario):
        return 0


class ImportacionVentasService:
    def __init__(self, lector=None, contexto=None, persistencia=None):
        self._lector = lector or read_table_file
        self._contexto = contexto or ContextoValidacionVenta()
        self._persistencia = persistencia or PersistenciaValidacionVenta()

    def validar(self, ruta, id_usuario=None):
        ruta = Path(ruta)
        archivo = ArchivoVenta(
            nombre=ruta.name,
            tamano_bytes=ruta.stat().st_size,
            hash_archivo=self._hash_archivo(ruta),
            ruta=ruta,
        )
        reporte = ReporteValidacionVenta(archivo=archivo)

        if self._contexto.existe_hash(archivo.hash_archivo):
            reporte.errores.append(self._aviso(
                0,
                'Archivo',
                archivo.nombre,
                'Este archivo ya fue importado anteriormente.',
            ))
            self._persistir(reporte, id_usuario)
            return reporte

        try:
            datos = self._lector(ruta)
        except ImportFileError as exc:
            reporte.errores.append(self._aviso(0, 'Archivo', archivo.nombre, str(exc)))
            self._persistir(reporte, id_usuario)
            return reporte

        archivo.hoja = datos.sheet
        reporte.total_filas = datos.total
        indices = header_indexes(datos.headers, COLUMNS, ALIASES)
        faltantes = [columna for columna, indice in indices.items() if indice is None]
        if faltantes:
            for columna in faltantes:
                reporte.errores.append(self._aviso(
                    0, columna, '', 'Columna requerida no encontrada'
                ))
            self._persistir(reporte, id_usuario)
            return reporte

        if not datos.rows:
            reporte.errores.append(self._aviso(
                0, 'Archivo', archivo.nombre, 'El archivo no contiene filas de venta.'
            ))
            self._persistir(reporte, id_usuario)
            return reporte

        self._validar_filas(datos, indices, reporte)
        self._persistir(reporte, id_usuario)
        return reporte

    def confirmar_y_guardar(self, reporte, id_usuario=None):
        guardar = getattr(self._persistencia, 'guardar', None)
        if guardar is None:
            raise NotImplementedError('La persistencia no permite guardar ventas.')
        return guardar(reporte, id_usuario)

    def listar_historial(self, id_usuario, busqueda='', responsable='', fecha=''):
        return self._persistencia.listar_historial(
            id_usuario, busqueda, responsable, fecha
        )

    def obtener_historial(self, id_importacion, id_usuario):
        return self._persistencia.obtener_historial(id_importacion, id_usuario)

    def editar_observacion(self, id_importacion, observacion, id_usuario):
        return self._persistencia.actualizar_observacion(
            id_importacion, observacion, id_usuario
        )

    def eliminar_importacion(self, id_importacion, id_usuario):
        return self._persistencia.eliminar_importacion(id_importacion, id_usuario)

    @staticmethod
    def _hash_archivo(ruta):
        digest = hashlib.sha256()
        with Path(ruta).open('rb') as handle:
            for bloque in iter(lambda: handle.read(1024 * 1024), b''):
                digest.update(bloque)
        return digest.hexdigest()

    @staticmethod
    def _aviso(numero_fila, campo, valor, problema, grave=True):
        texto = '' if valor is None else str(valor)
        return AvisoVenta(numero_fila, campo, texto, problema, grave)

    @staticmethod
    def _texto(valor):
        return cell_to_text(valor).strip()

    @staticmethod
    def _decimal(valor):
        if valor is None or isinstance(valor, bool):
            return None
        if isinstance(valor, Decimal):
            return valor
        if isinstance(valor, int):
            return Decimal(valor)
        if isinstance(valor, float):
            return Decimal(str(valor))
        texto = str(valor).strip().replace('\u00a0', '')
        texto = texto.replace('S/', '').replace('$', '').replace(' ', '')
        if not texto:
            return None
        if ',' in texto and '.' in texto:
            if texto.rfind(',') > texto.rfind('.'):
                texto = texto.replace('.', '').replace(',', '.')
            else:
                texto = texto.replace(',', '')
        elif ',' in texto:
            partes = texto.split(',')
            if len(partes) == 2 and len(partes[-1]) in (2, 3) and len(partes[0]) > 3:
                texto = texto.replace(',', '')
            else:
                texto = texto.replace(',', '.')
        try:
            return Decimal(texto)
        except InvalidOperation:
            return None

    @staticmethod
    def _entero(valor):
        if valor is None or not valor.is_finite():
            return None
        if valor != valor.to_integral_value():
            return None
        return int(valor)

    @staticmethod
    def _fecha(valor):
        if isinstance(valor, datetime):
            return valor.date()
        if isinstance(valor, date):
            return valor
        texto = str(valor or '').strip()
        if not texto:
            return None
        try:
            return datetime.strptime(texto, '%Y-%m-%d').date()
        except ValueError:
            return None

    @staticmethod
    def _hora(valor):
        if isinstance(valor, datetime):
            return valor.time().replace(microsecond=0)
        if isinstance(valor, time):
            return valor.replace(microsecond=0)
        texto = str(valor or '').strip()
        if not texto:
            return None
        for formato in ('%H:%M:%S', '%H:%M'):
            try:
                return datetime.strptime(texto, formato).time()
            except ValueError:
                continue
        return None

    @classmethod
    def _metodo_pago(cls, valor):
        texto = cls._texto(valor)
        if not texto:
            return ''
        normalizado = normalize_header(texto)
        for metodo in METODOS_PAGO:
            canonico = normalize_header(metodo)
            if normalizado == canonico or normalizado.startswith(canonico):
                return metodo
        return ''

    def _validar_filas(self, datos, indices, reporte):
        cabeceras = {}
        codigos = set()
        lineas = []

        for numero_fila, fila in enumerate(datos.rows, start=2):
            valores = [datos.value(fila, indice) for indice in indices.values()]
            if not any(self._texto(valor) for valor in valores):
                continue

            avisos = []
            ticket = self._texto(datos.value(fila, indices['N° comprobante']))
            fecha = self._fecha(datos.value(fila, indices['Fecha venta']))
            hora = self._hora(datos.value(fila, indices['Hora venta']))
            caja = self._texto(datos.value(fila, indices['Caja']))
            cajero = self._texto(datos.value(fila, indices['Cajero']))
            metodo_pago = self._metodo_pago(datos.value(fila, indices['Medio de pago']))
            codigo = self._texto(datos.value(fila, indices['Código producto']))
            producto = self._texto(datos.value(fila, indices['Producto']))
            categoria = self._texto(datos.value(fila, indices['Categoría']))
            cantidad = self._entero(self._decimal(datos.value(fila, indices['Cantidad vendida'])))
            precio = self._decimal(datos.value(fila, indices['Precio unitario (S/)']))
            subtotal = self._decimal(datos.value(fila, indices['Subtotal (S/)']))
            descuento = self._decimal(datos.value(fila, indices['Descuento (S/)']))
            total_linea = self._decimal(datos.value(fila, indices['Total línea (S/)']))

            def agregar(campo, valor, problema):
                avisos.append(self._aviso(numero_fila, campo, valor, problema))

            if not ticket:
                agregar('N° comprobante', ticket, 'Comprobante vacío')

            if fecha is None:
                agregar('Fecha venta', self._texto(datos.value(fila, indices['Fecha venta'])),
                        'Fecha inválida; use YYYY-MM-DD')
            if hora is None:
                agregar('Hora venta', self._texto(datos.value(fila, indices['Hora venta'])),
                        'Hora inválida; use HH:MM:SS')
            if not caja:
                agregar('Caja', caja, 'Caja vacía')
            if not cajero:
                agregar('Cajero', cajero, 'Cajero vacío')
            if not metodo_pago:
                agregar('Medio de pago', self._texto(datos.value(fila, indices['Medio de pago'])),
                        'Medio de pago no permitido')
            if not codigo:
                agregar('Código producto', codigo, 'Código de producto vacío')
            else:
                codigos.add(codigo)
            if not producto:
                agregar('Producto', producto, 'Producto vacío')
            if not categoria:
                agregar('Categoría', categoria, 'Categoría vacía')
            if cantidad is None or cantidad <= 0:
                agregar('Cantidad vendida', self._texto(
                    datos.value(fila, indices['Cantidad vendida'])
                ), 'Debe ser un entero mayor a 0')
            if precio is None or precio <= 0:
                agregar('Precio unitario (S/)', self._texto(
                    datos.value(fila, indices['Precio unitario (S/)'])
                ), 'Debe ser un número mayor a 0')

            subtotal_calculado = None
            descuento_final = descuento or Decimal('0')
            if cantidad is not None and precio is not None:
                subtotal_calculado = Decimal(cantidad) * precio

            if subtotal is None:
                agregar('Subtotal (S/)', self._texto(
                    datos.value(fila, indices['Subtotal (S/)'])
                ), 'Subtotal inválido o vacío')
            elif subtotal_calculado is not None and abs(subtotal - subtotal_calculado) > TOLERANCIA:
                agregar('Subtotal (S/)', self._texto(
                    datos.value(fila, indices['Subtotal (S/)'])
                ), 'No coincide con cantidad x precio unitario')

            if descuento is None:
                agregar('Descuento (S/)', self._texto(
                    datos.value(fila, indices['Descuento (S/)'])
                ), 'Descuento inválido o vacío')
            elif descuento < 0:
                agregar('Descuento (S/)', self._texto(
                    datos.value(fila, indices['Descuento (S/)'])
                ), 'El descuento no puede ser negativo')
            elif subtotal_calculado is not None and descuento > subtotal_calculado:
                agregar('Descuento (S/)', self._texto(
                    datos.value(fila, indices['Descuento (S/)'])
                ), 'El descuento supera el subtotal')

            total_calculado = None
            if subtotal_calculado is not None:
                total_calculado = subtotal_calculado - descuento_final
            if total_linea is None:
                agregar('Total línea (S/)', self._texto(
                    datos.value(fila, indices['Total línea (S/)'])
                ), 'Total de línea inválido o vacío')
            elif total_calculado is not None and abs(total_linea - total_calculado) > TOLERANCIA:
                agregar('Total línea (S/)', self._texto(
                    datos.value(fila, indices['Total línea (S/)'])
                ), 'No coincide con subtotal menos descuento')

            if ticket:
                cabecera = (fecha, hora, caja, cajero, metodo_pago)
                if ticket in cabeceras:
                    anterior = cabeceras[ticket]
                    for indice, campo in enumerate(
                        ('Fecha venta', 'Hora venta', 'Caja', 'Cajero', 'Medio de pago')
                    ):
                        if anterior[indice] != cabecera[indice]:
                            agregar(campo, cabecera[indice] or '',
                                    'No coincide con las demás líneas del comprobante')
                else:
                    cabeceras[ticket] = cabecera

            lineas.append(LineaVenta(
                numero_fila=numero_fila,
                comprobante=ticket,
                fecha=fecha,
                hora=hora,
                caja=caja,
                cajero=cajero,
                metodo_pago=metodo_pago,
                codigo=codigo,
                producto=producto,
                categoria=categoria,
                cantidad=cantidad or 0,
                precio_unitario=precio or Decimal('0'),
                subtotal=subtotal_calculado or subtotal or Decimal('0'),
                descuento=descuento_final,
                total_linea=total_calculado or total_linea or Decimal('0'),
                estado='Error' if avisos else 'Válido',
            ))
            reporte.errores.extend(avisos)

        productos = self._contexto.productos_por_codigos(sorted(codigos)) if codigos else {}
        corregidas = []
        for linea in lineas:
            if not linea.codigo:
                corregidas.append(linea)
                continue
            existente = productos.get(linea.codigo)
            if existente is None:
                reporte.errores.append(self._aviso(
                    linea.numero_fila, 'Código producto', linea.codigo,
                    'El código no está registrado en el catálogo',
                ))
                corregidas.append(replace(linea, estado='Error'))
                continue
            if normalize_header(existente.get('nombre') or '') != normalize_header(linea.producto):
                reporte.advertencias.append(self._aviso(
                    linea.numero_fila, 'Producto', linea.producto,
                    'El nombre no coincide con el código registrado; se usará el producto del catálogo',
                    grave=False,
                ))
            if normalize_header(existente.get('categoria') or '') != normalize_header(linea.categoria):
                reporte.advertencias.append(self._aviso(
                    linea.numero_fila, 'Categoría', linea.categoria,
                    'La categoría no coincide con el producto registrado; se usará la del catálogo',
                    grave=False,
                ))
            corregidas.append(replace(
                linea,
                id_producto=existente.get('id_producto'),
                resolucion_estado='resuelto',
                resuelto_en=datetime.now(),
            ))

        tickets = sorted(cabeceras)
        existentes = set(self._contexto.tickets_existentes(tickets)) if tickets else set()
        if existentes:
            primeros = {}
            for indice, linea in enumerate(corregidas):
                primeros.setdefault(linea.comprobante, indice)
            for ticket in sorted(existentes):
                indice = primeros.get(ticket)
                if indice is None:
                    continue
                linea = corregidas[indice]
                reporte.errores.append(self._aviso(
                    linea.numero_fila, 'N° comprobante', ticket,
                    'El comprobante ya está registrado en PostgreSQL',
                ))
                corregidas[indice] = replace(linea, estado='Error')

        grupos = OrderedDict()
        for linea in corregidas:
            if linea.comprobante:
                grupos.setdefault(linea.comprobante, []).append(linea)

        comprobantes = []
        validas = []
        for ticket, lineas_grupo in grupos.items():
            primera = lineas_grupo[0]
            estado = 'Error' if any(
                linea.estado == 'Error' for linea in lineas_grupo
            ) else 'Válido'
            comprobantes.append(ComprobanteVenta(
                ticket=ticket,
                fecha=primera.fecha,
                hora=primera.hora,
                caja=primera.caja,
                cajero=primera.cajero,
                metodo_pago=primera.metodo_pago,
                lineas=tuple(lineas_grupo),
                estado=estado,
            ))
            if estado == 'Válido':
                validas.extend(lineas_grupo)

        reporte.lineas_validas = validas
        reporte.comprobantes = comprobantes

    def _persistir(self, reporte, id_usuario):
        estado = 'con_errores' if reporte.errores else 'validado'
        id_intento = self._persistencia.crear_intento(reporte, estado, id_usuario)
        if id_intento is not None:
            reporte.id_importacion = id_intento
            avisos = list(reporte.errores) + list(reporte.advertencias)
            self._persistencia.registrar_errores(id_intento, avisos)

    @staticmethod
    def construir_resumen(reporte):
        lineas = list(getattr(reporte, 'lineas_validas', ()))
        fechas = [linea.fecha for linea in lineas if linea.fecha is not None]
        cajas = tuple(sorted({linea.caja for linea in lineas if linea.caja}))
        return ResumenVenta(
            comprobantes=len(getattr(reporte, 'comprobantes', ())),
            lineas=len(lineas),
            unidades=sum(linea.cantidad for linea in lineas),
            total=sum((linea.total_linea for linea in lineas), Decimal('0')),
            fecha_min=min(fechas) if fechas else None,
            fecha_max=max(fechas) if fechas else None,
            cajas=cajas,
        )

    @staticmethod
    def _monto(valor):
        return f'S/ {valor:.2f}'

    @staticmethod
    def construir_comprobantes_vista_previa(reporte):
        vistas = []
        for comprobante in getattr(reporte, 'comprobantes', ()):
            detalles = []
            for linea in comprobante.lineas:
                detalles.append(LineaVistaPreviaVenta(
                    numero_fila=linea.numero_fila,
                    codigo=linea.codigo,
                    producto=linea.producto,
                    categoria=linea.categoria,
                    cantidad=linea.cantidad,
                    precio_unitario=ImportacionVentasService._monto(linea.precio_unitario),
                    subtotal=ImportacionVentasService._monto(linea.subtotal),
                    descuento=ImportacionVentasService._monto(linea.descuento),
                    total_linea=ImportacionVentasService._monto(linea.total_linea),
                    estado=linea.estado,
                ))
            fecha = comprobante.fecha.strftime('%d/%m/%Y') if comprobante.fecha else '-'
            hora = comprobante.hora.strftime('%H:%M:%S') if comprobante.hora else '-'
            vistas.append(ComprobanteVistaPreviaVenta(
                ticket=comprobante.ticket,
                fecha=fecha,
                hora=hora,
                caja=comprobante.caja,
                cajero=comprobante.cajero,
                metodo_pago=comprobante.metodo_pago,
                lineas=len(comprobante.lineas),
                total=ImportacionVentasService._monto(comprobante.total),
                estado=comprobante.estado,
                detalles=tuple(detalles),
            ))
        return tuple(vistas)
