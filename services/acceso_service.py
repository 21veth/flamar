"""Frontera de permisos para los servicios utilizados por el escritorio.

Las herramientas sin sesión siguen utilizables en pruebas/demos; el escritorio
siempre entrega una sesión y utiliza esta fachada de lista cerrada. No sustituye
los permisos del servidor PostgreSQL frente a clientes modificados.
"""

from config.roles import exigir_permiso


class ServicioAutorizado:
    def __init__(self, servicio, sesion, recurso, operaciones):
        self._servicio = servicio
        self._sesion = sesion
        self._recurso = recurso
        self._operaciones = dict(operaciones)

    def __getattr__(self, nombre):
        atributo = getattr(self._servicio, nombre)
        if not callable(atributo):
            return atributo

        def ejecutar(*args, **kwargs):
            accion = self._operaciones.get(nombre)
            if accion is None:
                raise PermissionError('Operación no autorizada.')
            exigir_permiso(self._sesion, self._recurso, accion)
            return atributo(*args, **kwargs)

        return ejecutar


OPERACIONES_PROVEEDORES = dict.fromkeys((
    'preparar', 'preparar_demo', 'registrar_validacion', 'confirmar',
    'registrar_fallo', 'descartar',
), 'gestionar') | dict.fromkeys((
    'consultar_resultado', 'consultar_ofertas', 'consultar_resumen',
), 'consultar')

OPERACIONES_INVENTARIO = dict.fromkeys((
    'validar', 'confirmar', 'confirmar_y_guardar', 'editar_observacion', 'eliminar_ingreso',
), 'gestionar') | dict.fromkeys((
    'construir_resumen', 'construir_productos_vista_previa', 'obtener_ingreso',
    'listar_ingresos',
), 'consultar')


OPERACIONES_VENTAS = dict.fromkeys((
    'validar', 'confirmar_y_guardar', 'editar_observacion', 'eliminar_importacion',
), 'gestionar') | dict.fromkeys((
    'listar_historial', 'obtener_historial', 'construir_resumen',
    'construir_comprobantes_vista_previa',
), 'consultar')

OPERACIONES_COMPARACIONES = dict.fromkeys((
    'guardar', 'sincronizar_desde_importaciones', 'editar', 'eliminar',
), 'gestionar') | dict.fromkeys(('listar', 'obtener_detalle'), 'consultar')
