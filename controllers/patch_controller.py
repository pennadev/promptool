from typing import List, TYPE_CHECKING

from PySide6.QtGui import QGuiApplication

from services.patch_parser import parse
from services.patch_models import FilePatch
from ui.apply_patch_dialog import ApplyPatchDialog

if TYPE_CHECKING:
    from ..app_controller import AppController


class PatchController:
    """Handles logic for applying LLM-generated patches."""

    def __init__(self, app_controller: "AppController"):
        self.app = app_controller
        self.view = app_controller.view
        self.file_service = app_controller.file_service

    def on_apply_patch_clicked(self):
        """
        Reads a patch from the clipboard, parses it, and shows the review dialog.
        """
        if not self.app.root_path:
            self.view.show_warning("No Project", "Please open a project folder first.")
            return

        patch_text = QGuiApplication.clipboard().text()
        if not patch_text or not patch_text.strip():
            self.view.show_warning(
                "Clipboard Empty", "No patch text found in the clipboard."
            )
            return

        try:
            comments, patches = parse(patch_text, self.app.root_path)
            if not patches:
                self.view.show_info(
                    "No Changes Found",
                    "The patch from the clipboard was parsed, but it resulted in no file changes.",
                )
                return

            approved_patches = ApplyPatchDialog.run(comments, patches, self.view)
            if approved_patches:
                self._execute_patch(approved_patches)

        except ValueError as e:
            self.view.show_error(
                "Patch Parse Error", f"Could not parse patch from clipboard:\n\n{e}"
            )

    def _execute_patch(self, patches: List[FilePatch]):
        """Orchestrates applying a patch by calling the file service and handling UI feedback."""
        try:
            self.file_service.apply_patches(self.app.root_path, patches)
            self.view.show_info(
                "Success", f"Successfully applied changes to {len(patches)} file(s)."
            )
            self.app.refresh_tree()

        except (IOError, OSError) as e:
            self.view.show_error(
                "File Error", f"An error occurred while applying the patch:\n{e}"
            )
