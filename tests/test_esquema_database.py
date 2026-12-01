import unittest
from pathlib import Path

from tests.esquema_database import cargar_esquema


class EsquemaUnificadoTests(unittest.TestCase):
    def test_database_contiene_unicamente_el_sql_unificado(self):
        carpeta = Path(__file__).resolve().parents[1] / 'database'
        self.assertEqual([p.relative_to(carpeta).as_posix() for p in carpeta.rglob('*') if p.is_file()],
                         ['flamar_unida.sql'])

    def test_pruebas_cargan_estructura_sin_datos_ni_configuracion_del_volcado(self):
        sql = cargar_esquema()
        self.assertEqual(sql.count('CREATE TABLE public.'), 25)
        self.assertIn('CREATE VIEW public.totales_ventas', sql)
        self.assertIn('ADD GENERATED ALWAYS AS IDENTITY', sql)
        self.assertIn('FOREIGN KEY', sql)
        self.assertNotIn('INSERT INTO ', sql)
        self.assertNotIn('pg_catalog.setval(', sql)
        self.assertNotIn('pg_catalog.set_config(', sql)
        self.assertNotRegex(sql, r'(?m)^\s*(?:BEGIN;|COMMIT;|SET )')


if __name__ == '__main__':
    unittest.main()
