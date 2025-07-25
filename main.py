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
