import sys
import traceback


try:
    from PySide6.QtWidgets import QApplication, QMessageBox
except ImportError:
    print("Error: PySide6 is not installed.", file=sys.stderr)
    print("Please install the required packages by running:", file=sys.stderr)
    print("pip install -r requirements.txt", file=sys.stderr)

    sys.exit(1)

from app_controller import AppController


def main():
    """
    Main entry point for the LLM Prompt Builder application.
    Initializes and runs the main application controller using PySide6.
    """
    try:
        app = QApplication(sys.argv)
        app.setStyle("Fusion")

        dark_stylesheet = """
        /* General */
        QWidget {
            background-color: #2b2b2b;
            color: #d4d4d4;
            border: 0px;
        }
        /* Main Window */
        QMainWindow {
            background-color: #2b2b2b;
        }
        /* Buttons */
        QPushButton {
            background-color: #4a4d50;
            border: 1px solid #3c3f41;
            padding: 5px 10px;
            border-radius: 4px;
        }
        QPushButton:hover {
            background-color: #5a5d60;
        }
        QPushButton:pressed {
            background-color: #3e4144;
        }
        QPushButton:disabled {
            background-color: #3e4144;
            color: #888888;
        }
        /* Primary Action Buttons */
        QPushButton#generate_button, QPushButton#apply_button {
            background-color: #3b6b48;
            color: white;
            font-weight: bold;
        }
        QPushButton#generate_button:hover, QPushButton#apply_button:hover {
            background-color: #4a865a;
        }
        QPushButton#generate_button:pressed, QPushButton#apply_button:pressed {
            background-color: #31583c;
        }
        /* Text Inputs & Views */
        QLineEdit, QTextEdit, QTreeView, QListWidget {
            background-color: #1e1e1e;
            border: 1px solid #3c3f41;
            padding: 5px;
            border-radius: 4px;
            selection-background-color: #3a5c8e;
            selection-color: white;
        }
        QTreeView::item:hover {
            background-color: #2c2c2c;
        }
        QTreeView::item:selected {
            background-color: #3a5c8e;
        }
        QTreeView {
            alternate-background-color: #232323;
        }
        /* Header */
        QHeaderView::section {
            background-color: #3c3f41;
            border: none;
            padding: 4px;
            font-weight: bold;
        }
        /* Combobox */
        QComboBox {
            background-color: #4a4d50;
            border: 1px solid #3c3f41;
            padding: 5px;
            border-radius: 4px;
        }
        QComboBox::drop-down {
            border: none;
        }
        QComboBox QAbstractItemView {
            background-color: #1e1e1e;
            border: 1px solid #3c3f41;
            selection-background-color: #3a5c8e;
        }
        /* Labels */
        QLabel {
            background-color: transparent;
        }
        /* Checkbox */
        QCheckBox::indicator {
            width: 14px;
            height: 14px;
            border-radius: 3px;
            border: 1px solid #888888;
        }
        QCheckBox::indicator:checked {
            background-color: #3b6b48;
            border-color: #4a865a;
        }
        QCheckBox::indicator:unchecked:hover {
            border-color: #aaaaaa;
        }
        /* Splitter */
        QSplitter::handle {
            background-color: #3c3f41;
        }
        QSplitter::handle:horizontal { width: 1px; }
        QSplitter::handle:vertical { height: 1px; }
        /* StatusBar */
        QStatusBar {
            padding: 3px;
            border-top: 1px solid #3c3f41;
        }
        QStatusBar::item {
            border: 0px;
        }
        /* Scrollbars */
        QScrollBar:vertical {
            border: none;
            background: #1e1e1e;
            width: 10px;
            margin: 0;
        }
        QScrollBar::handle:vertical {
            background: #4a4d50;
            min-height: 20px;
            border-radius: 5px;
        }
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
            height: 0px; background: none;
        }
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
            background: none;
        }
        QScrollBar:horizontal {
            border: none;
            background: #1e1e1e;
            height: 10px;
            margin: 0;
        }
        QScrollBar::handle:horizontal {
            background: #4a4d50;
            min-width: 20px;
            border-radius: 5px;
        }
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
            width: 0px; background: none;
        }
        QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
            background: none;
        }
        /* Dialogs */
        QDialog, QMessageBox {
             background-color: #2b2b2b;
        }
        """
        app.setStyleSheet(dark_stylesheet)

        controller = AppController()
        controller.run()
        sys.exit(app.exec())
    except Exception as e:
        print(f"An unexpected error occurred: {e}", file=sys.stderr)
        traceback.print_exc()
        QMessageBox.critical(
            None,
            "Fatal Error",
            f"A fatal error occurred:\n{e}\n\nSee console for details.",
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
