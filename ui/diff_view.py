from typing import Optional, List, Tuple

import diff_match_patch as dmp_module
from PySide6.QtCore import QObject, Qt
from PySide6.QtGui import (
    QFont,
    QColor,
    QTextCharFormat,
    QTextCursor,
    QTextBlockFormat,
)
from PySide6.QtWidgets import QWidget, QTextEdit, QHBoxLayout, QSplitter, QScrollBar

from ui.syntax_highlighter import get_highlighter_for_filename


class ScrollSynchronizer(QObject):
    """A dedicated object to handle proportional scroll synchronization."""

    def __init__(
        self,
        text_edit1: QTextEdit,
        text_edit2: QTextEdit,
        parent: Optional[QObject] = None,
    ):
        super().__init__(parent)
        self._is_syncing = False
        self.v1 = text_edit1.verticalScrollBar()
        self.v2 = text_edit2.verticalScrollBar()
        self.h1 = text_edit1.horizontalScrollBar()
        self.h2 = text_edit2.horizontalScrollBar()

        self.v1.valueChanged.connect(lambda v: self._sync(self.v1, self.v2, v))
        self.v2.valueChanged.connect(lambda v: self._sync(self.v2, self.v1, v))
        self.h1.valueChanged.connect(lambda v: self._sync(self.h1, self.h2, v))
        self.h2.valueChanged.connect(lambda v: self._sync(self.h2, self.h1, v))

    def _sync(self, source: QScrollBar, target: QScrollBar, value: int):
        if self._is_syncing:
            return
        self._is_syncing = True

        source_max = source.maximum() or 1
        target_max = target.maximum() or 1

        # Use floating point for precision
        proportion = float(value) / source_max
        target_value = round(proportion * target_max)

        target.setValue(target_value)

        self._is_syncing = False


class DiffView(QWidget):
    """A widget to display a side-by-side diff of two texts with syntax highlighting."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.dmp = dmp_module.diff_match_patch()
        self.dmp.Diff_Timeout = 0  # Disable timeout for potentially long diffs

        # Configuration
        font = QFont("monospace")
        font.setPointSize(10)
        self.diff_delete_bg = QColor("#402021")
        self.diff_insert_bg = QColor("#2d402d")
        self.diff_delete_word_bg = QColor("#642021")
        self.diff_insert_word_bg = QColor("#2d502d")

        # Widgets
        self.old_text_edit = self._create_text_edit(font)
        self.new_text_edit = self._create_text_edit(font)
        self.highlighter_old = None
        self.highlighter_new = None

        # Synchronize scrolling
        self.synchronizer = ScrollSynchronizer(self.old_text_edit, self.new_text_edit, self)

        # Layout
        splitter = QSplitter(Qt.Orientation.Horizontal)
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
        text_edit.setLineWrapMode(QTextEdit.LineWrapMode.NoWrap)
        text_edit.setStyleSheet("padding: 2px;")
        return text_edit

    def set_content(
        self,
        old_content: Optional[str],
        new_content: Optional[str],
        file_path: Optional[str] = None,
    ):
        """Calculates and displays the diff with alignment and syntax highlighting."""
        old_text = old_content or ""
        new_text = new_content or ""

        # 1. Get aligned lines and formatting instructions
        old_lines, new_lines, format_info = self._get_aligned_diff(old_text, new_text)

        # 2. Set the text content for both panes
        self.old_text_edit.setPlainText("\n".join(old_lines))
        self.new_text_edit.setPlainText("\n".join(new_lines))

        # 3. Apply syntax highlighting (must happen before our custom formats)
        self._apply_syntax_highlighting(file_path)

        # 4. Apply diff formatting (background colors, etc.)
        self._apply_diff_formatting(format_info)

        # 5. Reset scroll positions to the top
        self.old_text_edit.moveCursor(QTextCursor.MoveOperation.Start)
        self.new_text_edit.moveCursor(QTextCursor.MoveOperation.Start)

    def _get_aligned_diff(
        self, text1: str, text2: str
    ) -> Tuple[List[str], List[str], List[dict]]:
        """
        Performs a line-based diff and returns two lists of strings (one for each pane,
        aligned with empty lines) and a list of dictionaries with formatting info.
        """
        lines1_raw, lines2_raw, line_array = self.dmp.diff_linesToChars(text1, text2)
        diffs = self.dmp.diff_main(lines1_raw, lines2_raw, False)
        self.dmp.diff_charsToLines(diffs, line_array)

        old_pane_lines: List[str] = []
        new_pane_lines: List[str] = []
        format_info: List[dict] = []

        lines1 = text1.splitlines()
        lines2 = text2.splitlines()
        i, j = 0, 0
        line_num = 0

        for op, data in diffs:
            chunk_lines = data.splitlines()
            for _ in chunk_lines:
                if op == self.dmp.DIFF_INSERT:
                    old_pane_lines.append("")
                    new_pane_lines.append(lines2[j])
                    format_info.append({"line": line_num, "type": "insert"})
                    j += 1
                elif op == self.dmp.DIFF_DELETE:
                    old_pane_lines.append(lines1[i])
                    new_pane_lines.append("")
                    format_info.append({"line": line_num, "type": "delete"})
                    i += 1
                elif op == self.dmp.DIFF_EQUAL:
                    old_pane_lines.append(lines1[i])
                    new_pane_lines.append(lines2[j])
                    line_diffs = self.dmp.diff_main(lines1[i], lines2[j])
                    self.dmp.diff_cleanupSemantic(line_diffs)
                    if any(op_l != self.dmp.DIFF_EQUAL for op_l, _ in line_diffs):
                        format_info.append(
                            {"line": line_num, "type": "modify", "diffs": line_diffs}
                        )
                    i += 1
                    j += 1

                line_num += 1

        return old_pane_lines, new_pane_lines, format_info

    def _apply_syntax_highlighting(self, file_path: Optional[str]):
        """Detaches old highlighters and attaches new ones."""
        if self.highlighter_old:
            self.highlighter_old.setDocument(None)
        if self.highlighter_new:
            self.highlighter_new.setDocument(None)

        self.highlighter_old = get_highlighter_for_filename(
            file_path, self.old_text_edit.document()
        )
        self.highlighter_new = get_highlighter_for_filename(
            file_path, self.new_text_edit.document()
        )

        # Force an immediate re-highlight before applying our formats over it.
        if self.highlighter_old:
            self.highlighter_old.rehighlight()
        if self.highlighter_new:
            self.highlighter_new.rehighlight()

    def _apply_diff_formatting(self, format_info: List[dict]):
        """Iterates through formatting instructions and applies them to the documents."""
        old_cursor = QTextCursor(self.old_text_edit.document())
        new_cursor = QTextCursor(self.new_text_edit.document())

        delete_block_fmt = QTextBlockFormat()
        delete_block_fmt.setBackground(self.diff_delete_bg)

        insert_block_fmt = QTextBlockFormat()
        insert_block_fmt.setBackground(self.diff_insert_bg)

        for info in format_info:
            line_index = info["line"]
            fmt_type = info["type"]

            if fmt_type == "delete":
                self._format_block(old_cursor, line_index, delete_block_fmt)
            elif fmt_type == "insert":
                self._format_block(new_cursor, line_index, insert_block_fmt)
            elif fmt_type == "modify":
                self._format_block(old_cursor, line_index, delete_block_fmt)
                self._format_block(new_cursor, line_index, insert_block_fmt)
                self._apply_intra_line_diff(
                    old_cursor,
                    line_index,
                    info["diffs"],
                    self.dmp.DIFF_DELETE,
                    self.diff_delete_word_bg,
                )
                self._apply_intra_line_diff(
                    new_cursor,
                    line_index,
                    info["diffs"],
                    self.dmp.DIFF_INSERT,
                    self.diff_insert_word_bg,
                )

    def _format_block(
        self, cursor: QTextCursor, line_index: int, block_format: QTextBlockFormat
    ):
        """Applies a QTextBlockFormat to a specific line."""
        block = cursor.document().findBlockByNumber(line_index)
        if block.isValid():
            cursor.setPosition(block.position())
            cursor.setBlockFormat(block_format)

    def _apply_intra_line_diff(
        self,
        cursor: QTextCursor,
        line_index: int,
        diffs: list,
        op_to_highlight: int,
        word_bg_color: QColor,
    ):
        """Applies character-level highlighting for a modified line."""
        block = cursor.document().findBlockByNumber(line_index)
        if not block.isValid():
            return

        word_highlight_fmt = QTextCharFormat()
        word_highlight_fmt.setBackground(word_bg_color)

        current_pos_in_line = 0
        for op, text in diffs:
            if op == self.dmp.DIFF_EQUAL:
                current_pos_in_line += len(text)
            elif op == op_to_highlight:
                start_pos = block.position() + current_pos_in_line
                end_pos = start_pos + len(text)
                cursor.setPosition(start_pos)
                cursor.setPosition(end_pos, QTextCursor.MoveMode.KeepAnchor)
                cursor.mergeCharFormat(word_highlight_fmt)
                current_pos_in_line += len(text)
