from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import (
    QCheckBox, QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from controllers.login_controller import LoginController
from views.app_theme import ZeyverLogo, zeyver_stylesheet
from views.home_view import HomeView
from views.recuperacion_dialog import RecuperacionDialog
from views.password_dialogs import CambioPasswordDialog


class LoginLogo(ZeyverLogo):
    """La marca original sin el rectángulo negro, para superponerla a la foto."""

    _artwork = None

    def __init__(self, parent=None):
        super().__init__(parent=parent)
        if LoginLogo._artwork is None and not self.pixmap.isNull():
            source = self.pixmap
            image = source.copy(
                round(source.width() * 180 / 1080), round(source.height() * 380 / 1080),
                round(source.width() * 720 / 1080), round(source.height() * 290 / 1080),
            ).toImage().convertToFormat(QImage.Format_RGBA8888)
            pixels = image.bits()
            for offset in range(0, image.sizeInBytes(), 4):
                red, green, blue = pixels[offset:offset + 3]
                brightness = max(red, green, blue)
                alpha = max(0, brightness - 8)
                pixels[offset + 3] = round(alpha * 255 / 247)
                if alpha:
                    for channel, value in enumerate((red, green, blue)):
                        pixels[offset + channel] = min(255, max(0, round((value - 8) * 255 / alpha)))
            LoginLogo._artwork = QPixmap.fromImage(image)
        if LoginLogo._artwork is not None:
            self.pixmap = LoginLogo._artwork

    def paintEvent(self, event):
        if self.pixmap.isNull():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        size = self.pixmap.size().scaled(self.size(), Qt.KeepAspectRatio)
        target = QRectF(0, 0, size.width(), size.height())
        target.moveCenter(QRectF(self.rect()).center())
        painter.drawPixmap(target, self.pixmap, QRectF(self.pixmap.rect()))


class HeroPanel(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent, objectName='hero')
        self.background = QPixmap(str(Path(__file__).resolve().parents[1] / 'assets' / 'images' / 'personitas2.png'))
        self.artwork = self._compose_artwork()
        self.setMinimumWidth(470)
        layout = QVBoxLayout(self)
        self.content_layout = layout
        layout.setContentsMargins(48, 36, 48, 34)
        layout.setSpacing(16)
        self.logo = LoginLogo()
        self.logo.setFixedSize(230, 94)
        layout.addWidget(self.logo, alignment=Qt.AlignLeft)
        layout.addStretch(2)

        heading = QHBoxLayout()
        heading.setSpacing(13)
        accent = QFrame(objectName='heroAccent')
        accent.setFixedSize(28, 3)
        heading.addWidget(accent)
        eyebrow = QLabel('INTELIGENCIA COMERCIAL', objectName='heroEyebrow')
        heading.addWidget(eyebrow)
        heading.addStretch()
        layout.addLayout(heading)
        title = QLabel('Inventario bajo control.\nDecisiones con visión.', objectName='heroTitle')
        title.setWordWrap(True)
        layout.addWidget(title)
        subtitle = QLabel(
            'Convierte tus ventas, temporadas y señales del mercado en decisiones claras para comprar mejor y vender más.',
            objectName='heroSubtitle',
        )
        subtitle.setWordWrap(True)
        subtitle.setMaximumWidth(720)
        layout.addWidget(subtitle)
        layout.addStretch()
        divider = QFrame(objectName='heroDivider')
        divider.setFixedHeight(1)
        layout.addWidget(divider)
        layout.addWidget(QLabel('MENOS INCERTIDUMBRE. MÁS VISIÓN.', objectName='heroFooter'))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        scale = min(self.width() / 946, self.height() / 900)
        margin = round(60 * scale)
        self.content_layout.setContentsMargins(margin, round(48 * scale), round(52 * scale), round(40 * scale))
        self.content_layout.setSpacing(round(18 * scale))
        self.logo.setFixedSize(round(284 * scale), round(116 * scale))
        self.setStyleSheet(f'''
            QLabel#heroTitle {{ font-size: {round(47 * scale)}px; }}
            QLabel#heroSubtitle {{ font-size: {round(19 * scale)}px; }}
            QLabel#heroEyebrow {{ font-size: {round(14 * scale)}px; }}
            QLabel#heroFooter {{ font-size: {round(13 * scale)}px; }}
        ''')

    def _compose_artwork(self):
        """Adapta el arte vertical al encuadre de loginmejor sin estirar personas.

        El original tiene más espacio oscuro arriba. El encuadre acerca al equipo;
        la gráfica se recompone aparte para no perder sus destellos al recortar.
        """
        if self.background.isNull():
            return QPixmap()
        width, height = self.background.width(), self.background.height()
        artwork = QPixmap(946, 900)
        artwork.fill(QColor('#100c08'))
        painter = QPainter(artwork)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        source_height = height * .685
        source_width = source_height * 946 / 900
        source = QRectF((width - source_width) / 2 + 43, height * .285, source_width, source_height)
        painter.drawPixmap(QRectF(artwork.rect()), self.background, source)

        chart = QImage(526, 246, QImage.Format_ARGB32_Premultiplied)
        chart.fill(Qt.transparent)
        chart_painter = QPainter(chart)
        chart_painter.setRenderHint(QPainter.SmoothPixmapTransform)
        chart_painter.drawPixmap(QRectF(chart.rect()), self.background,
                                 QRectF(width * .445, height * .207, width * .555, height * .207))
        chart_painter.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        left_fade = QLinearGradient(0, 0, 70, 0)
        left_fade.setColorAt(0, QColor(0, 0, 0, 0))
        left_fade.setColorAt(1, QColor(0, 0, 0, 255))
        chart_painter.fillRect(chart.rect(), left_fade)
        bottom_fade = QLinearGradient(0, 210, 0, 246)
        bottom_fade.setColorAt(0, QColor(0, 0, 0, 255))
        bottom_fade.setColorAt(1, QColor(0, 0, 0, 0))
        chart_painter.fillRect(chart.rect(), bottom_fade)
        chart_painter.end()
        painter.drawImage(QPointF(420, 0), chart)

        # Aísla las ondas: no superpone un rectángulo del fondo del original.
        ribbons = self.background.copy(
            round(width * .552), 0, round(width * .448), round(height * .24),
        ).toImage().convertToFormat(QImage.Format_RGBA8888)
        pixels = ribbons.bits()
        for y in range(ribbons.height()):
            for x in range(ribbons.width()):
                offset = y * ribbons.bytesPerLine() + x * 4
                red, green = pixels[offset:offset + 2]
                alpha = min(255, max(0, (red - green * 1.5 - 22) * 4))
                edge_fade = min(1, x / 48, (ribbons.height() - y) / 24)
                pixels[offset + 3] = round(alpha * edge_fade)
        painter.setCompositionMode(QPainter.CompositionMode_Screen)
        painter.drawImage(QRectF(470, -130, 476, 320), ribbons)
        painter.end()
        return artwork

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.fillRect(self.rect(), QColor('#18100b'))
        if not self.background.isNull() and not self.artwork.isNull():
            # Mantiene la proporción de la composición al cambiar de ventana.
            scale = max(self.width() / self.artwork.width(), self.height() / self.artwork.height())
            source = QRectF(0, 0, self.width() / scale, self.height() / scale)
            source.moveCenter(QRectF(self.artwork.rect()).center())
            painter.drawPixmap(QRectF(self.rect()), self.artwork, source)

        # Anclado al panel para que ampliar la imagen no recorte el destello.
        corner_glow = QRadialGradient(QPointF(0, -10), self.width() * .20)
        corner_glow.setColorAt(0, QColor(255, 65, 0, 165))
        corner_glow.setColorAt(.4, QColor(255, 65, 0, 45))
        corner_glow.setColorAt(1, QColor(255, 65, 0, 0))
        painter.fillRect(self.rect(), corner_glow)

        shade = QLinearGradient(0, 0, 0, self.height())
        shade.setColorAt(0, QColor(12, 8, 5, 0))
        shade.setColorAt(.48, QColor(12, 8, 5, 0))
        shade.setColorAt(.75, QColor(12, 8, 5, 85))
        shade.setColorAt(.88, QColor(12, 8, 5, 0))
        shade.setColorAt(1, QColor(12, 8, 5, 0))
        painter.fillRect(self.rect(), shade)
        side_shade = QLinearGradient(0, 0, self.width(), 0)
        side_shade.setColorAt(0, QColor(12, 8, 5, 45))
        side_shade.setColorAt(.55, QColor(12, 8, 5, 0))
        side_shade.setColorAt(1, QColor(12, 8, 5, 0))
        painter.fillRect(self.rect(), side_shade)

        # Las ondas y los brillos son los del propio arte, no líneas añadidas.
        painter.setPen(QPen(QColor(255, 255, 255, 30), 1))
        painter.drawLine(QPointF(self.width() - 1, 0), QPointF(self.width() - 1, self.height()))


class LoginView(QWidget):
    def __init__(self, auth_service=None):
        super().__init__()
        self.setWindowTitle('Zeyver · Iniciar sesión')
        self.setMinimumSize(720, 560)
        self.resize(1280, 760)
        self.home_view = None
        self.recovery_dialog = None
        self.cambio_dialog = None
        self._cambio_pendiente = None
        self._controller = LoginController(auth_service)
        self._controller.autenticado.connect(self._on_autenticado)
        self._controller.cambio_requerido.connect(self._on_cambio_requerido)
        self._controller.fallo.connect(self._on_fallo)
        self._controller.finalizado.connect(self._on_finalizado)
        self._pending_close = False
        self.setStyleSheet(self._styles())

        self.root = QHBoxLayout(self)
        self.root.setContentsMargins(0, 0, 0, 0)
        self.root.setSpacing(0)
        self.hero = HeroPanel()
        self.root.addWidget(self.hero, 63)
        self.root.addWidget(self._build_access_panel(), 37)

    def _build_access_panel(self):
        panel = QFrame(objectName='accessPanel')
        outer = QVBoxLayout(panel)
        self.access_layout = outer
        outer.setContentsMargins(32, 28, 32, 26)
        outer.setSpacing(12)
        outer.addStretch()

        self.mobile_brand = QFrame(objectName='mobileBrand')
        self.mobile_brand.setFixedSize(208, 84)
        brand_layout = QHBoxLayout(self.mobile_brand)
        brand_layout.setContentsMargins(16, 6, 16, 6)
        self.mobile_logo = LoginLogo()
        brand_layout.addWidget(self.mobile_logo)
        self.mobile_brand.hide()
        outer.addWidget(self.mobile_brand, alignment=Qt.AlignHCenter)

        card = QFrame(objectName='loginCard')
        self.login_card = card
        card.setMinimumWidth(400)
        card.setMaximumWidth(514)
        shadow = QGraphicsDropShadowEffect(card)
        shadow.setBlurRadius(40)
        shadow.setOffset(0, 12)
        shadow.setColor(QColor(8, 8, 8, 18))
        card.setGraphicsEffect(shadow)
        form = QVBoxLayout(card)
        self.form_layout = form
        form.setContentsMargins(32, 30, 32, 28)
        form.setSpacing(9)

        form.addWidget(QLabel('TU ESPACIO DE TRABAJO', objectName='loginEyebrow'))
        form.addSpacing(2)
        form.addWidget(QLabel('Bienvenido de nuevo', objectName='loginTitle'))
        intro = QLabel('Ingresa tus credenciales para continuar a tu espacio de análisis.', objectName='loginSubtitle')
        intro.setWordWrap(True)
        form.addWidget(intro)
        form.addSpacing(18)

        form.addWidget(QLabel('Usuario', objectName='fieldLabel'))
        self.user_input = QLineEdit()
        self.user_input.setMinimumHeight(48)
        self.user_input.setPlaceholderText('Ingresa tu usuario')
        self.user_input.setClearButtonEnabled(True)
        form.addWidget(self.user_input)
        form.addSpacing(8)

        form.addWidget(QLabel('Contraseña', objectName='fieldLabel'))
        self.password_input = QLineEdit()
        self.password_input.setMinimumHeight(48)
        self.password_input.setPlaceholderText('Ingresa tu contraseña')
        self.password_input.setEchoMode(QLineEdit.Password)
        self.password_input.returnPressed.connect(self.handle_login)
        form.addWidget(self.password_input)

        options = QHBoxLayout()
        remember = QCheckBox('Mantener sesión iniciada')
        remember.setChecked(False)
        remember.setEnabled(False)
        options.addWidget(remember)
        options.addStretch()
        forgot = QPushButton('¿Olvidaste tu contraseña?', objectName='linkButton')
        forgot.setCursor(Qt.PointingHandCursor)
        forgot.clicked.connect(self._show_recovery)
        self.recovery_button = forgot
        options.addWidget(forgot)
        form.addLayout(options)
        form.addSpacing(12)

        login = QPushButton('Entrar a Zeyver  →', objectName='loginButton')
        login.setMinimumHeight(48)
        login.setCursor(Qt.PointingHandCursor)
        login.clicked.connect(self.handle_login)
        self.login_button = login
        form.addWidget(login)
        form.addSpacing(14)

        security = QLabel('Acceso seguro · Datos protegidos', objectName='security')
        security.setAlignment(Qt.AlignCenter)
        form.addWidget(security)
        outer.addWidget(card, alignment=Qt.AlignHCenter)
        outer.addStretch()
        outer.addWidget(QLabel('© 2026 Zeyver Analytics', objectName='copyright'), alignment=Qt.AlignHCenter)
        return panel

    def resizeEvent(self, event):
        super().resizeEvent(event)
        narrow = self.width() < 980
        self.hero.setVisible(not narrow)
        self.mobile_brand.setVisible(narrow)
        short = narrow and self.height() < 680
        scale = 1 if narrow else max(1, min(self.width() / 1280, self.height() / 700, 1.27))
        self.login_card.setFixedWidth(max(400, min(514, round(self.width() * 514 / 1750))))
        self.login_card.setStyleSheet(f'''
            QLabel#loginTitle {{ font-size: {round(27 * scale)}px; }}
            QLabel#loginSubtitle, QLineEdit {{ font-size: {round(12 * scale)}px; }}
            QLabel#fieldLabel {{ font-size: {round(11 * scale)}px; }}
            QLabel#loginEyebrow, QCheckBox, QPushButton#linkButton {{ font-size: {round(9 * scale)}px; }}
            QPushButton#loginButton {{ font-size: {round(13 * scale)}px; }}
            QLabel#security {{ font-size: {round(10 * scale)}px; }}
        ''')
        for control in (self.user_input, self.password_input, self.login_button):
            control.setMinimumHeight(round(48 * scale))
        self.mobile_brand.setFixedSize(176 if short else 208, 64 if short else 84)
        if short:
            self.access_layout.setContentsMargins(24, 12, 24, 12)
            self.form_layout.setContentsMargins(28, 20, 28, 20)
        else:
            self.access_layout.setContentsMargins(32, 28, 32, 26)
            self.form_layout.setContentsMargins(round(32 * scale), round(30 * scale), round(32 * scale), round(28 * scale))
        self.access_layout.setSpacing(8 if short else 12)
        self.form_layout.setSpacing(4 if short else round(9 * scale + 7 * (scale - 1)))

    def handle_login(self):
        if self.cambio_dialog is not None:
            return
        username = self.user_input.text().strip()
        password = self.password_input.text()
        if not username or not password:
            QMessageBox.warning(self, 'Campos incompletos', 'Completa el usuario y la contraseña.')
            return
        if not self._controller.autenticar(username, password):
            return
        self.login_button.setEnabled(False)
        self.user_input.setEnabled(False)
        self.password_input.setEnabled(False)
        self.recovery_button.setEnabled(False)

    def _on_autenticado(self, sesion):
        if self._pending_close:
            return
        self.password_input.clear()
        if self.cambio_dialog:
            self.cambio_dialog.establecer_ocupado(False)
            self.cambio_dialog.accept()
        if self.home_view is not None:
            self.home_view.close()
            self.home_view.deleteLater()
            self.home_view = None
        self.home_view = HomeView(sesion)
        self.home_view.logout_requested.connect(self.handle_logout)
        self.home_view.show()
        self.close()

    def _on_fallo(self, mensaje):
        if self._pending_close:
            return
        if self.cambio_dialog:
            self.cambio_dialog.mostrar_error(mensaje)
        else:
            QMessageBox.warning(self, 'Inicio de sesión', mensaje)

    def _on_finalizado(self):
        if self.cambio_dialog:
            self.cambio_dialog.establecer_ocupado(False)
        self.login_button.setEnabled(True)
        self.user_input.setEnabled(True)
        self.password_input.setEnabled(True)
        self.recovery_button.setEnabled(True)
        self.password_input.clear()
        self.password_input.setFocus()
        if self._pending_close:
            self.close()

    def _on_cambio_requerido(self, pendiente):
        if self._pending_close:
            self._controller.cancelar_cambio(pendiente.token)
            return
        self.password_input.clear()
        self._cambio_pendiente = pendiente
        self.cambio_dialog = CambioPasswordDialog(pendiente.usuario, self)
        self.cambio_dialog.guardar.connect(self._guardar_password_inicial)
        self.cambio_dialog.finished.connect(self._cerrar_cambio)
        self.cambio_dialog.open()

    def _guardar_password_inicial(self, nueva, confirmacion):
        if self._cambio_pendiente and self._controller.cambiar_password(self._cambio_pendiente.token, nueva, confirmacion):
            self.cambio_dialog.establecer_ocupado(True)

    def _cerrar_cambio(self, _resultado):
        if self._cambio_pendiente:
            self._controller.cancelar_cambio(self._cambio_pendiente.token)
        self._cambio_pendiente = None
        dialogo, self.cambio_dialog = self.cambio_dialog, None
        if dialogo:
            dialogo.deleteLater()
        self.password_input.clear()

    def handle_logout(self):
        self._pending_close = False
        if self.home_view is not None:
            self.home_view.close()
            self.home_view.deleteLater()
            self.home_view = None
        self.password_input.clear()
        self.show()
        self.activateWindow()

    def _show_recovery(self):
        if self._controller.en_progreso():
            return
        if self.recovery_dialog is None:
            self.recovery_dialog = RecuperacionDialog(self.user_input.text().strip(), parent=self)
            self.recovery_dialog.finished.connect(self._close_recovery)
        self.recovery_dialog.open()

    def _close_recovery(self, _resultado):
        dialogo, self.recovery_dialog = self.recovery_dialog, None
        if dialogo:
            dialogo.deleteLater()

    def closeEvent(self, event):
        if self._controller.en_progreso():
            event.ignore()
            self._pending_close = True
            self.hide()
            return
        self._pending_close = False
        if self.cambio_dialog:
            self.cambio_dialog.reject()
        event.accept()

    @staticmethod
    def _styles():
        return zeyver_stylesheet('''
            QWidget { color: #24272b; font-family: "Segoe UI Variable", "Segoe UI"; }
            QFrame#hero { border: none; }
            QFrame#heroAccent { background: #ff4f12; border: none; }
            QLabel#heroEyebrow { color: #ff4f12; font-size: 10px; font-weight: 700; letter-spacing: 2px; }
            QLabel#heroTitle { color: #ffffff; font-size: 36px; font-weight: 800; }
            QLabel#heroSubtitle { color: rgba(242,238,232,1); font-size: 14px; }
            QFrame#heroDivider { background: rgba(255,255,255,0.22); border: none; }
            QLabel#heroFooter { color: rgba(228,222,214,1); font-size: 9px; font-weight: 600; letter-spacing: 1px; }
            QFrame#accessPanel { background: #f7f8f9; border: none; }
            QFrame#loginCard { background: #ffffff; border: 1px solid #e1e4e8; border-radius: 18px; }
            QLabel#loginEyebrow { color: rgb(237,65,0); font-size: 9px; font-weight: 700; letter-spacing: 1px; }
            QLabel#loginTitle { color: #24272b; font-size: 27px; font-weight: 800; }
            QLabel#loginSubtitle { color: #62676e; font-size: 12px; }
            QLabel#fieldLabel { color: #454b53; font-size: 11px; font-weight: 700; }
            QLineEdit { color: #24272b; background: #f7f8f9; border: 1px solid #d7dade; border-radius: 9px; padding: 14px; font-size: 12px; selection-background-color: #ffdbc2; selection-color: #24272b; }
            QLineEdit:hover { border-color: #969ca4; }
            QLineEdit:focus { background: #ffffff; border: 1px solid #ff4f12; }
            QLineEdit:disabled { color: #969ca4; background: #f1f2f4; }
            QCheckBox { color: #62676e; font-size: 9px; spacing: 7px; }
            QCheckBox:disabled { color: #62676e; }
            QCheckBox::indicator { width: 13px; height: 13px; border: 1px solid #c1c5cb; border-radius: 4px; background: #f7f8f9; }
            QCheckBox::indicator:checked { background: #ff4f12; border-color: #ff4f12; }
            QPushButton#linkButton { color: rgb(237,65,0); background: transparent; border: none; font-size: 9px; font-weight: 650; padding: 5px 0; }
            QPushButton#linkButton:hover { color: #8c2e08; }
            QPushButton#linkButton:focus { border: 1px solid #ff8a24; border-radius: 4px; }
            QPushButton#loginButton { color: #ffffff; background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgb(237,61,0), stop:1 rgb(244,73,0)); border: 1px solid rgb(244,73,0); border-radius: 14px; padding: 14px; font-size: 13px; font-weight: 750; }
            QPushButton#loginButton:hover { background: rgb(255,83,10); border-color: rgb(255,83,10); }
            QPushButton#loginButton:pressed { background: #94350b; border-color: #94350b; }
            QPushButton#loginButton:focus { border: 1px solid #24272b; }
            QPushButton#loginButton:disabled { background: #e7e9ed; border-color: #e7e9ed; color: #62676e; }
            QLabel#security, QLabel#copyright { color: #62676e; font-size: 10px; }
            QFrame#mobileBrand { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgb(75,25,4), stop:0.5 rgb(18,12,8), stop:1 rgb(112,36,3)); border: 1px solid rgba(255,106,12,0.28); border-radius: 12px; }
        ''')


__all__ = ['LoginView']
