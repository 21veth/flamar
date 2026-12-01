from config.database import obtener_conexion


class HistorialImportacionesRepository:
    def listar(self, tipo):
        # Solo se clasifica una importación con una relación persistida, no por su nombre.
        tablas = {'ventas': 'ventas', 'inventario': 'ingresos_inventario', 'proveedores': 'cotizaciones'}
        tabla = tablas[tipo]
        with obtener_conexion() as conexion:
            with conexion.cursor() as cursor:
                cursor.execute("SET LOCAL statement_timeout = '5s'")
                cursor.execute(
                    'SELECT i.id_importacion, i.nombre_archivo, i.fecha_importacion, '
                    'i.registros_totales, i.registros_validos, i.registros_rechazados, i.estado, '
                    "COALESCE(u.usuario, '') "
                    'FROM public.importaciones i '
                    'LEFT JOIN public.usuarios u ON u.id_usuario = i.id_usuario '
                    f'WHERE EXISTS (SELECT 1 FROM public.{tabla} d WHERE d.id_importacion = i.id_importacion) '
                    'ORDER BY i.fecha_importacion DESC, i.id_importacion DESC LIMIT 500'
                )
                return cursor.fetchall()
