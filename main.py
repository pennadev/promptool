import sys
import traceback
import os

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

        # Load stylesheet from file for a more maintainable theme
        try:
            # Construct path relative to main.py
            current_dir = os.path.dirname(os.path.abspath(__file__))
            qss_path = os.path.join(current_dir, "ui", "theme.qss")
            with open(qss_path, "r", encoding="utf-8") as f:
                app.setStyleSheet(f.read())
        except FileNotFoundError:
            print(
                "Warning: ui/theme.qss not found. The application will use default system styles.",
                file=sys.stderr,
            )
        except Exception as e:
            print(f"Error loading stylesheet: {e}", file=sys.stderr)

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
