import sys
import traceback

# Defer import to provide a better error message if PySide6 is missing
try:
    from PySide6.QtWidgets import QApplication, QMessageBox
except ImportError:
    print("Error: PySide6 is not installed.", file=sys.stderr)
    print("Please install the required packages by running:", file=sys.stderr)
    print("pip install -r requirements.txt", file=sys.stderr)
    # A graphical message box is not possible without QApplication, so we exit.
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

        # Dark theme stylesheet for a professional look and feel
        dark_stylesheet = """
        /* General */
        QWidget {
            background-color: #2b2b2b;
            color: #f0f0f0;
            border: 0px;
        }
        /* Main Window */
        QMainWindow {
            background-color: #2b2b2b;
        }
        /* Buttons */
        QPushButton {
            background-color: #43494A;
            border: 1px solid #43494A;
            padding: 5px 10px;
            border-radius: 4px;
        }
        QPushButton:hover {
            background-color: #545A5B;
        }
        QPushButton:pressed {
            background-color: #3E4344;
        }
        QPushButton:disabled {
            background-color: #3a3a3a;
            color: #787878;
        }
        /* Primary Action Buttons */
        QPushButton#generate_button, QPushButton#apply_button {
            background-color: #357ca5;
            color: white;
            font-weight: bold;
        }
        QPushButton#generate_button:hover, QPushButton#apply_button:hover {
            background-color: #428bca;
        }
        QPushButton#generate_button:pressed, QPushButton#apply_button:pressed {
            background-color: #285e8e;
        }
        /* Text Inputs & Views */
        QLineEdit, QTextEdit, QTreeView, QListWidget {
            background-color: #252526;
            border: 1px solid #3c3c3c;
            padding: 5px;
            border-radius: 4px;
            selection-background-color: #357ca5;
            selection-color: white;
        }
        QTreeView::item:hover {
            background-color: #3e3e3e;
        }
        QTreeView::item:selected {
            background-color: #357ca5;
        }
        QTreeView {
            alternate-background-color: #303030;
        }
        /* Header */
        QHeaderView::section {
            background-color: #3c3c3c;
            border: none;
            padding: 4px;
            font-weight: bold;
        }
        /* Combobox */
        QComboBox {
            background-color: #252526;
            border: 1px solid #3c3c3c;
            padding: 5px;
            border-radius: 4px;
        }
        QComboBox::drop-down {
            border: none;
        }
        QComboBox QAbstractItemView {
            background-color: #252526;
            border: 1px solid #3c3c3c;
            selection-background-color: #357ca5;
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
            border: 1px solid #555555;
        }
        QCheckBox::indicator:checked {
            background-color: #357ca5;
            border-color: #357ca5;
        }
        QCheckBox::indicator:unchecked:hover {
            border-color: #428bca;
        }
        /* Splitter */
        QSplitter::handle {
            background-color: #3c3c3c;
        }
        QSplitter::handle:horizontal { width: 1px; }
        QSplitter::handle:vertical { height: 1px; }
        /* Scrollbars */
        QScrollBar:vertical {
            border: none;
            background: #2b2b2b;
            width: 10px;
            margin: 0;
        }
        QScrollBar::handle:vertical {
            background: #4f4f4f;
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
            background: #2b2b2b;
            height: 10px;
            margin: 0;
        }
        QScrollBar::handle:horizontal {
            background: #4f4f4f;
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
