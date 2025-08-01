import os
from typing import List, Dict, Optional

from PySide6.QtCore import Qt, QSortFilterProxyModel, Signal, QObject
from PySide6.QtGui import QStandardItemModel, QStandardItem, QColor
from PySide6.QtWidgets import QTreeView

from services.file_service import FileItem


class TreeController(QObject):
    """
    Manages the state and interactions of the file tree view.
    This includes populating the tree, handling user selections,
    filtering, and calculating token counts for selected items.
    """

    token_count_changed = Signal(int)

    def __init__(self, tree_view: QTreeView):
        super().__init__()
        self.tree_view = tree_view
        self.file_metadata: Dict[str, FileItem] = {}
        self.item_map: Dict[str, QStandardItem] = {}
        self._is_updating_model = False

        self.tree_model = QStandardItemModel()
        self.tree_model.setHorizontalHeaderLabels(["File / Folder", "Tokens"])
        self.tree_model.itemChanged.connect(self.on_item_changed)

        self.filter_proxy_model = QSortFilterProxyModel()
        self.filter_proxy_model.setSourceModel(self.tree_model)
        self.filter_proxy_model.setFilterCaseSensitivity(
            Qt.CaseSensitivity.CaseInsensitive
        )
        self.filter_proxy_model.setFilterKeyColumn(0)
        self.filter_proxy_model.setRecursiveFilteringEnabled(True)

        self.tree_view.setModel(self.filter_proxy_model)

    def _get_token_density_color(self, token_count: int) -> Optional[QColor]:
        """Returns a background color based on token count for the heatmap."""
        if token_count <= 500:  # Don't color small files
            return None

        # These are subtle background colors for a dark theme that hint at "heat"
        # without being distracting.
        if token_count > 8000:
            return QColor("#582B2B")  # Dark, desaturated red for Very High
        elif token_count > 4000:
            return QColor("#483228")  # Dark, desaturated orange for High
        elif token_count > 1000:
            return QColor("#383428")  # Dark, desaturated yellow for Medium

        return None

    def populate_from_metadata(
        self,
        file_metadata: Dict[str, FileItem],
        checked_paths: List[str],
        filter_text: str,
    ):
        """Populates the tree view from scanned file metadata."""
        self.file_metadata = file_metadata
        self._populate_tree_model()
        self.apply_checked_paths(checked_paths)
        self.on_filter_changed(filter_text)
        self.tree_view.expandToDepth(0)

    def _populate_tree_model(self):
        """Populates the QStandardItemModel from the file_metadata structure."""
        self._is_updating_model = True
        self.tree_model.removeRows(0, self.tree_model.rowCount())
        self.item_map.clear()
        parent_map: Dict[str, QStandardItem] = {"": self.tree_model.invisibleRootItem()}

        sorted_paths = sorted(
            self.file_metadata.keys(), key=lambda p: p.replace(os.sep, "/")
        )

        for rel_path in sorted_paths:
            meta = self.file_metadata[rel_path]
            parent_rel_path = os.path.dirname(rel_path)
            parent_item = (
                parent_map.get(parent_rel_path)
                if parent_rel_path != rel_path
                else parent_map[""]
            )

            if parent_item:
                name_item = QStandardItem(meta.name)
                name_item.setEditable(False)
                name_item.setCheckable(True)
                name_item.setData(rel_path, Qt.ItemDataRole.UserRole)

                token_str = f"{meta.token_count:,}" if meta.token_count > 0 else ""
                token_item = QStandardItem(token_str)
                token_item.setEditable(False)
                token_item.setTextAlignment(
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                )

                color = self._get_token_density_color(meta.token_count)
                if color:
                    name_item.setBackground(color)
                    token_item.setBackground(color)

                parent_item.appendRow([name_item, token_item])
                self.item_map[rel_path] = name_item
                if meta.is_dir:
                    parent_map[rel_path] = name_item

        self._is_updating_model = False

    def apply_checked_paths(self, paths: List[str]):
        """Sets checkbox states on the model from a list of paths."""
        self._is_updating_model = True
        try:
            # First, uncheck everything
            root = self.tree_model.invisibleRootItem()
            for i in range(root.rowCount()):
                child = root.child(i, 0)
                if child and child.isCheckable():
                    child.setCheckState(Qt.CheckState.Unchecked)
                    self._set_check_state_recursive(child, Qt.CheckState.Unchecked)

            # Then, check the specified items
            items_to_update = [self.item_map[p] for p in paths if p in self.item_map]
            for item in items_to_update:
                if item.isCheckable():
                    item.setCheckState(Qt.CheckState.Checked)

            # Finally, update parent states for all checked items
            for item in items_to_update:
                self._update_parent_check_state(item)
        finally:
            self._is_updating_model = False
        self.update_total_token_count()

    def on_item_changed(self, item: QStandardItem):
        """Handles checkbox clicks, propagating state to children and parents."""
        if self._is_updating_model:
            return

        self._is_updating_model = True
        try:
            state = item.checkState()
            self._set_check_state_recursive(item, state)
            self._update_parent_check_state(item)
        finally:
            self._is_updating_model = False

        self.update_total_token_count()

    def on_filter_changed(self, text: str):
        """Filters the tree view based on the user's query."""
        self.filter_proxy_model.setFilterFixedString(text)

    def toggle_visible_items(self, should_check: bool):
        """Checks or unchecks all currently visible items in the tree."""
        if not self.file_metadata:
            return

        state = Qt.CheckState.Checked if should_check else Qt.CheckState.Unchecked
        source_model = self.tree_model

        self._is_updating_model = True
        try:
            # First pass: set check state on all visible items and their descendants
            for row in range(self.filter_proxy_model.rowCount()):
                proxy_index = self.filter_proxy_model.index(row, 0)
                source_index = self.filter_proxy_model.mapToSource(proxy_index)
                item = source_model.itemFromIndex(source_index)
                if item and item.isCheckable():
                    item.setCheckState(state)
                    self._set_check_state_recursive(item, state)

            # Second pass: update parent states after all children are set
            for row in range(self.filter_proxy_model.rowCount()):
                proxy_index = self.filter_proxy_model.index(row, 0)
                source_index = self.filter_proxy_model.mapToSource(proxy_index)
                item = source_model.itemFromIndex(source_index)
                if item:
                    self._update_parent_check_state(item)

        finally:
            self._is_updating_model = False

        self.update_total_token_count()

    def _set_check_state_recursive(
        self, parent_item: QStandardItem, state: Qt.CheckState
    ):
        """Recursively sets the check state for all children of an item."""
        for row in range(parent_item.rowCount()):
            child_item = parent_item.child(row, 0)
            if child_item and child_item.isCheckable():
                child_item.setCheckState(state)
                if child_item.hasChildren():
                    self._set_check_state_recursive(child_item, state)

    def _update_parent_check_state(self, item: QStandardItem):
        """Recursively updates the check state of parent items based on children states."""
        parent = item.parent()
        if not parent:
            return

        checked_count = 0
        partially_checked_count = 0
        child_count = parent.rowCount()

        for row in range(child_count):
            child = parent.child(row, 0)
            if not child:
                continue
            state = child.checkState()
            if state == Qt.CheckState.Checked:
                checked_count += 1
            elif state == Qt.CheckState.PartiallyChecked:
                partially_checked_count += 1

        if parent.isCheckable():
            if checked_count == 0 and partially_checked_count == 0:
                parent.setCheckState(Qt.CheckState.Unchecked)
            elif checked_count == child_count:
                parent.setCheckState(Qt.CheckState.Checked)
            else:
                parent.setCheckState(Qt.CheckState.PartiallyChecked)

        self._update_parent_check_state(parent)

    def update_total_token_count(self):
        """Calculates total tokens of checked files and emits a signal."""
        total = sum(
            meta.token_count for path, meta in self.get_checked_files().items()
        )
        self.token_count_changed.emit(total)

    def get_checked_files(self) -> Dict[str, FileItem]:
        """Returns a dictionary of all checked files and their metadata."""
        checked_files = {}
        for rel_path, item in self.item_map.items():
            meta = self.file_metadata.get(rel_path)
            if meta and not meta.is_dir and item.checkState() == Qt.CheckState.Checked:
                checked_files[rel_path] = meta
        return checked_files

    def get_checked_paths_for_tree(self) -> List[str]:
        """Gets all paths that should be rendered in the tree structure (checked or partial)."""
        paths = []
        for rel_path, item in self.item_map.items():
            if item.checkState() in (
                Qt.CheckState.Checked,
                Qt.CheckState.PartiallyChecked,
            ):
                paths.append(rel_path)
        return sorted(paths)

    def get_checked_paths_for_history(self) -> List[str]:
        """Gets all explicitly checked items to save in history."""
        paths = []
        for rel_path, item in self.item_map.items():
            if item.checkState() == Qt.CheckState.Checked:
                paths.append(rel_path)
        return sorted(paths)
