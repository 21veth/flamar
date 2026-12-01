import sys
from pathlib import Path

# Agregar el directorio raíz al path
root_dir = Path(__file__).parent
sys.path.append(str(root_dir))

from PySide6.QtWidgets import QApplication
from views.login_view import LoginView
from views.app_theme import install_filter_theme

def main():
    app = QApplication(sys.argv)
    app.setApplicationName('Zeyver Analytics')
    app.setStyle('Fusion')
    install_filter_theme(app)
    
    login_window = LoginView()
    login_window.show()
    
    sys.exit(app.exec())

if __name__ == '__main__':
    main()
