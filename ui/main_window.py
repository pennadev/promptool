import os
from typing import Optional, List, Tuple, Any, Set, TYPE_CHECKING, cast

from PySide6.QtCore import Qt, QSize, QRegularExpression, QPoint
from PySide6.QtGui import (
    QRegularExpressionValidator,
    QCloseEvent,
    QStandardItemModel,
    QCursor,
    QAction,
    QIcon,
    QKeySequence,
    QShortcut,
)
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QSplitter,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLineEdit,
    QTreeView,
    QTextEdit,
    QComboBox,
    QLabel,
    QCheckBox,
    QMessageBox,
    QFileDialog,
    QHeaderView,
    QToolBar,
    QMenu,
    QFrame,
    QStyle,
)

from ui.settings_dialog import SettingsDialog

if TYPE_CHECKING:
    from ..app_controller import AppController


class MainWindow(QMainWindow):
    def __init__(self, controller: "AppController"):
        super().__init__()
        self.controller = controller

        self.setWindowTitle("LLM Codebase Prompt Builder")
        self.setGeometry(100, 100, 1200, 800)
        self.setMinimumSize(1200, 800)

        self._tree_column_widths: List[int] = []
        self._tree_sort_column: int = 0
        self._tree_sort_order: Qt.SortOrder = Qt.SortOrder.AscendingOrder

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(12)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        main_layout.addWidget(splitter)

        left_pane = self._create_left_pane()
        right_pane = self._create_right_pane()

        splitter.addWidget(left_pane)
        splitter.addWidget(right_pane)
        splitter.setSizes([420, 780])

        self._install_shortcuts()

    def closeEvent(self, event: QCloseEvent):
        self.controller.on_closing()
        super().closeEvent(event)

    def _section_divider(self) -> QFrame:
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Plain)
        line.setObjectName("section_divider")
        return line

    def _std_icon(self, pix: QStyle.StandardPixmap) -> QIcon:
        return self.style().standardIcon(pix)

    def _create_left_pane(self):
        pane = QWidget()
        layout = QVBoxLayout(pane)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        project_header_layout = QHBoxLayout()
        project_header_layout.setContentsMargins(0, 0, 0, 0)
        project_header_layout.setSpacing(8)

        self.project_name_label = QLabel("No Project Open")
        self.project_name_label.setObjectName("project_name_label")
        project_header_layout.addWidget(self.project_name_label, 1)

        self.select_dir_button = QPushButton("Open…")
        self.select_dir_button.setIcon(self._std_icon(QStyle.SP_DirOpenIcon))
        self.select_dir_button.setToolTip("Open a project folder (Ctrl+O)")
        project_header_layout.addWidget(self.select_dir_button)

        self.settings_button = QPushButton("Settings…")
        self.settings_button.setIcon(self._std_icon(QStyle.SP_FileDialogDetailedView))
        self.settings_button.setToolTip("Application settings (Ctrl+,)")
        project_header_layout.addWidget(self.settings_button)

        layout.addLayout(project_header_layout)

        self.current_dir_label = QLabel("Select a folder to begin.")
        self.current_dir_label.setObjectName("current_dir_label")
        self.current_dir_label.setWordWrap(True)
        layout.addWidget(self.current_dir_label)

        layout.addWidget(self._section_divider())

        controls_container = QWidget()
        controls_layout = QVBoxLayout(controls_container)
        controls_layout.setContentsMargins(0, 0, 0, 0)
        controls_layout.setSpacing(8)

        tree_controls_layout = QHBoxLayout()
        tree_controls_layout.setContentsMargins(0, 0, 0, 0)
        tree_controls_layout.setSpacing(8)

        self.filter_input = QLineEdit()
        self.filter_input.setPlaceholderText("Filter files… (Ctrl+F)")
        self.filter_input.setClearButtonEnabled(True)
        self.filter_input.setToolTip("Filter the file list (Ctrl+F to focus)")
        tree_controls_layout.addWidget(self.filter_input, 1)

        self.check_visible_button = QPushButton("Check")
        self.check_visible_button.setProperty("class", "file_tree_button")
        self.check_visible_button.setIcon(self._std_icon(QStyle.SP_DialogApplyButton))
        self.check_visible_button.setToolTip("Check all visible files")
        tree_controls_layout.addWidget(self.check_visible_button)

        self.uncheck_visible_button = QPushButton("Uncheck")
        self.uncheck_visible_button.setProperty("class", "file_tree_button")
        self.uncheck_visible_button.setIcon(
            self._std_icon(QStyle.SP_DialogCancelButton)
        )
        self.uncheck_visible_button.setToolTip("Uncheck all visible files")
        tree_controls_layout.addWidget(self.uncheck_visible_button)

        controls_layout.addLayout(tree_controls_layout)

        self.tree_toolbar = QToolBar()
        self.tree_toolbar.setIconSize(QSize(16, 16))
        self.tree_toolbar.setMovable(False)
        self.tree_toolbar.setContentsMargins(0, 0, 0, 0)

        self.extension_filter_combo = QComboBox()
        self.extension_filter_combo.setEditable(False)
        self.extension_filter_combo.setToolTip("Filter visible files by extension")
        self.extension_filter_combo.addItem("All Extensions", userData="*")

        ext_label = QLabel("Ext:")
        ext_label.setContentsMargins(4, 0, 0, 0)
        self.tree_toolbar.addWidget(ext_label)
        self.tree_toolbar.addWidget(self.extension_filter_combo)

        self.show_only_source_check = QCheckBox("Show only source")
        self.show_only_source_check.setToolTip(
            "Hide files not in the configured source extensions list"
        )
        self.tree_toolbar.addWidget(self.show_only_source_check)

        self.tree_toolbar.addSeparator()

        # Use valid standard pixmaps for expand/collapse
        self.action_expand_all = QAction(
            self._std_icon(QStyle.SP_TitleBarUnshadeButton), "Expand All", self
        )
        self.action_expand_all.setToolTip("Expand all folders (Alt+E)")
        self.action_collapse_all = QAction(
            self._std_icon(QStyle.SP_TitleBarShadeButton), "Collapse All", self
        )
        self.action_collapse_all.setToolTip("Collapse all folders (Alt+C)")
        self.tree_toolbar.addAction(self.action_expand_all)
        self.tree_toolbar.addAction(self.action_collapse_all)

        layout.addWidget(self.tree_toolbar)
        layout.addWidget(controls_container)

        self.tree = QTreeView()
        self.tree.setAlternatingRowColors(True)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._on_tree_context_menu)
        header = self.tree.header()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setDefaultSectionSize(120)
        self.tree.setSortingEnabled(True)
        self.tree.sortByColumn(0, Qt.SortOrder.AscendingOrder)
        self.tree.setUniformRowHeights(True)
        layout.addWidget(self.tree, 1)

        self.total_tokens_label = QLabel("Tokens: 0")
        self.total_tokens_label.setObjectName("total_tokens_label")
        self.total_tokens_label.setContentsMargins(2, 2, 2, 2)
        layout.addWidget(self.total_tokens_label)

        self.action_expand_all.triggered.connect(self._expand_all)
        self.action_collapse_all.triggered.connect(self._collapse_all)

        return pane

    def _create_right_pane(self) -> QWidget:
        pane = QWidget()
        layout = QVBoxLayout(pane)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        self._create_history_section(layout)

        layout.addWidget(self._section_divider())

        content_splitter = QSplitter(Qt.Orientation.Vertical)
        content_splitter.setChildrenCollapsible(False)
        layout.addWidget(content_splitter, 1)

        # Show System Prompt and Instructions as first-class sections
        system_prompt_widget = self._create_system_prompt_widget()
        instructions_widget = self._create_instructions_widget()

        content_splitter.addWidget(system_prompt_widget)
        content_splitter.addWidget(instructions_widget)
        content_splitter.setSizes([240, 520])

        layout.addWidget(self._section_divider())

        # Chat panel (web LLM integration)
        self.create_chat_section(layout)

        self._create_actions_section(layout)

        return pane

    def _create_history_section(self, layout: QVBoxLayout):
        history_container = QWidget()
        history_layout = QHBoxLayout(history_container)
        history_layout.setContentsMargins(0, 0, 0, 0)
        history_layout.setSpacing(8)

        history_label = QLabel("History:")
        history_layout.addWidget(history_label)

        self.history_combobox = QComboBox()
        self.history_combobox.setPlaceholderText("Load from history...")
        self.history_combobox.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToContents
        )
        self.delete_history_button = QPushButton("Delete")
        self.delete_history_button.setIcon(self._std_icon(QStyle.SP_TrashIcon))
        self.delete_history_button.setToolTip("Delete selected history entry")
        history_layout.addWidget(self.history_combobox, 1)
        history_layout.addWidget(self.delete_history_button)

        layout.addWidget(history_container)

    def _create_system_prompt_widget(self) -> QWidget:
        # Parent to the main window so it isn't garbage-collected
        widget = QWidget(self)
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        layout.addWidget(QLabel("System Prompt:"))

        system_prompt_actions_layout = QHBoxLayout()
        system_prompt_actions_layout.setContentsMargins(0, 0, 0, 0)
        system_prompt_actions_layout.setSpacing(8)

        self.system_prompt_combobox = QComboBox()
        self.system_prompt_combobox.setPlaceholderText("Load a saved system prompt...")
        self.save_system_prompt_button = QPushButton("Save")
        self.save_system_prompt_button.setIcon(
            self._std_icon(QStyle.SP_DialogSaveButton)
        )
        self.save_system_prompt_button.setToolTip("Save current system prompt")
        self.delete_system_prompt_button = QPushButton("Delete")
        self.delete_system_prompt_button.setIcon(self._std_icon(QStyle.SP_TrashIcon))
        self.delete_system_prompt_button.setToolTip("Delete selected system prompt")
        system_prompt_actions_layout.addWidget(self.system_prompt_combobox, 1)
        system_prompt_actions_layout.addWidget(self.save_system_prompt_button)
        system_prompt_actions_layout.addWidget(self.delete_system_prompt_button)
        layout.addLayout(system_prompt_actions_layout)

        self.system_prompt_text = QTextEdit()
        self.system_prompt_text.setAcceptRichText(False)
        self.system_prompt_text.setPlaceholderText(
            "e.g., You are a helpful AI assistant specializing in Python."
        )
        layout.addWidget(self.system_prompt_text)

        return widget

    def _create_instructions_widget(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        layout.addWidget(QLabel("LLM Instructions (User Query):"))
        self.instructions_text = QTextEdit()
        self.instructions_text.setAcceptRichText(False)
        self.instructions_text.setPlaceholderText(
            "e.g., Analyze the provided code for potential bugs."
        )
        layout.addWidget(self.instructions_text)

        return widget

    def _create_actions_section(self, layout: QVBoxLayout):
        actions_container = QWidget()
        actions_layout = QVBoxLayout(actions_container)
        actions_layout.setContentsMargins(0, 0, 0, 0)
        actions_layout.setSpacing(8)

        self.include_tree_var = QCheckBox("Include file list in prompt")
        self.include_tree_var.setChecked(True)
        self.include_tree_var.setToolTip(
            "Include the selected file list in the generated prompt"
        )
        actions_layout.addWidget(self.include_tree_var)

        action_buttons_layout = QHBoxLayout()
        action_buttons_layout.setContentsMargins(0, 0, 0, 0)
        action_buttons_layout.setSpacing(10)

        self.apply_patch_button = QPushButton("Apply Patch…")
        self.apply_patch_button.setObjectName("apply_button")
        self.apply_patch_button.setIcon(self._std_icon(QStyle.SP_BrowserReload))
        self.apply_patch_button.setToolTip("Apply patch from clipboard (Ctrl+Shift+A)")
        self.generate_button = QPushButton("Generate Prompt")
        self.generate_button.setObjectName("generate_button")
        self.generate_button.setIcon(self._std_icon(QStyle.SP_MediaPlay))
        self.generate_button.setToolTip("Generate and copy prompt (Ctrl+G)")

        # Make Apply Patch a first-class action
        action_buttons_layout.addWidget(self.apply_patch_button)
        action_buttons_layout.addWidget(self.generate_button)
        action_buttons_layout.addStretch()

        # Secondary utilities
        self.copy_system_prompt_button = QPushButton("Copy System Prompt")
        self.copy_system_prompt_button.setIcon(
            self._std_icon(QStyle.SP_DialogOpenButton)
        )
        self.copy_system_prompt_button.setToolTip(
            "Copy system prompt to clipboard (Ctrl+Alt+C)"
        )
        self.copy_file_list_button = QPushButton("Copy File List")
        self.copy_file_list_button.setIcon(self._std_icon(QStyle.SP_FileIcon))
        self.copy_file_list_button.setToolTip(
            "Copy selected file list to clipboard (Ctrl+Shift+C)"
        )
        action_buttons_layout.addWidget(self.copy_system_prompt_button)
        action_buttons_layout.addWidget(self.copy_file_list_button)

        actions_layout.addLayout(action_buttons_layout)
        layout.addWidget(actions_container)

    # --- Chat panel (M1) ---
    def create_chat_section(self, layout: QVBoxLayout):
        chat_container = QWidget()
        chat_layout = QVBoxLayout(chat_container)
        chat_layout.setContentsMargins(0, 0, 0, 0)
        chat_layout.setSpacing(6)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(8)

        header.addWidget(QLabel("Web Chat:"))

        self.chat_provider_combo = QComboBox()
        self.chat_provider_combo.addItem("AI Studio", userData="aistudio")
        header.addWidget(self.chat_provider_combo)

        self.chat_status_label = QLabel("Not connected")
        self.chat_status_label.setObjectName("chat_status_label")
        header.addWidget(self.chat_status_label, 1)

        self.chat_send_button = QPushButton("Send to Web")
        self.chat_send_button.setIcon(self._std_icon(QStyle.SP_ArrowForward))
        header.addWidget(self.chat_send_button)

        chat_layout.addLayout(header)

        # Assistant response UI removed

        # No streaming/diagnostics footer; keep section lean
        layout.addWidget(self._section_divider())
        layout.addWidget(chat_container)

    # --- Chat helpers (used by controller) ---
    def chat_set_status(self, text: str):
        self.chat_status_label.setText(text)

    def chat_set_response_text(self, text: str):
        # Assistant response UI removed
        pass

    def chat_get_response_text(self) -> str:
        # Assistant response UI removed
        return ""

    def chat_set_patch_available(self, available: bool):
        # No-op retained for compatibility; chat patch button removed
        pass

    def _install_shortcuts(self):
        sc_open = QShortcut(QKeySequence("Ctrl+O"), self)
        sc_open.activated.connect(self.controller.prompt_for_directory)

        sc_settings = QShortcut(QKeySequence("Ctrl+,"), self)
        sc_settings.activated.connect(self.controller.open_settings)

        sc_generate = QShortcut(QKeySequence("Ctrl+G"), self)
        sc_generate.activated.connect(self.controller.generate_and_copy)

        sc_apply = QShortcut(QKeySequence("Ctrl+Shift+A"), self)
        sc_apply.activated.connect(self.apply_patch_button.click)

        sc_copy_list = QShortcut(QKeySequence("Ctrl+Shift+C"), self)
        sc_copy_list.activated.connect(self.controller.copy_file_list)

        sc_copy_sys = QShortcut(QKeySequence("Ctrl+Alt+C"), self)
        sc_copy_sys.activated.connect(self.controller.copy_system_prompt)

        sc_filter = QShortcut(QKeySequence("Ctrl+F"), self)
        sc_filter.activated.connect(
            lambda: self.filter_input.setFocus(Qt.FocusReason.ShortcutFocusReason)
        )

        sc_expand = QShortcut(QKeySequence("Alt+E"), self)
        sc_expand.activated.connect(self._expand_all)
        sc_collapse = QShortcut(QKeySequence("Alt+C"), self)
        sc_collapse.activated.connect(self._collapse_all)

    def _on_tree_context_menu(self, pos: QPoint):
        index = self.tree.indexAt(pos)
        if not index.isValid():
            return
        global_pos = self.tree.viewport().mapToGlobal(pos)
        menu = QMenu(self)

        action_check_subtree = QAction("Check subtree", self)
        action_uncheck_subtree = QAction("Uncheck subtree", self)
        action_copy_rel_path = QAction("Copy relative path", self)
        action_open_in_os = QAction("Open in File Manager", self)
        action_open_in_os.setIcon(self._std_icon(QStyle.SP_DirIcon))

        action_check_subtree.triggered.connect(
            lambda: self.controller.tree_controller.context_check_uncheck(index, True)
        )
        action_uncheck_subtree.triggered.connect(
            lambda: self.controller.tree_controller.context_check_uncheck(index, False)
        )
        action_copy_rel_path.triggered.connect(
            lambda: self.controller.tree_controller.context_copy_rel_path(index)
        )
        action_open_in_os.triggered.connect(
            lambda: self.controller.tree_controller.context_open_in_os(index)
        )

        menu.addAction(action_check_subtree)
        menu.addAction(action_uncheck_subtree)
        menu.addSeparator()
        menu.addAction(action_copy_rel_path)
        menu.addAction(action_open_in_os)
        menu.exec(global_pos)

    def _expand_all(self):
        self.tree.expandAll()

    def _collapse_all(self):
        self.tree.collapseAll()

    def set_window_title(self, title: str):
        self.setWindowTitle(title)

    def set_project_display(self, project_name: str, display_path: str):
        self.project_name_label.setText(project_name)
        self.current_dir_label.setText(display_path)
        self.current_dir_label.setToolTip(display_path)

    def get_filter_text(self) -> str:
        return self.filter_input.text()

    def set_instructions(self, text: str):
        self.instructions_text.setPlainText(text)

    def get_instructions(self) -> str:
        return self.instructions_text.toPlainText()

    def set_system_prompt(self, text: str):
        self.system_prompt_text.setPlainText(text)

    def get_system_prompt(self) -> str:
        return self.system_prompt_text.toPlainText()

    def is_include_tree_checked(self) -> bool:
        return self.include_tree_var.isChecked()

    def update_token_label(self, total_tokens: int, limit: int):
        is_over_limit = total_tokens > limit
        self.total_tokens_label.setProperty("over_limit", is_over_limit)
        self.total_tokens_label.style().unpolish(self.total_tokens_label)
        self.total_tokens_label.style().polish(self.total_tokens_label)
        self.total_tokens_label.setText(f"Tokens: {total_tokens:,}")

    def populate_history(self, items: List[Tuple[str, int]]):
        self.history_combobox.blockSignals(True)
        try:
            current_data = self.history_combobox.currentData()
            self.history_combobox.clear()
            self.history_combobox.addItem("Load from history...")
            model = cast(QStandardItemModel, self.history_combobox.model())
            item = model.item(0)
            if item:
                item.setEnabled(False)

            for text, data in items:
                self.history_combobox.addItem(text, data)

            idx = self.history_combobox.findData(current_data)
            self.history_combobox.setCurrentIndex(idx if idx != -1 else 0)

        finally:
            self.history_combobox.blockSignals(False)

    def populate_system_prompts(self, items: List[str]):
        self.system_prompt_combobox.blockSignals(True)
        try:
            current_full_prompt = self.system_prompt_combobox.currentData()

            self.system_prompt_combobox.clear()
            self.system_prompt_combobox.addItem("Load a saved system prompt...")
            model = cast(QStandardItemModel, self.system_prompt_combobox.model())
            item = model.item(0)
            if item:
                item.setEnabled(False)

            for full_prompt in items:
                first_line = full_prompt.strip().split("\n", 1)[0]
                display_text = (
                    first_line[:75] + "..." if len(first_line) > 75 else first_line
                )
                self.system_prompt_combobox.addItem(display_text, full_prompt)

            if current_full_prompt:
                idx = self.system_prompt_combobox.findData(current_full_prompt)
                self.system_prompt_combobox.setCurrentIndex(idx if idx != -1 else 0)
            else:
                self.system_prompt_combobox.setCurrentIndex(0)
        finally:
            self.system_prompt_combobox.blockSignals(False)

    def get_selected_system_prompt_text(self) -> Optional[str]:
        if self.system_prompt_combobox.currentIndex() <= 0:
            return None
        return self.system_prompt_combobox.currentData()

    def get_selected_history_data(self) -> Optional[int]:
        if self.history_combobox.currentIndex() <= 0:
            return None
        return self.history_combobox.currentData()

    def get_current_history_index(self) -> int:
        return self.history_combobox.currentIndex()

    def get_history_item_data(self, index: int) -> Any:
        return self.history_combobox.itemData(index)

    def get_history_item_text(self, index: int) -> str:
        return self.history_combobox.itemText(index)

    def show_info(self, title: str, message: str):
        self.statusBar().showMessage(message, 5000)

    def show_warning(self, title: str, message: str):
        self.statusBar().showMessage(f"⚠️ {message}", 5000)

    def show_error(self, title: str, message: str):
        msg_box = QMessageBox(self)
        msg_box.setIcon(QMessageBox.Icon.Critical)
        msg_box.setText(message)
        msg_box.setWindowTitle(title)
        msg_box.setStandardButtons(QMessageBox.StandardButton.Ok)
        msg_box.exec()

    def ask_yes_no(self, title: str, message: str) -> bool:
        reply = QMessageBox.question(
            self,
            title,
            message,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return reply == QMessageBox.StandardButton.Yes

    def get_directory_path(self, initial_dir: str) -> Optional[str]:
        return QFileDialog.getExistingDirectory(self, "Select Directory", initial_dir)

    def show_settings_dialog(
        self, ignores: List[str], extensions: List[str], token_limit: int
    ) -> Optional[Tuple[Set[str], Set[str], int]]:
        return SettingsDialog.run(self, ignores, extensions, token_limit)

    def save_tree_state(self) -> Tuple[List[int], int, int]:
        header = self.tree.header()
        widths = [header.sectionSize(i) for i in range(header.count())]
        sort_col = header.sortIndicatorSection()
        sort_order = (
            0 if header.sortIndicatorOrder() == Qt.SortOrder.AscendingOrder else 1
        )
        return widths, sort_col, sort_order

    def restore_tree_state(self, widths: List[int], sort_col: int, sort_order: int):
        header = self.tree.header()
        for i, w in enumerate(widths):
            if i < header.count() and w > 0:
                header.resizeSection(i, w)
        if 0 <= sort_col < header.count():
            order_enum = (
                Qt.SortOrder.AscendingOrder
                if int(sort_order) == 0
                else Qt.SortOrder.DescendingOrder
            )
            self.tree.sortByColumn(sort_col, order_enum)
