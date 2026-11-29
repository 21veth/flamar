"""Catálogo y política de acceso. Los roles desconocidos no reciben permisos."""

NOMBRES_ROLES = {
    'administrador': 'Administrador del sistema',
    'gerente_comercial': 'Gerente comercial',
    'logistica': 'Encargado de logística y abastecimiento',
    'almacen': 'Encargado de almacén',
    'caja': 'Encargado de caja',
}
ROLES = tuple(NOMBRES_ROLES)

# consultar habilita la pantalla; las otras acciones se conceden por separado.
_COMERCIALES = {'dashboard', 'importar', 'productos', 'ventas', 'segmentacion',
                'patrones', 'demanda', 'calendario', 'tendencias',
                'recomendaciones_ia', 'abastecimiento', 'reportes'}
_CONSULTAS = {
    'administrador': _COMERCIALES | {'usuarios'},
    'gerente_comercial': _COMERCIALES,
    'logistica': _COMERCIALES,
    'almacen': {'dashboard', 'importar', 'productos', 'ventas', 'demanda',
                'abastecimiento', 'reportes'},
    'caja': {'dashboard', 'importar', 'productos', 'reportes'},
}
_GESTION = {
    'productos': {'administrador', 'almacen'},
    'usuarios': {'administrador'},
    'segmentacion': {'administrador'},
    'calendario': {'administrador', 'gerente_comercial', 'logistica'},
    'abastecimiento': {'administrador', 'logistica'},
}
_IMPORTACIONES = {
    'ventas': ({'administrador', 'gerente_comercial', 'logistica', 'caja'},
               {'administrador', 'caja'}),
    'inventario': ({'administrador', 'gerente_comercial', 'logistica', 'almacen'},
                   {'administrador', 'almacen'}),
    'proveedores': ({'administrador', 'gerente_comercial', 'logistica'},
                    {'administrador', 'logistica'}),
    'catalogo': ({'administrador', 'gerente_comercial', 'logistica'},
                 {'administrador', 'gerente_comercial', 'logistica'}),
}
AREAS_REPORTES = {
    'administrador': ('ventas', 'inventario', 'demanda', 'promociones', 'abastecimiento', 'tendencias'),
    'gerente_comercial': ('ventas', 'inventario', 'demanda', 'promociones', 'abastecimiento', 'tendencias'),
    'logistica': ('inventario', 'demanda', 'abastecimiento', 'tendencias'),
    'almacen': ('inventario',),
    'caja': ('ventas',),
}
RESUMEN_ROLES = {
    'administrador': 'Acceso completo al sistema y gestión exclusiva de usuarios.',
    'gerente_comercial': 'Análisis comercial, campañas y reportes. Importaciones en modo consulta.',
    'logistica': 'Planificación, demanda y abastecimiento. Gestiona precios de proveedores.',
    'almacen': 'Gestiona productos e inventario. Consulta ventas básicas, demanda y propuestas de abastecimiento. Sin inteligencia comercial.',
    'caja': 'Gestiona importaciones de ventas. Consulta productos, dashboard y reportes de ventas. Sin análisis de ventas ni inteligencia comercial.',
}


def nombre_rol(rol):
    return NOMBRES_ROLES.get(rol, 'Rol no reconocido')


def permite(rol, recurso, accion='consultar'):
    if rol not in ROLES:
        return False
    if recurso.startswith('importar.'):
        permisos = _IMPORTACIONES.get(recurso.split('.', 1)[1])
        return bool(permisos and accion in ('consultar', 'gestionar')
                    and rol in permisos[0 if accion == 'consultar' else 1])
    if recurso.startswith('reportes.'):
        return (accion in ('consultar', 'generar', 'exportar')
                and recurso.split('.', 1)[1] in AREAS_REPORTES[rol])
    if accion == 'consultar':
        return recurso in _CONSULTAS[rol]
    if accion == 'gestionar':
        return rol in _GESTION.get(recurso, ())
    if recurso == 'demanda' and accion == 'generar':
        return rol in ('administrador', 'logistica')
    if recurso == 'ventas' and accion == 'analisis_completo':
        return rol in ('administrador', 'gerente_comercial', 'logistica')
    return False


def exigir_permiso(sesion, recurso, accion='consultar'):
    if sesion is None or not permite(sesion.rol, recurso, accion):
        raise PermissionError('Tu rol no tiene permiso para realizar esta operación.')
