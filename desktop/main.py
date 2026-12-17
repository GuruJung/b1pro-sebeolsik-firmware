"""B1 Pro desktop entry point."""
import os
from pathlib import Path
import sys

if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    test = sys.argv[1:] == ["--selftest"]
    if test:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtCore import QLockFile, QStandardPaths
    from PySide6.QtWidgets import QApplication, QMessageBox
    from b1fw.signature import embedded_key
    from desktop.app.controller import Controller
    from desktop.devices.native import Native
    from desktop.ui.main_window import MainWindow

    app = QApplication([sys.argv[0]])
    app.setApplicationName("B1Pro-Firmware-Manager")
    app.setApplicationDisplayName("B1 Pro 펌웨어 관리자")
    app.setApplicationVersion("0.5.0")
    public = embedded_key()
    if test:
        from desktop.devices.simulated import Simulated
        from desktop.selftest import run
        run()
        window = MainWindow(Controller(Simulated(), public))
        window.close()
        return 0

    directory = Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
    directory.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(directory / "manager.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock():
        QMessageBox.warning(None, "실행 확인", "이미 실행 중인 펌웨어 관리자 창을 확인하세요.")
        return 1
    window = MainWindow(Controller(Native(), public))
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
