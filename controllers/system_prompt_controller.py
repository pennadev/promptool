from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..app_controller import AppController


class SystemPromptController:
    """Handles logic related to saved system prompts."""

    def __init__(self, app_controller: "AppController"):
        self.app = app_controller
        self.view = app_controller.view
        self.state_manager = app_controller.state_manager

    def on_system_prompt_select(self, index: int):
        """Loads a saved system prompt into the text edit."""
        if index <= 0:
            return
        selected_prompt = self.view.get_selected_system_prompt_text()
        if selected_prompt:
            self.view.set_system_prompt(selected_prompt)

    def save_system_prompt(self):
        """Saves the current system prompt text to the list."""
        prompt_text = self.view.get_system_prompt().strip()
        if not prompt_text:
            self.view.show_warning("Cannot Save", "System prompt cannot be empty.")
            return

        if self.state_manager.add_system_prompt(prompt_text):
            self.state_manager.save()
            self.populate_dropdown()
            self.view.show_info("Success", "System prompt saved.")
        else:
            self.view.show_info("Information", "This system prompt is already saved.")

    def delete_system_prompt(self):
        """Deletes the selected system prompt from the list."""
        selected_prompt = self.view.get_selected_system_prompt_text()
        if not selected_prompt:
            self.view.show_info(
                "Information",
                "Please select a system prompt from the dropdown to delete.",
            )
            return

        if self.view.ask_yes_no(
            "Confirm Deletion",
            f"Are you sure you want to delete this system prompt?\n\n'{selected_prompt[:80]}...'",
        ):
            if self.state_manager.delete_system_prompt(selected_prompt):
                self.state_manager.save()

                if self.view.get_system_prompt().strip() == selected_prompt:
                    self.view.set_system_prompt("")
                self.populate_dropdown()
                self.view.show_info("Success", "System prompt deleted.")

    def populate_dropdown(self):
        """Gets system prompts from state and tells view to display them."""
        prompts = self.state_manager.get_system_prompts()
        self.view.populate_system_prompts(prompts)
