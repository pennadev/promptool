from __future__ import annotations

from typing import TYPE_CHECKING, Dict

from PySide6.QtGui import QGuiApplication

from services import prompt_service
from services.native_bridge import NativeBridgeServer
from services.chat_protocol import MessageType

if TYPE_CHECKING:
    from ..app_controller import AppController


class ChatController:
    """
    Minimal chat orchestration for M1.
    - Generates the final prompt from current selections.
    - Clipboard-based send (for now): copies prompt so user/extension can paste.
    - Accepts a pasted response and triggers patch flow via clipboard reuse.
    """

    def __init__(self, app_controller: "AppController"):
        self.app = app_controller
        self.view = app_controller.view
        # Transport server for extension bridge
        self.bridge = NativeBridgeServer()
        if self.bridge.start():
            msg = f"Bridge listening on 127.0.0.1:{self.bridge.listening_port()}"
            self.view.chat_set_status(msg)
        else:
            self.view.chat_set_status("Bridge failed to start")

        self.bridge.client_connected.connect(self._on_client_connected)
        self.bridge.client_disconnected.connect(self._on_client_disconnected)
        self.bridge.message_received.connect(self._on_bridge_message)

    # UI event handlers
    def on_send_to_web_clicked(self):
        if not self.app.root_path:
            self.view.show_warning("No Project", "Open a project folder first.")
            return

        user_query = self.view.get_instructions().strip()
        checked_files: Dict[str, any] = self.app.tree_controller.get_checked_files()
        include_tree = self.view.is_include_tree_checked()

        file_paths_for_structure = sorted(list(checked_files.keys()))
        tree_string = prompt_service.generate_tree_structure_string(
            self.app.root_path, file_paths_for_structure
        )

        if not user_query and not checked_files and not (include_tree and tree_string):
            self.view.show_warning(
                "Missing Input",
                "Provide an instruction and select at least one file or include the file list.",
            )
            return

        final_prompt = prompt_service.generate_prompt_string(
            user_query=user_query,
            tree_string=tree_string,
            checked_files=checked_files,
            get_file_content_func=self.app.file_service.get_file_content,
            include_tree=include_tree,
        )

        QGuiApplication.clipboard().setText(final_prompt)
        # Try to send over bridge if connected; clipboard remains as fallback
        if self.bridge.has_clients():
            self.bridge.broadcast(
                {
                    "type": MessageType.PROMPT_BEGIN.name,
                    "provider": self.view.chat_provider_combo.currentData() or "aistudio",
                }
            )
            # Chunking to avoid transport limits
            chunk_size = 200_000  # characters
            total = len(final_prompt)
            sent = 0
            while sent < total:
                chunk = final_prompt[sent : sent + chunk_size]
                self.bridge.broadcast(
                    {"type": MessageType.PROMPT_CHUNK.name, "content": chunk}
                )
                sent += len(chunk)
            self.bridge.broadcast({"type": MessageType.PROMPT_END.name})
            self.view.chat_set_status("Prompt sent to extension via bridge")
        else:
            self.view.chat_set_status(
                "Prompt copied. Paste in AI Studio or use extension."
            )

    def on_paste_response_clicked(self):
        text = QGuiApplication.clipboard().text() or ""
        if not text.strip():
            self.view.show_warning("Clipboard Empty", "No response found to paste.")
            return
        self.view.chat_set_response_text(text)

    # internal

    def _on_bridge_message(self, msg: dict):
        t = (msg.get("type") or "").upper()
        if t == MessageType.HANDSHAKE.name:
            # Respond with capabilities
            self.bridge.broadcast({"type": MessageType.CAPABILITIES.name, "version": 1})
            self.view.chat_set_status("Extension connected (handshake)")
        # Drop streaming and diagnostics handling for now
        elif t in (MessageType.STREAM_DELTA.name, MessageType.STREAM_COMPLETE.name, MessageType.DIAG.name):
            # Ignore streaming and diagnostic messages
            return
        elif t == MessageType.ERROR.name:
            err = msg.get("error", "Unknown error")
            self.view.show_warning("Extension Error", err)

    def _on_client_connected(self):
        self.view.chat_set_status("Extension connected")

    def _on_client_disconnected(self):
        self.view.chat_set_status("Extension disconnected")
