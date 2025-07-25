import sys

try:
    from PySide6.QtWidgets import QApplication
except ImportError as e:
    print(f"Error: A required package is missing: {e.name}")
    print("This application has been upgraded to use the PySide6 framework.")
    print(f"Please install it using pip: pip install {e.name}")
    sys.exit(1)

from app_controller import AppController


if __name__ == "__main__":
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
        print(f"An unexpected error occurred: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
