import os
import unittest
from unittest.mock import MagicMock, patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import psycopg
from PySide6.QtWidgets import QApplication, QLabel, QWidget

from config.roles import NOMBRES_ROLES, ROLES, permite
from models.sesion_usuario import SesionUsuario
from services.acceso_service import (
    ServicioAutorizado, OPERACIONES_PROVEEDORES, OPERACIONES_INVENTARIO,
)
from services.auth_service import AuthService
from services.historial_importaciones_service import HistorialImportacionesService
from services.usuarios_service import UsuariosService
from views.analytics_redesign_views import DemandView, SegmentationView
from views.core_inventory_views import ImportDataView, SalesView
from views.decision_redesign_views import ReportsView, SupplyView
from views.home_view import HomeView
from views.import_history_view import ImportHistoryView
from views.import_inventory_view import InventoryImportTab
from views.inventario_section_view import InventarioSectionView
from views.import_sales_view import SalesImportTab
from views.import_suppliers_view import SuppliersImportTab
from views.intelligence_redesign_views import CalendarView, SmartRecommendationsView
from views.tendencias_view import TrendsView
from views.usuarios_view import UsuarioDialog


class RolesTests(unittest.TestCase):
    def test_nombres_y_roles_exactos(self):
        self.assertEqual(ROLES, ('administrador', 'gerente_comercial', 'logistica', 'almacen', 'caja'))
        for rol, nombre in NOMBRES_ROLES.items():
            self.assertEqual(SesionUsuario(1, 'persona', rol).rol_mostrar, nombre)

    def test_roles_anteriores_desconocidos_y_acciones_no_declaradas_no_tienen_acceso(self):
        for rol in ('gerente', 'trabajador', '', None, 'Administrador', 'invitado'):
            for recurso in ('dashboard', 'usuarios', 'importar.ventas', 'reportes.ventas'):
                self.assertFalse(permite(rol, recurso))
        for rol in ROLES:
            self.assertFalse(permite(rol, 'demanda', 'borrar'))
            self.assertFalse(permite(rol, 'modulo_nuevo'))

    def test_gestion_usuarios_exclusiva_y_cinco_roles_asignables(self):
        repo = MagicMock()
        for rol in ROLES:
            servicio = UsuariosService(SesionUsuario(1, 'persona', rol), repo, MagicMock())
            if rol != 'administrador':
                for accion in ('crear', 'modificar', 'listar', 'eliminar'):
                    with self.assertRaises(PermissionError):
                        servicio.ejecutar(accion)
            else:
                for destino in ROLES:
                    servicio.ejecutar('crear', usuario='nuevo', rol=destino, activo=True,
                                     correo='nuevo@example.com', telefono='+51987654321')
                    self.assertEqual(repo.crear.call_args.args[3], destino)

    def test_matriz_importaciones(self):
        gestores = {'ventas': {'administrador', 'caja'},
                    'inventario': {'administrador', 'almacen'},
                    'proveedores': {'administrador', 'logistica'}}
        for tipo, autorizados in gestores.items():
            for rol in ROLES:
                self.assertEqual(permite(rol, f'importar.{tipo}', 'gestionar'), rol in autorizados)
        for tipo in gestores:
            self.assertTrue(permite('gerente_comercial', f'importar.{tipo}'))
        self.assertTrue(permite('logistica', 'importar.ventas'))
        self.assertTrue(permite('logistica', 'importar.inventario'))

    def test_almacen_consulta_ventas_y_caja_no_accede_al_analisis(self):
        self.assertTrue(permite('almacen', 'ventas'))
        self.assertFalse(permite('almacen', 'ventas', 'analisis_completo'))
        self.assertFalse(permite('caja', 'ventas'))
        # Quitar análisis no elimina las tareas operativas de caja.
        self.assertTrue(permite('caja', 'importar.ventas', 'gestionar'))
        self.assertTrue(permite('caja', 'reportes.ventas'))
        for rol in ('almacen', 'caja'):
            for recurso in ('calendario', 'tendencias', 'recomendaciones_ia'):
                self.assertFalse(permite(rol, recurso))
        for rol in ('administrador', 'gerente_comercial', 'logistica'):
            for recurso in ('ventas', 'calendario', 'tendencias', 'recomendaciones_ia'):
                self.assertTrue(permite(rol, recurso))

    def test_operaciones_protegidas_incluso_sin_interfaz(self):
        for operaciones, recurso, metodo, autorizado in (
            (OPERACIONES_PROVEEDORES, 'importar.proveedores', 'confirmar', 'logistica'),
            (OPERACIONES_INVENTARIO, 'importar.inventario', 'confirmar_y_guardar', 'almacen'),
        ):
            for rol in ROLES:
                repo = MagicMock()
                servicio = ServicioAutorizado(repo, SesionUsuario(1, 'persona', rol), recurso, operaciones)
                if rol in ('administrador', autorizado):
                    getattr(servicio, metodo)('datos')
                    getattr(repo, metodo).assert_called_once_with('datos')
                else:
                    with self.assertRaises(PermissionError):
                        getattr(servicio, metodo)('datos')
                    getattr(repo, metodo).assert_not_called()
                with self.assertRaises(PermissionError):
                    servicio.operacion_futura()

    def test_historial_consulta_no_invoca_repositorio_si_no_hay_permiso(self):
        repo = MagicMock()
        servicio = HistorialImportacionesService(SesionUsuario(1, 'caja', 'caja'), repo)
        with self.assertRaises(PermissionError):
            servicio.listar('proveedores')
        repo.listar.assert_not_called()
        servicio.listar('ventas')
        repo.listar.assert_called_once_with('ventas')

    def test_login_distingue_esquema_desactualizado_de_conexion(self):
        repo = MagicMock()
        repo.obtener_por_usuario.side_effect = psycopg.errors.UndefinedColumn('detalle privado')
        with self.assertRaisesRegex(ValueError, 'migrar_roles.py') as error:
            AuthService(repo).autenticar('persona', 'clave')
        self.assertNotIn('detalle privado', str(error.exception))


class RolesUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def vista(self, clase, rol):
        vista = clase(SesionUsuario(1, 'persona', rol))
        self.addCleanup(vista.deleteLater)
        self.addCleanup(vista.close)
        return vista

    def test_navegacion_filtra_y_bloquea_rutas_directas_para_cada_rol(self):
        items = HomeView.PAGE_ITEMS + HomeView.INTELLIGENCE_ITEMS + HomeView.DECISION_ITEMS + HomeView.ADMIN_ITEMS
        for rol in ROLES:
            with patch.object(HomeView, 'PAGE_ITEMS', tuple((a, b, c, lambda s: QWidget()) for a, b, c, _ in HomeView.PAGE_ITEMS)), \
                    patch.object(HomeView, 'INTELLIGENCE_ITEMS', tuple((a, b, c, lambda s: QWidget()) for a, b, c, _ in HomeView.INTELLIGENCE_ITEMS)), \
                    patch.object(HomeView, 'DECISION_ITEMS', tuple((a, b, c, lambda s: QWidget()) for a, b, c, _ in HomeView.DECISION_ITEMS)), \
                    patch('views.usuarios_view.UsuariosController'), \
                    patch('views.solicitudes_recuperacion_view.RecuperacionController'), \
                    patch('views.home_view.RecuperacionController'):
                home = self.vista(HomeView, rol)
            esperados = {key for _, key, _, _ in items if permite(rol, key)}
            self.assertEqual(set(home.nav_buttons), esperados)
            self.assertEqual(set(home.page_views), esperados)
            sin_inteligencia = rol in ('almacen', 'caja')
            self.assertEqual(home.intelligence_button.isHidden(), sin_inteligencia)
            self.assertEqual(home.intelligence_button.isEnabled(), not sin_inteligencia)
            if sin_inteligencia:
                home._toggle_intelligence()
                self.assertTrue(home.intelligence_menu.isHidden())
            for _, key, _, _ in items:
                if key not in esperados:
                    with self.assertRaises(PermissionError):
                        home._show_page(key)

    def test_formulario_cinco_roles_nombres_y_resumen(self):
        dialogo = UsuarioDialog(SesionUsuario(1, 'admin', 'administrador'))
        self.addCleanup(dialogo.deleteLater)
        self.assertEqual(dialogo.rol.count(), 5)
        for i, rol in enumerate(ROLES):
            self.assertEqual(dialogo.rol.itemData(i), rol)
            self.assertEqual(dialogo.rol.itemText(i), NOMBRES_ROLES[rol])
            dialogo.rol.setCurrentIndex(i)
            self.assertTrue(dialogo.resumen_rol.text())

    def test_importaciones_separan_historial_de_carga_y_no_crean_pantallas_prohibidas(self):
        for rol in ROLES:
            with patch('views.import_suppliers_view.ProveedoresImportController'), \
                    patch('views.import_suppliers_view.ComparacionesController'):
                view = self.vista(ImportDataView, rol)
            for i, tipo in enumerate(view.IMPORT_TYPES):
                recurso = f'importar.{tipo}'
                if not permite(rol, recurso):
                    self.assertFalse(view.type_cards[i].isEnabled())
                    with self.assertRaises(PermissionError):
                        view._select_type(i)
                elif tipo == 'inventario':
                    self.assertIsInstance(view.tabs[i], InventarioSectionView)
                    gestionar = permite(rol, recurso, 'gestionar')
                    self.assertEqual(view.tabs[i].registro is not None, gestionar)
                    self.assertEqual(view.tabs[i].registro_button.isEnabled(), gestionar)
                    self.assertEqual(view.tabs[i].paginas.currentIndex(), 0 if gestionar else 1)
                elif tipo != 'catalogo':
                    self.assertEqual(isinstance(view.tabs[i], ImportHistoryView), not permite(rol, recurso, 'gestionar'))

    def test_construccion_directa_tambien_rechaza_modulos_y_cargas(self):
        for clase, rol in ((SegmentationView, 'caja'), (SalesView, 'caja'),
                           (SupplyView, 'caja')):
            with self.assertRaises(PermissionError):
                clase(SesionUsuario(1, 'persona', rol))
        for clase, rol in ((SuppliersImportTab, 'gerente_comercial'),
                           (InventoryImportTab, 'logistica'), (SalesImportTab, 'almacen')):
            with self.assertRaises(PermissionError):
                clase(sesion=SesionUsuario(1, 'persona', rol))

    def test_inteligencia_prohibida_tambien_por_construccion_directa(self):
        for rol in ('almacen', 'caja'):
            for clase in (CalendarView, SmartRecommendationsView, TrendsView):
                with self.subTest(rol=rol, clase=clase), self.assertRaises(PermissionError):
                    clase(SesionUsuario(1, 'persona', rol))

    def test_almacen_tiene_vista_basica_de_ventas(self):
        view = self.vista(SalesView, 'almacen')
        textos = [label.text() for label in view.findChildren(QLabel)]
        self.assertIn('Resumen básico de ventas · Datos demostrativos.', textos)
        self.assertNotIn('Insight de ventas', textos)

    def test_solo_logistica_y_administrador_generan_demanda_y_abastecimiento(self):
        for rol in ('administrador', 'gerente_comercial', 'logistica', 'almacen'):
            demanda = self.vista(DemandView, rol)
            supply = self.vista(SupplyView, rol)
            autorizado = rol in ('administrador', 'logistica')
            self.assertEqual(demanda.update_button.isEnabled(), autorizado)
            if not autorizado:
                with self.assertRaises(PermissionError):
                    demanda._update_estimate()
                with self.assertRaises(PermissionError):
                    supply._generate_plan()

    def test_reportes_de_almacen_y_logistica_no_filtran_ventas(self):
        esperados = {'almacen': (1,), 'caja': (0,), 'logistica': (1, 2, 4, 5)}
        for rol, indices in esperados.items():
            view = self.vista(ReportsView, rol)
            self.assertEqual(view.allowed_reports, indices)
            self.assertEqual(view.filters[0].count(), len(indices))
            for i in indices:
                view._select_report(i)
                self.assertEqual(view.report_title.text(), view.REPORTS[i][1])
            for i in set(range(6)) - set(indices):
                with self.assertRaises(PermissionError):
                    view._select_report(i)
            if rol != 'caja':
                self.assertNotIn('Ventas totales', [label.text() for label in view.report_panel.findChildren(QLabel)])


if __name__ == '__main__':
    unittest.main()
