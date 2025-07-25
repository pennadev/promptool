from app_controller import AppController

if __name__ == "__main__":
    """
    Main entry point for the LLM Prompt Builder application.
    Initializes and runs the main application controller.
    """
    try:
        app = AppController()
        app.run()
    except ImportError as e:
        print(f"Error: A required package is missing.")
        print(f"Please install it using pip: pip install {e.name}")
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
