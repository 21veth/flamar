# Productos e inventario: stock disponible

## Funcionamiento

El stock se calcula como **ingresos confirmados acumulados menos ventas
confirmadas acumuladas**, por `id_producto`. No se guarda un segundo saldo ni se
modifica la estructura de PostgreSQL. Las reglas de creación/actualización de
productos, precios, unidades y stock mínimo siguen siendo las del importador.

Se reutilizan `productos`, `categorias`, `ingresos_inventario`,
`detalle_ingreso_inventario`, `ventas`, `detalle_venta`, `importaciones` y
`proveedores`. Las cotizaciones de proveedores no son mercadería recibida y no
incrementan el stock. Un producto del catálogo sin ingresos tiene saldo cero.

Solo cuentan importaciones `completada`, no eliminadas, y ventas con producto
resuelto. La consulta agrega ingresos y ventas por separado antes de unirlos,
para no multiplicar cantidades cuando hay varios archivos de cada tipo.
Todos los indicadores y alertas reciben el mismo resultado de consulta.

No se altera el comportamiento de eliminación de historiales: los movimientos
eliminados mediante los mecanismos existentes dejan de formar parte del saldo.

## Actualización de la interfaz

- Inmediata tras confirmar correctamente una importación en la misma aplicación.
- Al entrar a Productos e inventario o volver al Dashboard.
- Con el botón **Actualizar**.
- Cada 30 segundos mientras Productos o Dashboard esté visible, para recoger
  también importaciones realizadas desde otras cajas/equipos.

Los filtros usan categorías y proveedores reales. **Estado → Con stock** muestra
solo saldos positivos; **Sin stock** incluye saldos cero o negativos. La tabla
general también permite revisar productos agotados. Se mantienen las tarjetas,
estilo ZEYVER y paginación existentes. El bloque estacional de ejemplo se sustituye
por un resumen real de ingresos/ventas: no existe una asociación producto-temporada
en el esquema actual que permita calcular ese bloque sin inventar información.

Alertas: saldo cero/negativo o menor al mínimo → Crítico; saldo igual al mínimo
positivo → Bajo; por encima → Óptimo. Un saldo negativo se muestra explícitamente
para revisar los movimientos, sin corregirlo artificialmente a cero ni rechazar
ventas históricas con una nueva regla de negocio.

Si falla una consulta, se conservan los últimos datos y se avisa que pueden estar
desactualizados; no se sustituyen por productos demostrativos.

## Duplicados y transacciones

Se conservan los controles de hash y comprobantes. La confirmación de ventas
vuelve a comprobar el hash dentro de la transacción. Ambas confirmaciones bloquean
el mismo hash con `pg_advisory_xact_lock` hasta finalizar la transacción, además
del bloqueo de la importación ya existente. Detalles y estado se confirman juntos;
un rollback no deja unidades aplicadas parcialmente.

Un fallo de reintento de inventario no puede marcar como fallido un ingreso que
otra confirmación ya completó.

Cada reporte debe contener las ventas del intervalo/cambio de turno, no totales
acumulados recontados. Se conserva la identificación global de comprobantes que
ya exige el sistema (`ventas.ticket` único): usa series/identificadores distintos
entre cajas y turnos. Un reporte reexportado con tickets ya registrados se rechaza;
no se procesa parcialmente ni se descuenta otra vez.

## Roles

- Administrador: importa inventario y ventas.
- Almacén: registra ingresos; no se construye una carga de ventas prohibida.
- Caja: importa ventas y consulta stock/precio de venta; no recibe permisos para
  cargar inventario ni gestionar productos. Se ocultan proveedor y costo de compra.
- Gerente y Logística: consultan inventario e historiales según la matriz actual;
  no pueden confirmar importaciones de inventario/ventas.
- La carga de precios de proveedores conserva su política existente.

## Comprobación manual

1. Inicia la aplicación con `python main.py`. Si estaba abierta durante el cambio
   de código, ábrela nuevamente una sola vez para cargar esta versión.
2. Con Administrador o Almacén: Importar datos → Inventario → registra un ingreso
   de 100 unidades de un producto nuevo, con su código y campos habituales.
3. En Productos e inventario busca ese código: stock 100.
4. Con Administrador o Caja importa un reporte válido con una venta de 20: stock 80.
5. Registra otro ingreso de 50 del mismo producto: stock 130. El Excel representa
   las unidades que ingresan, no un reemplazo del saldo total.
6. Importa otro reporte, con otro comprobante/turno/caja, de 10 unidades: stock 120.
7. Reintenta el mismo reporte, incluso renombrado: se rechaza y el stock sigue en 120.
8. Prueba Estado → Con stock, las alertas de mínimo y el contador del Dashboard.
9. En otra sesión/equipo, abre Productos: consulta nuevamente al entrar, al pulsar
   Actualizar o tras el intervalo de 30 segundos.

Estas operaciones manuales sí registran datos; durante el desarrollo no se hicieron
importaciones de prueba contra la base de demostración.

## Pruebas seguras

```bash
python -B -m pytest -q -p no:cacheprovider tests/test_stock_disponible.py
```

Esta suite bloquea `psycopg.connect` y usa una base SQLite exclusivamente en
memoria para ejecutar los repositorios/servicios y verificar acumulación y rollback.
También prueba archivos XLSX reales, duplicados renombrados, permisos y señales
PySide6. No prueba la concurrencia real de PostgreSQL: comprueba el orden de
adquisición del bloqueo, pero no sustituye una prueba concurrente en una base aislada.

La consulta de existencias también se verificó directamente en PostgreSQL con
`transaction_read_only = on`, sin INSERT, UPDATE, DELETE ni cambios de esquema.

Resultado de la verificación ampliada: **190 pruebas y 55 subpruebas aprobadas**.
Persisten dos fallos anteriores en `tests/test_roles.py`, ambos del módulo
Análisis de ventas (`SalesView`), cuya implementación no se modificó:

- `test_almacen_tiene_vista_basica_de_ventas`: no existe la variante básica que
  espera esa prueba para Almacén.
- `test_construccion_directa_tambien_rechaza_modulos_y_cargas`: la construcción
  directa de `SalesView` no comprueba permisos (la ruta del shell sí los comprueba).

Las pruebas de existencias, importaciones, historiales y permisos de esta
integración pasan. No se amplió el cambio para modificar el análisis comercial.

## Archivos de esta integración

Nuevos:
- `models/producto_stock.py`
- `repositories/inventario_repository.py`
- `services/inventario_service.py`
- `tests/test_stock_disponible.py`
- `docs/inventario_stock.md`

Modificados:
- `repositories/importacion_repository.py`
- `services/importacion_inventarios_pg.py`
- `services/importacion_ventas_pg.py`
- `services/acceso_service.py`
- `controllers/ventas_import_controller.py`
- `views/core_inventory_views.py`
- `views/app_shell.py`
- `views/inventario_section_view.py`
- `views/ventas_section_view.py`
- `views/import_sales_view.py`
- `views/historial_ingresos_view.py` (controles de consulta/gestión, sin cambiar registros)
- `tests/test_dashboard_ui.py`
- `tests/test_import_sales_view.py`
- `tests/test_historial_ventas.py`
- `tests/test_integracion_inventario_roles.py`

Se actualizaron dobles de sesión de pruebas para usar la política real; las
aserciones del historial se ajustaron al filtro actual de responsable, no a un
argumento de estado que ese método no recibe.
