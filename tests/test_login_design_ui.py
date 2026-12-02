import os
from pathlib import Path
import unittest
from unittest.mock import MagicMock

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication, QFrame, QLabel

from views.app_theme import APP_PALETTE, ZeyverLogo
from views.login_view import LoginView
from views.ui_components import BrandWidget, LogoMark


class LoginDesignUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.view = LoginView(auth_service=MagicMock())
        self.addCleanup(self.view.deleteLater)
        self.addCleanup(self.view.close)
        self.view.show()
        self.app.processEvents()

    def resize(self, width, height):
        self.view.resize(width, height)
        self.app.processEvents()
        self.app.processEvents()

    def test_logo_oficial_en_ambas_presentaciones_sin_marca_sintetica(self):
        logos = self.view.findChildren(ZeyverLogo)
        self.assertEqual(len(logos), 2)
        self.assertTrue(all(not logo.pixmap.isNull() for logo in logos))
        self.assertEqual(self.view.findChildren(BrandWidget), [])
        self.assertEqual(self.view.findChildren(LogoMark), [])

    def test_hero_usa_personitas2_como_en_loginmejor(self):
        expected = QPixmap(str(Path(__file__).resolve().parents[1] / 'assets' / 'images' / 'personitas2.png'))
        self.assertFalse(self.view.hero.background.isNull())
        self.assertEqual(self.view.hero.background.toImage(), expected.toImage())
        image = self.view.hero.grab().toImage()
        self.assertNotEqual(image.pixelColor(image.width() - 24, 32).name(), APP_PALETTE['sidebar'])
        self.assertNotEqual(image.pixelColor(32, 32), image.pixelColor(image.width() // 2, 32))
        self.assertIn(APP_PALETTE['accent'], self.view.styleSheet())

    def test_logo_sobre_fotografia_no_conserva_rectangulo_negro(self):
        image = self.view.hero.logo.pixmap.toImage()
        self.assertTrue(image.hasAlphaChannel())
        self.assertEqual(image.pixelColor(0, 0).alpha(), 0)
        self.assertTrue(any(image.pixelColor(x, image.height() // 2).alpha() > 240
                            for x in range(image.width())))

    def test_destellos_naranjas_superiores_y_ondas_inferiores_no_se_apagan(self):
        self.resize(1750, 900)
        image = self.view.hero.grab().toImage()
        for name, bounds in (
            ('grafica superior', (640, 24, 940, 185)),
            ('ondas inferiores', (400, 740, 940, 895)),
        ):
            with self.subTest(region=name):
                left, top, right, bottom = bounds
                orange_pixels = 0
                for y in range(top, bottom):
                    for x in range(left, right):
                        color = image.pixelColor(x, y)
                        if color.red() > 180 and color.green() > 45 and color.blue() < 70:
                            orange_pixels += 1
                self.assertGreater(orange_pixels, 30)
        corner = image.pixelColor(0, 0)
        self.assertGreater(corner.red(), 70)
        self.assertGreater(corner.red(), corner.green() * 2)

    def test_formulario_y_textos_visibles_sin_cuadritos_en_escritorio(self):
        for width, height in ((980, 700), (1280, 760), (1750, 900)):
            with self.subTest(size=(width, height)):
                self.resize(width, height)
                self.assertTrue(self.view.hero.isVisible())
                self.assertEqual(self.view.size().toTuple(), (width, height))
                self.assertEqual(self.view.hero.findChildren(QFrame, 'featureCard'), [])
                labels = self.view.hero.findChildren(QLabel)
                self.assertTrue(any('Inventario bajo control.' in label.text() for label in labels))
                self.assertFalse(any(label.text() in ('Demanda', 'Inventario', 'Tendencias') for label in labels))
                for name in ('heroTitle', 'heroSubtitle', 'heroFooter'):
                    label = self.view.hero.findChild(QLabel, name)
                    self.assertTrue(self.view.hero.contentsRect().contains(label.geometry()))
                for widget in (self.view.user_input, self.view.password_input, self.view.login_button):
                    self.assertTrue(self.view.login_card.contentsRect().contains(widget.geometry()))
                self.assertTrue(self.view.rect().contains(self.view.login_card.mapTo(self.view, self.view.login_card.rect().bottomRight())))

    def test_foto_faltante_conserva_fondo_y_formulario(self):
        self.view.hero.background = QPixmap()
        self.assertTrue(self.view.hero._compose_artwork().isNull())
        image = self.view.hero.grab().toImage()
        self.assertFalse(image.isNull())
        self.assertGreater(image.pixelColor(32, 32).lightness(), 0)
        self.assertTrue(self.view.login_button.isVisible())

    def test_imagen_ocupa_mas_espacio_sin_achicar_formulario(self):
        for width, height, card_width in ((1280, 760, 400), (1750, 900, 514)):
            with self.subTest(size=(width, height)):
                self.resize(width, height)
                panel = self.view.findChild(QFrame, 'accessPanel')
                self.assertGreaterEqual(self.view.hero.width(), width * .60)
                self.assertLessEqual(panel.width(), width * .40)
                self.assertEqual(self.view.login_card.width(), card_width)
                self.assertTrue(panel.contentsRect().contains(self.view.login_card.geometry()))

    def test_vista_compacta_conserva_campos_y_boton_sin_recortar(self):
        self.resize(720, 560)
        self.assertFalse(self.view.hero.isVisible())
        self.assertTrue(self.view.mobile_logo.isVisible())
        self.assertLessEqual(self.view.minimumSizeHint().height(), self.view.height())
        card = self.view.findChild(QFrame, 'loginCard')
        security = card.findChild(QLabel, 'security')
        for widget in (self.view.user_input, self.view.password_input, self.view.login_button, security):
            self.assertTrue(widget.isVisible())
            self.assertTrue(card.contentsRect().contains(widget.geometry()))
        for widget in (self.view.user_input, self.view.password_input, self.view.login_button):
            self.assertGreaterEqual(widget.height(), 48)

    def test_volver_a_escritorio_restaura_distribucion_y_conserva_credenciales(self):
        self.view.user_input.setText('persona')
        self.view.password_input.setText('secreto')
        self.resize(720, 560)
        self.resize(1280, 760)
        self.assertTrue(self.view.hero.isVisible())
        self.assertFalse(self.view.mobile_brand.isVisible())
        self.assertEqual(self.view.form_layout.spacing(), 9)
        self.assertEqual(self.view.user_input.text(), 'persona')
        self.assertEqual(self.view.password_input.text(), 'secreto')


if __name__ == '__main__':
    unittest.main()
