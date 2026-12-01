# Base de datos unificada

El único SQL de instalación es `database/flamar_unida.sql`. Incluye las 25 tablas,
la vista de totales, índices, restricciones y secuencias; no hay que ejecutar SQL
adicionales de radar, inventario, ventas o usuarios.

## Instalación nueva

1. Crear una base PostgreSQL nueva y vacía (el archivo está preparado para PostgreSQL 18.6).
2. Ejecutar el archivo completo desde pgAdmin o con:

   ```powershell
   psql -X -v ON_ERROR_STOP=1 -h localhost -U postgres -d flamar -f database/flamar_unida.sql
   ```

3. Ajustar host, usuario y nombre de base según la instalación y `config/.env`.

**No ejecutarlo sobre una base existente ni repetir la importación.** No es una
migración: crea la estructura completa. La limpieza de archivos del repositorio
no modifica la base que usa la aplicación.

Solo incluye datos de usuarios y recuperaciones de contraseña; no incluye el
historial operativo de ventas, inventario ni radar. Los SQL anteriores quedan en
el historial de Git si se necesitan para revisar una instalación antigua.
La herramienta `migrar_roles.py` conserva su actualización para bases antiguas
sin depender de archivos SQL adicionales.

## Privacidad

El archivo contiene datos personales y hashes de contraseñas: **no publicarlo ni
subirlo a un repositorio público**. Compartirlo únicamente por un medio privado
autorizado. Las fotos de perfil se respaldan por separado en `assets/perfiles/`.

Las pruebas de integración cargan únicamente la estructura en esquemas aislados;
no importan las cuentas privadas del volcado.
