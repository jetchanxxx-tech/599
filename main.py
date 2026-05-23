import sys

from PyQt6.QtWidgets import QApplication

from gui import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    # app.setStyleSheet(open("theme.qss").read())  # 可选外部主题

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
