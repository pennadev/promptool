from typing import Optional
import diff_match_patch as dmp_module
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QColor, QTextCharFormat, QTextCursor, QTextBlockFormat
from PySide6.QtWidgets import QWidget, QTextEdit, QHBoxLayout, QSplitter

from ui.syntax_highlighter import get_highlighter_for_filename


class DiffView(QWidget):
    """A widget to display a side-by-side diff of two texts with syntax highlighting."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.dmp = dmp_module.diff_match_patch()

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
        self._synchronize_scroll(self.old_text_edit, self.new_text_edit)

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

    def _synchronize_scroll(self, left: QTextEdit, right: QTextEdit):
        left_v_bar = left.verticalScrollBar()
        right_v_bar = right.verticalScrollBar()
        left_h_bar = left.horizontalScrollBar()
        right_h_bar = right.horizontalScrollBar()

        try:
            left_v_bar.valueChanged.disconnect()
            right_v_bar.valueChanged.disconnect()
            left_h_bar.valueChanged.disconnect()
            right_h_bar.valueChanged.disconnect()
        except (TypeError, RuntimeError):
            pass

        left_v_bar.valueChanged.connect(right_v_bar.setValue)
        right_v_bar.valueChanged.connect(left_v_bar.setValue)
        left_h_bar.valueChanged.connect(right_h_bar.setValue)
        right_h_bar.valueChanged.connect(left_h_bar.setValue)

    def set_content(
        self,
        old_content: str | None,
        new_content: str | None,
        file_path: Optional[str] = None,
    ):
        """Calculates and displays the diff with alignment and syntax highlighting."""
        old_content = old_content or ""
        new_content = new_content or ""

        self.old_text_edit.clear()
        self.new_text_edit.clear()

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

        aligned_lines = self._get_aligned_lines(old_content, new_content)

        old_cursor = self.old_text_edit.textCursor()
        new_cursor = self.new_text_edit.textCursor()

        delete_format = self._create_line_block_format(self.diff_delete_bg)
        insert_format = self._create_line_block_format(self.diff_insert_bg)

        for old_line, new_line in aligned_lines:
            if old_line is None:  # Insertion
                assert new_line is not None
                self._insert_formatted_line(new_cursor, new_line, insert_format)
                old_cursor.insertBlock()  # Blank line for alignment
            elif new_line is None:  # Deletion
                assert old_line is not None
                self._insert_formatted_line(old_cursor, old_line, delete_format)
                new_cursor.insertBlock()  # Blank line
            else:  # Equal or Modified
                self._handle_modified_or_equal_line(
                    old_cursor, new_cursor, old_line, new_line
                )

        self._ensure_final_newline(self.old_text_edit.textCursor())
        self._ensure_final_newline(self.new_text_edit.textCursor())

        self.old_text_edit.moveCursor(QTextCursor.MoveOperation.Start)
        self.new_text_edit.moveCursor(QTextCursor.MoveOperation.Start)

    def _get_aligned_lines(
        self, text1: str, text2: str
    ) -> list[tuple[str | None, str | None]]:
        """Uses diff-match-patch to create a list of aligned line pairs."""
        lines1_raw, lines2_raw, line_array = self.dmp.diff_linesToChars(text1, text2)
        diffs = self.dmp.diff_main(lines1_raw, lines2_raw, False)
        self.dmp.diff_charsToLines(diffs, line_array)

        aligned = []
        lines1 = text1.splitlines(True)
        lines2 = text2.splitlines(True)
        i, j = 0, 0

        for op, data in diffs:
            chunk_lines = data.splitlines(True)
            if op == self.dmp.DIFF_INSERT:
                for _ in chunk_lines:
                    if j < len(lines2):
                        aligned.append((None, lines2[j]))
                        j += 1
            elif op == self.dmp.DIFF_DELETE:
                for _ in chunk_lines:
                    if i < len(lines1):
                        aligned.append((lines1[i], None))
                        i += 1
            elif op == self.dmp.DIFF_EQUAL:
                for _ in chunk_lines:
                    if i < len(lines1) and j < len(lines2):
                        aligned.append((lines1[i], lines2[j]))
                        i += 1
                        j += 1
        return aligned

    def _handle_modified_or_equal_line(
        self, old_cursor: QTextCursor, new_cursor: QTextCursor, old_line: str, new_line: str
    ):
        """Compares two lines and applies intra-line diffing if they are not identical."""
        line_diffs = self.dmp.diff_main(old_line, new_line)
        self.dmp.diff_cleanupSemantic(line_diffs)
        has_diff = any(op != self.dmp.DIFF_EQUAL for op, _ in line_diffs)

        old_cursor.insertBlock()
        new_cursor.insertBlock()

        if has_diff:
            old_block_format = self._create_line_block_format(self.diff_delete_bg)
            new_block_format = self._create_line_block_format(self.diff_insert_bg)
            old_cursor.setBlockFormat(old_block_format)
            new_cursor.setBlockFormat(new_block_format)

            self._insert_intra_line_diff(
                old_cursor, line_diffs, self.dmp.DIFF_DELETE, self.diff_delete_word_bg
            )
            self._insert_intra_line_diff(
                new_cursor, line_diffs, self.dmp.DIFF_INSERT, self.diff_insert_word_bg
            )
        else:
            old_cursor.insertText(old_line.rstrip("\r\n"))
            new_cursor.insertText(new_line.rstrip("\r\n"))

    def _insert_intra_line_diff(
        self, cursor, diffs, op_to_highlight, word_bg_color
    ):
        """Inserts text with character-level highlighting for a single line."""
        word_highlight_format = QTextCharFormat()
        word_highlight_format.setBackground(word_bg_color)

        for op, text in diffs:
            text = text.rstrip("\r\n")
            if not text:
                continue

            if op == self.dmp.DIFF_EQUAL:
                cursor.insertText(text)
            elif op == op_to_highlight:
                cursor.insertText(text, word_highlight_format)

    def _create_line_block_format(self, color):
        """Creates a QTextBlockFormat for highlighting a line's background."""
        line_format = QTextBlockFormat()
        line_format.setBackground(color)
        return line_format

    def _insert_formatted_line(
        self, cursor: QTextCursor, text: str, block_format: QTextBlockFormat
    ):
        """Inserts a line of text and applies a block format to it."""
        cursor.insertBlock(block_format)
        text_to_insert = text.rstrip("\r\n")
        if text_to_insert:
            cursor.insertText(text_to_insert)

    def _ensure_final_newline(self, cursor: QTextCursor):
        """Removes the extra blank line that insertBlock often adds at the end of the document."""
        cursor.movePosition(QTextCursor.MoveOperation.End)
        if not cursor.block().text() and cursor.blockNumber() > 0:
            cursor.deletePreviousChar()
