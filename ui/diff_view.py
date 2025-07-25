import diff_match_patch as dmp_module
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QColor, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QWidget, QTextEdit, QHBoxLayout, QSplitter


class DiffView(QWidget):
    """A widget to display a side-by-side diff of two texts."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.dmp = dmp_module.diff_match_patch()

        # Configuration
        font = QFont("monospace")
        font.setPointSize(10)
        self.diff_delete_bg = QColor("#642021")
        self.diff_insert_bg = QColor("#2d502d")

        # Widgets
        self.old_text_edit = self._create_text_edit(font)
        self.new_text_edit = self._create_text_edit(font)

        # Synchronize scrolling
        self._synchronize_scroll(self.old_text_edit, self.new_text_edit)

        # Layout
        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(self.old_text_edit)
        splitter.addWidget(self.new_text_edit)
        splitter.setSizes([1, 1])

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(splitter)

    def _create_text_edit(self, font: QFont) -> QTextEdit:
        text_edit = QTextEdit()
        text_edit.setReadOnly(True)
        text_edit.setFont(font)
        text_edit.setLineWrapMode(QTextEdit.NoWrap)
        return text_edit

    def _synchronize_scroll(self, left: QTextEdit, right: QTextEdit):
        left_v_bar = left.verticalScrollBar()
        right_v_bar = right.verticalScrollBar()
        left_h_bar = left.horizontalScrollBar()
        right_h_bar = right.horizontalScrollBar()

        left_v_bar.valueChanged.connect(right_v_bar.setValue)
        right_v_bar.valueChanged.connect(left_v_bar.setValue)
        left_h_bar.valueChanged.connect(right_h_bar.setValue)
        right_h_bar.valueChanged.connect(left_h_bar.setValue)

    def set_content(self, old_content: str | None, new_content: str | None):
        """Calculates and displays the diff between old and new content."""
        self.old_text_edit.clear()
        self.new_text_edit.clear()

        old_content = old_content or ""
        new_content = new_content or ""

        diffs = self.dmp.diff_main(old_content, new_content)
        self.dmp.diff_cleanupSemantic(diffs)

        self._populate_pane(self.old_text_edit, diffs, self.dmp.DIFF_DELETE)
        self._populate_pane(self.new_text_edit, diffs, self.dmp.DIFF_INSERT)

        self.old_text_edit.moveCursor(QTextCursor.Start)
        self.new_text_edit.moveCursor(QTextCursor.Start)

    def _populate_pane(self, text_edit: QTextEdit, diffs, op_to_highlight):
        cursor = text_edit.textCursor()

        highlight_format = QTextCharFormat()
        background_color = (
            self.diff_delete_bg
            if op_to_highlight == self.dmp.DIFF_DELETE
            else self.diff_insert_bg
        )
        highlight_format.setBackground(background_color)

        for op, text in diffs:
            if op == op_to_highlight:
                cursor.insertText(text, highlight_format)
            elif op == self.dmp.DIFF_EQUAL:
                cursor.insertText(text)
