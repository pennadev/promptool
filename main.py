import sys
import traceback

try:
    from PySide6.QtWidgets import QApplication
except ImportError as e:
    print(f"Error: A required package is missing: {e.name}")
    print("This application requires the PySide6 framework.")
    print("Please install the required packages using pip:")
    print("pip install -r requirements.txt")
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
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.critical(None, "Fatal Error", f"A fatal error occurred:\n{e}\n\nSee console for details.")
        sys.exit(1)


if __name__ == "__main__":
    main()
