# Roles y permisos funcionales

## Actualizar una base existente

Desde la raíz del proyecto, con la misma configuración `config/.env` que `main.py`:

```powershell
py -B migrar_roles.py
```

Esto **solo consulta** la base y muestra la cantidad de cuentas por rol. Antes de
aplicar, realiza una copia de seguridad y cierra la aplicación en todos los equipos.

```powershell
py -B migrar_roles.py --aplicar
py -B main.py
```

El script contiene la migración de compatibilidad para bases antiguas; no necesita
archivos SQL adicionales. Para instalaciones nuevas, el único archivo es
`database/flamar_unida.sql`: **no ejecutarlo sobre una base existente**.
Consulta [Base de datos unificada](base_datos.md) para instalar y revisar las
advertencias de privacidad del volcado.

La migración se ejecuta en una transacción con tiempos máximos de espera:

- `administrador` se conserva.
- `gerente` pasa a `gerente_comercial`.
- Las cuentas de relleno `trabajador` se asignan aleatoriamente, **por solicitud del
  propietario**, a `logistica`, `almacen` o `caja`. No garantiza cantidades iguales.
  Revisa luego cada cuenta en Gestión de usuarios antes de usarla con personas reales.
- Los cinco roles actuales no se reasignan si repites la migración.
- Se conserva el ID, usuario, contraseña, estado, contacto y los registros asociados.
- Se añade `debe_cambiar_password` si falta, sin obligar a cambiar claves existentes.
- Un rol desconocido o un error revierte la actualización completa.

## Catálogo

| Nombre visible | Identificador |
|---|---|
| Administrador del sistema | `administrador` |
| Gerente comercial | `gerente_comercial` |
| Encargado de logística y abastecimiento | `logistica` |
| Encargado de almacén | `almacen` |
| Encargado de caja | `caja` |

## Matriz actual

**C:** consulta; **G:** gestión; **—:** sin acceso. Gestión solo habilita las
operaciones ya desarrolladas; no convierte las maquetas en módulos persistentes.

| Recurso | Administrador | Gerente comercial | Logística | Almacén | Caja |
|---|---|---|---|---|---|
| Dashboard | General | Comercial | Demanda y reposición | Existencias | Ventas e importaciones |
| Importar ventas | G | C | C | — | G |
| Importar inventario | G | C | C | G | — |
| Importar precios de proveedores | G | C | G | — | — |
| Catálogo estacional (informativo) | G | G | G | — | — |
| Productos e inventario | G | C | C | G | C |
| Análisis de ventas | Completo | Completo | Completo | Resumen básico | — |
| Segmentación | G | C | C | — | — |
| Patrones de compra | C | C | C | — | — |
| Estimación de demanda | Generar/C | C | Generar/C | C | — |
| Calendario comercial | G | G | G | — | — |
| Radar de tendencias | C | C | C | — | — |
| Recomendaciones inteligentes | C | C | C | — | — |
| Abastecimiento | G | C | G | C | — |
| Reportes | Todas las áreas | Comerciales y logísticos | Logísticos | Inventario | Ventas |
| Gestión de usuarios y recuperaciones | G | — | — | — | — |

No hay flujo de aprobación de abastecimiento implementado: el gerente puede revisar,
pero no generar planes ni aprobar mediante un botón que simule persistencia.

Almacén y caja no ven el grupo **Inteligencia comercial** ni pueden abrir sus
pantallas directamente. Almacén dispone de una consulta básica de ventas; caja
conserva dashboard, importaciones y reportes de ventas, pero no Análisis de ventas.
Estos ajustes de permisos no requieren una nueva migración de la base de datos.

## Implementación y límites

- `config/roles.py` centraliza nombres, módulos, acciones, áreas de reportes y resúmenes.
  Para ajustar permisos entre estos roles, modifica esta política y sus pruebas.
  Añadir/eliminar identificadores también requiere migrar la restricción SQL.
- `SesionUsuario.puede()` y `exigir()` consultan la política. Roles antiguos,
  desconocidos, módulos y acciones no declarados se deniegan por defecto.
- El shell no crea páginas prohibidas y rechaza su navegación directa. Los
  constructores de las vistas también verifican acceso. En demanda y abastecimiento
  se comprueba la acción al ejecutarla, además de deshabilitar el botón.
- El escritorio pasa su sesión a las fachadas `ServicioAutorizado` de proveedores,
  comparaciones e inventario. Sus operaciones requieren consulta o gestión según
  corresponda; las operaciones nuevas no declaradas se rechazan.
- Las herramientas de datos sin sesión siguen disponibles para demos y pruebas,
  no son una API pública. La aplicación conecta directamente a PostgreSQL: esto no
  sustituye los privilegios del servidor frente a programas modificados o acceso
  directo a las credenciales de la base.
- Los permisos funcionales usan el rol de la sesión: después de cambiar un rol,
  ese usuario debe cerrar sesión y volver a entrar. Gestión de usuarios y recuperación
  mantienen su comprobación adicional del administrador vigente en PostgreSQL.
- La consulta del historial es real y no modifica datos. Se carga al pulsar Consultar
  historial, muestra hasta 500 registros y clasifica por las relaciones con `ventas`,
  `ingresos_inventario` o `cotizaciones`. El esquema no tiene tipo de importación:
  intentos sin relación persistida no se clasifican ni se muestran como si lo tuvieran.
- Importar ventas sigue siendo demostrativo y el catálogo estacional continúa
  pendiente. Dashboard, análisis, demanda, campañas, recomendaciones, abastecimiento
  y reportes conservan sus datos/operaciones demostrativos. No se añadieron motores
  analíticos, CRUD de productos/campañas, exportaciones reales ni aprobaciones.
  Los reportes de inventario/logística no muestran el contenido de ventas por defecto.

## Pruebas

```powershell
py -B -m pytest -q -p no:cacheprovider
```

Para integración PostgreSQL (esquemas aislados y revertidos, sin cuentas reales):

```powershell
$env:FLAMAR_TEST_DB = '1'
py -B -m unittest discover -s tests -p "test_roles_db.py"
py -B -m unittest discover -s tests -p "test_usuarios_db.py"
Remove-Item Env:FLAMAR_TEST_DB
```
