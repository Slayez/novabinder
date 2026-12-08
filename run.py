import sys


def main():
    from app import winapi, APP_NAME
    winapi.set_dpi_aware()
    mutex, first = winapi.single_instance_mutex("NovaBinderOriginal_SingleInstance")
    if not first:
        winapi.message_box("Nova Binder уже запущен — значок в трее.", APP_NAME)
        return 0

    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)

    from app.storage import ProfileError
    from app.controller import Controller, make_icon
    try:
        controller = Controller(app)
    except ProfileError as e:
        winapi.message_box(str(e), APP_NAME)
        return 1
    app.setWindowIcon(make_icon())
    app.aboutToQuit.connect(controller.shutdown)

    if not controller.detector.markers_ready():
        controller.show_settings("panel")
        controller.notification.emit(
            "Детект панели недоступен — проверьте страницу «Панель».")
    else:
        controller.notification.emit(
            "Запущено. Ctrl+F7 — редактор, Ctrl+F8 — панель, настройки в трее.")
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())