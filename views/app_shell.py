"""Shell único de navegación: un sidebar, un stack y módulos incrustados."""

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup, QFrame, QGraphicsScene, QGraphicsView, QHBoxLayout,
    QPushButton, QScrollArea, QStackedWidget, QToolTip, QVBoxLayout, QWidget,
)

from views.analytics_redesign_views import DemandView, PurchasePatternsView, SegmentationView
from views.app_theme import APP_PALETTE, APP_SHELL_STYLESHEET, FONT_FAMILY, ZeyverLogo, apply_theme
from views.core_inventory_views import DashboardView, ImportDataView, ProductsView, SalesView
from views.decision_redesign_views import ReportsView, SupplyView
from views.intelligence_redesign_views import CalendarView, SmartRecommendationsView
from views.tendencias_view import TrendsView
from views.ui_components import BrandWidget, LogoMark
from views.usuarios_view import UsuariosView


PAGE_ITEMS = (
    ('Dashboard', 'dashboard', 'home', DashboardView),
    ('Importar datos', 'importar', 'import', ImportDataView),
    ('Productos e inventario', 'productos', 'cube', ProductsView),
    ('Análisis de ventas', 'ventas', 'bars', SalesView),
    ('Segmentación', 'segmentacion', 'people', SegmentationView),
    ('Patrones de compra', 'patrones', 'pattern', PurchasePatternsView),
    ('Estimación de demanda', 'demanda', 'forecast', DemandView),
)
INTELLIGENCE_ITEMS = (
    ('Calendario comercial', 'calendario', 'calendar', CalendarView),
    ('Radar de tendencias', 'tendencias', 'radar', TrendsView),
    ('Recomendaciones inteligentes', 'recomendaciones_ia', 'spark', SmartRecommendationsView),
)
DECISION_ITEMS = (
    ('Abastecimiento', 'abastecimiento', 'supply', SupplyView),
    ('Reportes', 'reportes', 'report', ReportsView),
)
ADMIN_ITEMS = (
    ('Gestión de usuarios', 'usuarios', 'people', UsuariosView),
)


class NavButton(QPushButton):
    """Botón de navegación único, con el mismo estilo en todos los módulos."""

    def __init__(self, text, kind, child=False, expandable=False, parent=None):
        super().__init__(parent)
        self.label = text
        self.kind = kind
        self.child = child
        self.expandable = expandable
        self.expanded = False
        self.compact = False
        self.notification_count = 0
        self.dashboard_theme = True
        self.setCheckable(not expandable)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(38)

    def set_expanded(self, expanded):
        self.expanded = expanded
        self.update()

    def set_compact(self, compact):
        self.compact = compact
        self.setToolTip(f'{self.label} · {self.notification_count} solicitudes pendientes' if self.notification_count
                        else self.label if compact else '')
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        active = self.isChecked()
        if active:
            painter.setPen(Qt.NoPen)
            gradient = QLinearGradient(0, 0, self.width() - 1, 0)
            for position, color in APP_PALETTE['nav_gradient']:
                gradient.setColorAt(position, QColor(color))
            painter.setBrush(gradient)
            painter.drawRoundedRect(self.rect().adjusted(0, 1, 0, -1), 8, 8)
        elif self.underMouse():
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(APP_PALETTE['sidebar_hover']))
            painter.drawRoundedRect(self.rect().adjusted(0, 1, 0, -1), 8, 8)

        color = QColor(APP_PALETTE['ink'] if active else '#d4d7dc')
        icon_x = (self.width() - 20) / 2 if self.compact else 14 + (16 if self.child else 0)
        icon_rect = QRectF(icon_x, 9, 20, 20)
        self._draw_icon(painter, icon_rect, color)
        if not self.compact:
            painter.setPen(color)
            painter.setFont(QFont('Segoe UI', 8 if self.child else 9, QFont.DemiBold if active else QFont.Normal))
            painter.drawText(QRectF(47 + (16 if self.child else 0), 0, self.width() - 65, self.height()),
                             Qt.AlignVCenter, self.label)
        if self.expandable and not self.compact:
            painter.setPen(QPen(color, 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            x, y = self.width() - 17, self.height() / 2
            if self.expanded:
                painter.drawLine(QPointF(x - 4, y - 2), QPointF(x, y + 2))
                painter.drawLine(QPointF(x, y + 2), QPointF(x + 4, y - 2))
            else:
                painter.drawLine(QPointF(x - 2, y - 4), QPointF(x + 2, y))
                painter.drawLine(QPointF(x + 2, y), QPointF(x - 2, y + 4))
        if self.notification_count:
            badge = QRectF(self.width() - 20, 2, 18, 16) if self.compact else QRectF(self.width() - 30, 10, 24, 18)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(APP_PALETTE['dark'] if active else APP_PALETTE['accent_light']))
            painter.drawRoundedRect(badge, 8, 8)
            painter.setPen(QColor('#ffffff' if active else APP_PALETTE['dark']))
            painter.setFont(QFont('Segoe UI', 6, QFont.Bold))
            painter.drawText(badge, Qt.AlignCenter, str(self.notification_count) if self.notification_count < 10 else '9+')
        if self.hasFocus():
            painter.setPen(QPen(QColor('#ffad70'), 1))
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(self.rect().adjusted(1, 2, -1, -2), 7, 7)

    def _draw_icon(self, painter, rect, color):
        painter.setPen(QPen(color, 1.55, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.setBrush(Qt.NoBrush)
        x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()
        if self.kind == 'home':
            painter.drawPolyline([QPointF(x+2,y+9), QPointF(x+10,y+2), QPointF(x+18,y+9)])
            painter.drawRoundedRect(QRectF(x+4,y+8,w-8,h-7), 2, 2)
        elif self.kind == 'import':
            painter.drawRoundedRect(QRectF(x+3,y+5,w-6,h-5), 3, 3)
            painter.drawLine(QPointF(x+10,y+1),QPointF(x+10,y+12)); painter.drawLine(QPointF(x+6,y+8),QPointF(x+10,y+12)); painter.drawLine(QPointF(x+14,y+8),QPointF(x+10,y+12))
        elif self.kind == 'cube':
            painter.drawPolygon([QPointF(x+10,y+1), QPointF(x+18,y+5), QPointF(x+18,y+14), QPointF(x+10,y+19), QPointF(x+2,y+14), QPointF(x+2,y+5)])
            painter.drawLine(QPointF(x+2,y+5),QPointF(x+10,y+10)); painter.drawLine(QPointF(x+18,y+5),QPointF(x+10,y+10)); painter.drawLine(QPointF(x+10,y+10),QPointF(x+10,y+19))
        elif self.kind == 'bars':
            for index, height in enumerate((7, 13, 18, 11)):
                painter.drawLine(QPointF(x+2+index*5,y+19),QPointF(x+2+index*5,y+19-height))
        elif self.kind == 'people':
            painter.drawEllipse(QRectF(x+3,y+2,6,6)); painter.drawEllipse(QRectF(x+12,y+4,5,5)); painter.drawArc(QRectF(x,y+9,12,10),0,180*16); painter.drawArc(QRectF(x+9,y+10,10,8),0,180*16)
        elif self.kind == 'pattern':
            painter.drawRoundedRect(QRectF(x+2,y+2,8,8),1,1); painter.drawRoundedRect(QRectF(x+10,y+10,8,8),1,1); painter.drawLine(QPointF(x+8,y+9),QPointF(x+12,y+12))
        elif self.kind == 'forecast':
            painter.drawRoundedRect(QRectF(x+2,y+3,w-4,h-4),2,2); painter.drawPolyline([QPointF(x+5,y+15),QPointF(x+8,y+11),QPointF(x+11,y+13),QPointF(x+15,y+7)])
        elif self.kind == 'intel':
            painter.drawEllipse(QRectF(x+5,y+2,10,13)); painter.drawLine(QPointF(x+7,y+16),QPointF(x+13,y+16)); painter.drawLine(QPointF(x+8,y+19),QPointF(x+12,y+19)); painter.drawLine(QPointF(x+1,y+7),QPointF(x+3,y+8)); painter.drawLine(QPointF(x+17,y+8),QPointF(x+19,y+7))
        elif self.kind == 'calendar':
            painter.drawRoundedRect(QRectF(x+2,y+4,w-4,h-5),2,2); painter.drawLine(QPointF(x+2,y+9),QPointF(x+18,y+9)); painter.drawLine(QPointF(x+6,y+1),QPointF(x+6,y+6)); painter.drawLine(QPointF(x+14,y+1),QPointF(x+14,y+6))
        elif self.kind == 'radar':
            painter.drawEllipse(QRectF(x+2,y+2,16,16)); painter.drawEllipse(QRectF(x+6,y+6,8,8)); painter.drawLine(QPointF(x+10,y+10),QPointF(x+18,y+2))
        elif self.kind == 'spark':
            painter.drawLine(QPointF(x+10,y+1),QPointF(x+10,y+19)); painter.drawLine(QPointF(x+1,y+10),QPointF(x+19,y+10)); painter.drawLine(QPointF(x+4,y+4),QPointF(x+16,y+16)); painter.drawLine(QPointF(x+16,y+4),QPointF(x+4,y+16))
        elif self.kind == 'supply':
            painter.drawRoundedRect(QRectF(x+3,y+7,w-6,h-8),3,3); painter.drawArc(QRectF(x+6,y+1,8,10),0,180*16)
        elif self.kind == 'logout':
            painter.drawRoundedRect(QRectF(x+7,y+2,10,16),2,2)
            painter.drawLine(QPointF(x+2,y+10),QPointF(x+12,y+10))
            painter.drawLine(QPointF(x+2,y+10),QPointF(x+6,y+6))
            painter.drawLine(QPointF(x+2,y+10),QPointF(x+6,y+14))
        else:
            painter.drawRoundedRect(QRectF(x+3,y+1,w-6,h-2),2,2); painter.drawLine(QPointF(x+6,y+6),QPointF(x+14,y+6)); painter.drawLine(QPointF(x+6,y+10),QPointF(x+14,y+10)); painter.drawLine(QPointF(x+6,y+14),QPointF(x+12,y+14))


class ResponsivePageView(QGraphicsView):
    DESIGN_WIDTH = 1280
    DESIGN_HEIGHT = 945

    def __init__(self, page, parent=None):
        super().__init__(parent)
        self.page = page
        self.page.setFixedSize(self.DESIGN_WIDTH, self.DESIGN_HEIGHT)
        self.scene = QGraphicsScene(self)
        self.proxy = self.scene.addWidget(self.page)
        self.setScene(self.scene)
        self.setSceneRect(0, 0, self.DESIGN_WIDTH, self.DESIGN_HEIGHT)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        self.setBackgroundBrush(QColor(APP_PALETTE['background']))
        self.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.viewport().width() <= 0 or self.viewport().height() <= 0:
            return
        factor = min(self.viewport().width() / self.DESIGN_WIDTH, 1.0)
        self.resetTransform()
        self.scale(factor, factor)
        self.verticalScrollBar().setValue(0)


class NativePageView(QWidget):
    """Los controles administrativos y sus diálogos no se incrustan en una escena."""

    def __init__(self, page, parent=None):
        super().__init__(parent)
        self.page = page
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(page)


class AppShell(QWidget):
    logout_requested = Signal()

    PAGE_ITEMS = PAGE_ITEMS
    INTELLIGENCE_ITEMS = INTELLIGENCE_ITEMS
    DECISION_ITEMS = DECISION_ITEMS
    ADMIN_ITEMS = ADMIN_ITEMS

    def __init__(self, sesion):
        sesion.exigir('dashboard')
        super().__init__()
        self.sesion = sesion
        self.setWindowTitle('Zeyver Analytics')
        self.setMinimumSize(1120, 700)
        self.resize(1680, 945)
        self.sidebar_collapsed = False
        self.dashboard_active = True
        self.zeyver_active = True
        self._initial_sidebar_state_set = False
        self.setStyleSheet(self._styles())
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_sidebar())
        self.pages = QStackedWidget()
        self.page_views = {}
        self.page_labels = {}
        for _, key, _, view_class in self._page_items():
            page = view_class(self.sesion)
            apply_theme(page)
            if key == 'usuarios':
                page.reautenticar.connect(self.logout_requested.emit)
                page.solicitudes_actualizadas.connect(self._refresh_recovery)
            responsive_page = NativePageView(page) if isinstance(page, UsuariosView) else ResponsivePageView(page)
            self.page_views[key] = responsive_page
            self.pages.addWidget(responsive_page)
            self.page_indexes[key] = self.pages.count() - 1
        for label, key, _, _ in self._page_items():
            self.page_labels[key] = label
        self._conectar_inventario()
        root.addWidget(self.pages, 1)
        self._recovery_known = set()
        self._recovery_count = 0
        self._recovery_timer = QTimer(self)
        self._recovery_timer.setInterval(30000)
        self._recovery_timer.timeout.connect(self._refresh_recovery)
        from views.home_view import RecuperacionController
        self.recovery_controller = RecuperacionController(sesion, parent=self) if sesion.es_administrador and 'usuarios' in self.page_views else None
        if self.recovery_controller:
            self.recovery_controller.actualizado.connect(self._recovery_received)
            self.recovery_controller.fallo.connect(self.nav_buttons['usuarios'].setToolTip)

    def _page_items(self):
        items = self.PAGE_ITEMS + self.INTELLIGENCE_ITEMS + self.DECISION_ITEMS + self.ADMIN_ITEMS
        return tuple(item for item in items if self.sesion.puede(item[1]))

    def _allowed_items(self, items):
        return tuple(item for item in items if self.sesion.puede(item[1]))

    def _build_sidebar(self):
        sidebar = QFrame(objectName='sidebar')
        sidebar.setFixedWidth(242)
        self.sidebar = sidebar
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(2)
        sidebar_header = QWidget(objectName='sidebarHeader')
        sidebar_header.setFixedHeight(68)
        header_layout = QHBoxLayout(sidebar_header)
        header_layout.setContentsMargins(2, 0, 2, 0)
        header_layout.setSpacing(2)
        self.brand = BrandWidget()
        self.brand.setMaximumWidth(180)
        self.brand.setContentsMargins(8, 0, 0, 0)
        self.brand.hide()
        header_layout.addWidget(self.brand, 1)
        self.dashboard_brand = ZeyverLogo()
        self.dashboard_brand.setMaximumWidth(180)
        header_layout.addWidget(self.dashboard_brand, 1)
        self.compact_logo = LogoMark()
        self.compact_logo.setFixedSize(28, 42)
        self.compact_logo.hide()
        header_layout.addWidget(self.compact_logo)
        self.dashboard_compact_logo = ZeyverLogo(compact=True)
        self.dashboard_compact_logo.setFixedSize(28, 42)
        self.dashboard_compact_logo.hide()
        header_layout.addWidget(self.dashboard_compact_logo)
        self.sidebar_toggle = QPushButton('‹', objectName='sidebarToggle')
        self.sidebar_toggle.setToolTip('Contraer navegación')
        self.sidebar_toggle.setCursor(Qt.PointingHandCursor)
        self.sidebar_toggle.setFixedSize(24, 30)
        self.sidebar_toggle.clicked.connect(self._toggle_sidebar)
        header_layout.addWidget(self.sidebar_toggle)
        layout.addWidget(sidebar_header)
        layout.addSpacing(6)

        nav_scroll = QScrollArea(objectName='navScroll')
        nav_scroll.setWidgetResizable(True)
        nav_scroll.setFrameShape(QFrame.NoFrame)
        nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        nav_content = QWidget(objectName='navContent')
        nav_layout = QVBoxLayout(nav_content)
        nav_layout.setContentsMargins(0, 0, 0, 0)
        nav_layout.setSpacing(2)
        nav_scroll.setWidget(nav_content)
        layout.addWidget(nav_scroll, 1)

        self.page_indexes = {}
        self.nav_buttons = {}
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        for item in self._allowed_items(self.PAGE_ITEMS):
            nav_layout.addWidget(self._nav_button(item))

        intelligence_items = self._allowed_items(self.INTELLIGENCE_ITEMS)
        self.intelligence_button = NavButton('Inteligencia comercial', 'intel', expandable=True)
        self.intelligence_button.setVisible(bool(intelligence_items))
        self.intelligence_button.setEnabled(bool(intelligence_items))
        self.intelligence_button.clicked.connect(self._toggle_intelligence)
        nav_layout.addWidget(self.intelligence_button)
        self.intelligence_menu = QWidget(objectName='intelligenceMenu')
        submenu = QVBoxLayout(self.intelligence_menu)
        submenu.setContentsMargins(0, 7, 0, 7)
        submenu.setSpacing(5)
        for item in intelligence_items:
            submenu.addWidget(self._nav_button(item, child=True))
        self.intelligence_menu.hide()
        self.intelligence_menu.setMinimumHeight(48 * len(intelligence_items))
        nav_layout.addWidget(self.intelligence_menu)
        nav_layout.addSpacing(16)
        decision_separator = QFrame(objectName='navSectionDivider')
        decision_separator.setFixedHeight(1)
        nav_layout.addWidget(decision_separator)
        nav_layout.addSpacing(16)

        for item in self._allowed_items(self.DECISION_ITEMS):
            nav_layout.addWidget(self._nav_button(item))
        if self.sesion.es_administrador:
            for item in self.ADMIN_ITEMS:
                nav_layout.addWidget(self._nav_button(item))
        self.nav_buttons['dashboard'].setChecked(True)
        nav_layout.addStretch()

        separator = QFrame(objectName='sidebarLine')
        separator.setFixedHeight(1)
        layout.addWidget(separator)
        logout = NavButton('Cerrar sesión', 'logout')
        logout.setCheckable(False)
        logout.clicked.connect(self.logout_requested.emit)
        self.logout_button = logout
        layout.addWidget(logout)
        return sidebar

    def _nav_button(self, item, child=False):
        text, key, kind, _ = item
        button = NavButton(text, kind, child=child)
        self.nav_group.addButton(button)
        self.nav_buttons[key] = button
        button.clicked.connect(lambda checked=False, route=key: self._show_page(route))
        return button

    def _show_page(self, key):
        self.sesion.exigir(key)
        self.pages.setCurrentIndex(self.page_indexes[key])
        self.nav_buttons[key].setChecked(True)
        self.setWindowTitle(f"Zeyver · {self.page_labels[key]}")
        if key == 'usuarios':
            self.page_views[key].page.activar()
        if key in ('productos', 'dashboard'):
            self._refresh_inventory()
        importar = self.page_views.get('importar')
        if importar and isinstance(importar.page, ImportDataView):
            if key == 'importar':
                importar.page.activar()
            else:
                importar.page.desactivar()

    def _conectar_inventario(self):
        self._inventory_timer = QTimer(self)
        self._inventory_timer.setInterval(30000)
        self._inventory_timer.timeout.connect(self._refresh_visible_inventory)
        productos = self.page_views.get('productos')
        dashboard = self.page_views.get('dashboard')
        importar = self.page_views.get('importar')
        if productos and isinstance(productos.page, ProductsView):
            if dashboard and isinstance(dashboard.page, DashboardView):
                productos.page.stock_actualizado.connect(dashboard.page.actualizar_inventario)
            productos.page.registrar_ingreso.connect(self._ir_ingreso)
            if importar and isinstance(importar.page, ImportDataView):
                importar.page.inventario_actualizado.connect(self._refresh_inventory)

    def _refresh_inventory(self):
        productos = self.page_views.get('productos')
        if productos and isinstance(productos.page, ProductsView):
            productos.page.recargar()

    def _refresh_visible_inventory(self):
        if self.isVisible() and any(
            self.pages.currentWidget() is self.page_views.get(key)
            for key in ('dashboard', 'productos')
        ):
            self._refresh_inventory()

    def _ir_ingreso(self):
        self.sesion.exigir('importar.inventario', 'gestionar')
        self._show_page('importar')
        self.page_views['importar'].page._select_type(1)

    def _apply_dashboard_theme(self, enabled=True):
        """Compatibilidad: la marca Zeyver se aplica siempre, en cualquier módulo."""
        self.dashboard_active = True
        self.zeyver_active = True
        self.setStyleSheet(self._styles())
        for button in (*self.nav_buttons.values(), self.intelligence_button, self.logout_button):
            button.dashboard_theme = True
            button.update()
        self._update_brand_visibility()

    def _update_brand_visibility(self):
        self.brand.setVisible(False)
        self.compact_logo.setVisible(False)
        self.dashboard_brand.setVisible(not self.sidebar_collapsed)
        self.dashboard_compact_logo.setVisible(self.sidebar_collapsed)

    def _toggle_intelligence(self):
        if not self._allowed_items(self.INTELLIGENCE_ITEMS):
            return
        expanded = not self.intelligence_menu.isVisible()
        self.intelligence_menu.setVisible(expanded)
        self.intelligence_button.set_expanded(expanded)

    def _toggle_sidebar(self):
        self._set_sidebar_collapsed(not self.sidebar_collapsed)

    def _set_sidebar_collapsed(self, collapsed):
        self.sidebar_collapsed = collapsed
        self.sidebar.setFixedWidth(84 if collapsed else 242)
        self._update_brand_visibility()
        self.sidebar_toggle.setText('›' if collapsed else '‹')
        self.sidebar_toggle.setToolTip('Expandir navegación' if collapsed else 'Contraer navegación')
        self.logout_button.set_compact(collapsed)
        for button in self.nav_buttons.values():
            button.set_compact(collapsed)
        self.intelligence_button.set_compact(collapsed)

    def _refresh_recovery(self):
        if self.recovery_controller and self.isVisible():
            self.recovery_controller.ejecutar('notificaciones')

    def _update_recovery_notice(self):
        count = self._recovery_count
        button = self.nav_buttons['usuarios']
        button.notification_count = count
        button.setToolTip(f'Gestión de usuarios · {count} solicitudes de contraseña por revisar')
        button.setAccessibleDescription(f'{count} solicitudes de contraseña pendientes')
        button.update()
        self.page_views['usuarios'].page.actualizar_solicitudes_pendientes(count)

    def _recovery_received(self, resultado):
        ids = set(resultado['ids'])
        nuevas = ids - self._recovery_known
        self._recovery_known = ids
        self._recovery_count = resultado['pendientes']
        self._update_recovery_notice()
        users = self.page_views['usuarios']
        if self.isVisible() and self.pages.currentWidget() is users and users.page.tabs.currentIndex() == 1:
            users.page.solicitudes.cargar()
        if nuevas and self.isVisible():
            button = self.nav_buttons['usuarios']
            QToolTip.showText(button.mapToGlobal(button.rect().topRight()),
                              'Hay solicitudes por revisar en Gestión de usuarios → Solicitudes de contraseña.', button)

    def showEvent(self, event):
        super().showEvent(event)
        self._inventory_timer.start()
        QTimer.singleShot(0, self._refresh_visible_inventory)
        if self.recovery_controller:
            self._recovery_timer.start()
            QTimer.singleShot(0, self._refresh_recovery)
        if not self._initial_sidebar_state_set:
            self._initial_sidebar_state_set = True
            self._set_sidebar_collapsed(self.width() < 1500)

    def closeEvent(self, event):
        self._inventory_timer.stop()
        self._recovery_timer.stop()
        super().closeEvent(event)

    @staticmethod
    def _styles():
        return f'''
            QWidget {{ font-family: {FONT_FAMILY}; }}
            {APP_SHELL_STYLESHEET}
        '''


__all__ = ['AppShell', 'NavButton', 'NativePageView', 'ResponsivePageView']
