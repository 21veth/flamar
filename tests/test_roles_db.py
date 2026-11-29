"""Migración en un esquema aislado; todo se revierte, sin tocar cuentas reales."""
import os
import re
import unittest
import uuid
from pathlib import Path

import psycopg

from config.database import obtener_conexion


@unittest.skipUnless(os.getenv('FLAMAR_TEST_DB') == '1', 'Requiere FLAMAR_TEST_DB=1')
class MigracionRolesTests(unittest.TestCase):
    def setUp(self):
        self.conexion = obtener_conexion()
        self.addCleanup(self.conexion.close)
        self.addCleanup(self.conexion.rollback)
        self.esquema = 'roles_test_' + uuid.uuid4().hex
        archivo = Path(__file__).resolve().parents[1] / 'database/migrations/20261124_roles_funcionales.sql'
        self.sql = re.sub(r'^\s*(?:BEGIN|COMMIT);\s*$', '', archivo.read_text(encoding='utf-8'), flags=re.MULTILINE)
        self.sql = self.sql.replace('public.usuarios', self.esquema + '.usuarios')
        self.cursor = self.conexion.cursor()
        self.addCleanup(self.cursor.close)
        self.cursor.execute(f'CREATE SCHEMA {self.esquema}')
        self.cursor.execute(f'SET LOCAL search_path TO {self.esquema}')
        self.cursor.execute("""CREATE TABLE usuarios (
            id_usuario BIGINT PRIMARY KEY, usuario TEXT, password_hash TEXT,
            rol VARCHAR(20) CHECK (rol IN ('administrador', 'gerente', 'trabajador')),
            activo BOOLEAN DEFAULT TRUE, correo TEXT
        )""")
        self.cursor.execute("INSERT INTO usuarios VALUES (1, 'admin', 'hash-a', 'administrador', TRUE, 'a@example.com'),"
                            "(2, 'gerencia', 'hash-b', 'gerente', TRUE, 'b@example.com'),"
                            "(3, 'relleno', 'hash-c', 'trabajador', FALSE, 'c@example.com')")

    def test_migracion_preserva_cuentas_y_no_reasigna_en_segunda_ejecucion(self):
        self.cursor.execute(self.sql)
        self.cursor.execute('SELECT id_usuario, usuario, password_hash, rol, activo, correo, debe_cambiar_password FROM usuarios ORDER BY id_usuario')
        antes = self.cursor.fetchall()
        self.assertEqual(antes[0], (1, 'admin', 'hash-a', 'administrador', True, 'a@example.com', False))
        self.assertEqual(antes[1][3], 'gerente_comercial')
        self.assertIn(antes[2][3], ('logistica', 'almacen', 'caja'))
        self.assertEqual(antes[2][0:3], (3, 'relleno', 'hash-c'))
        self.assertEqual(antes[2][4:], (False, 'c@example.com', False))
        self.cursor.execute(self.sql)
        self.cursor.execute('SELECT id_usuario, usuario, password_hash, rol, activo, correo, debe_cambiar_password FROM usuarios ORDER BY id_usuario')
        self.assertEqual(self.cursor.fetchall(), antes)
        for rol in ('administrador', 'gerente_comercial', 'logistica', 'almacen', 'caja'):
            self.cursor.execute('UPDATE usuarios SET rol=%s WHERE id_usuario=3', (rol,))
        for rol in ('gerente', 'trabajador', 'invitado'):
            with self.assertRaises(psycopg.errors.CheckViolation):
                with self.conexion.transaction():
                    self.cursor.execute('UPDATE usuarios SET rol=%s WHERE id_usuario=3', (rol,))

    def test_error_revierte_migracion_y_no_adivina_roles_desconocidos(self):
        self.cursor.execute('ALTER TABLE usuarios DROP CONSTRAINT usuarios_rol_check')
        self.cursor.execute("UPDATE usuarios SET rol='desconocido' WHERE id_usuario=3")
        with self.assertRaises(psycopg.Error):
            with self.conexion.transaction():
                self.cursor.execute(self.sql)
        self.cursor.execute('SELECT rol FROM usuarios WHERE id_usuario=2')
        self.assertEqual(self.cursor.fetchone()[0], 'gerente')
        self.cursor.execute("SELECT column_name FROM information_schema.columns WHERE table_schema=%s AND table_name='usuarios'", (self.esquema,))
        self.assertNotIn('debe_cambiar_password', {fila[0] for fila in self.cursor.fetchall()})


if __name__ == '__main__':
    unittest.main()
