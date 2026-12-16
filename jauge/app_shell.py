"""Briques réutilisables pour une app bureau PySide6 sous Windows.

    set_identity(app, "Tom.MonApp", "assets/icon.ico")   # icône propre dans la barre des tâches
    server = single_instance("MonApp-single-instance", on_second_launch=show_window)
    tray = make_tray(app, "assets/icon.ico", "Mon App", show_window, quit_app)
"""
import ctypes
import sys

from PySide6.QtGui import QAction, QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QMenu, QSystemTrayIcon


def set_identity(app, app_id, icon_path):
    """Identité propre dans la barre des tâches. Sans elle, Windows affiche l'icône de pythonw.exe.
    À appeler après QApplication() et avant d'afficher une fenêtre. L'app_id doit être identique
    à celui donné aux raccourcis par make_shortcuts.ps1."""
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass
    app.setWindowIcon(QIcon(icon_path))


def single_instance(server_name, on_second_launch=None):
    """Une seule instance. Si une autre tourne déjà, la réveille puis quitte ce processus.
    Renvoie le QLocalServer : le garder dans une variable pendant toute la vie de l'app."""
    probe = QLocalSocket()
    probe.connectToServer(server_name)
    if probe.waitForConnected(400):
        probe.write(b"show")
        probe.waitForBytesWritten(400)
        sys.exit(0)
    QLocalServer.removeServer(server_name)
    server = QLocalServer()
    server.listen(server_name)

    def handle():
        conn = server.nextPendingConnection()
        if conn:
            conn.disconnected.connect(conn.deleteLater)
        if on_second_launch:
            on_second_launch()

    server.newConnection.connect(handle)
    return server


def make_tray(app, icon_path, name, on_open, on_quit):
    """Icône près de l'horloge : clic = ouvrir, menu = Ouvrir / Quitter. Garder la valeur renvoyée."""
    tray = QSystemTrayIcon(QIcon(icon_path), app)
    tray.setToolTip(name)
    menu = QMenu()
    open_action = QAction(f"Ouvrir {name}", menu)
    quit_action = QAction("Quitter", menu)
    open_action.triggered.connect(on_open)
    quit_action.triggered.connect(on_quit)
    menu.addAction(open_action)
    menu.addSeparator()
    menu.addAction(quit_action)
    tray.setContextMenu(menu)
    tray.activated.connect(lambda reason: on_open() if reason == QSystemTrayIcon.Trigger else None)
    tray.show()
    tray._keep = (menu, open_action, quit_action)  # évite le ramasse-miettes
    return tray
