from typing import Optional
import diff_match_patch as dmp_module
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QColor, QTextCharFormat, QTextCursor, QTextBlockFormat, QPalette
from PySide6.QtWidgets import QWidget, QTextEdit, QHBoxLayout, QSplitter, QScrollBar

from ui.syntax_highlighter import get_highlighter_for_filename


class _ScrollManager:
    """Helper class to synchronize two scrollbars."""

    def __init__(self, bar1: QScrollBar, bar2: QScrollBar):
        self._bar1 = bar1
        self._bar2 = bar2
        self._syncing = False
        self.enabled = True

        self._bar1.valueChanged.connect(self._sync_bar2)
        self._bar2.valueChanged.connect(self._sync_bar1)

    def _sync_bar2(self, value: int):
        if not self._syncing and self.enabled:
            self._syncing = True
            self._bar2.setValue(value)
            self._syncing = False

    def _sync_bar1(self, value: int):
        if not self._syncing and self.enabled:
            self._syncing = True
            self._bar1.setValue(value)
            self._syncing = False

    def set_enabled(self, enabled: bool):
        self.enabled = enabled


class DiffView(QWidget):
    """
    A widget to display a side-by-side diff of two texts with syntax highlighting.

    Accessibility:
    - Provides optional colorblind-friendly palette via set_colorblind_friendly(True).
    - Ensures focus visibility by enabling frame focus policy on text edits.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.dmp = dmp_module.diff_match_patch()

        # Configuration
        font = QFont("monospace")
        font.setPointSize(10)

        # Theme (matches ui/theme.qss tokens with sensible fallbacks)
        # Default: red/green; can be toggled to blue/orange for colorblind-friendly mode.
        self._colorblind_friendly = False
        self._apply_palette_colors()

        # Widgets
        self.old_text_edit = self._create_text_edit(font)
        self.new_text_edit = self._create_text_edit(font)
        self.highlighter_old = None
        self.highlighter_new = None

        # Improve focus navigation and clarity
        self.old_text_edit.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.new_text_edit.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        # Scroll manager
        self.v_scroll_manager = _ScrollManager(
            self.old_text_edit.verticalScrollBar(),
            self.new_text_edit.verticalScrollBar(),
        )
        self.h_scroll_manager = _ScrollManager(
            self.old_text_edit.horizontalScrollBar(),
            self.new_text_edit.horizontalScrollBar(),
        )

        # Layout
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self.old_text_edit)
        splitter.addWidget(self.new_text_edit)
        splitter.setChildrenCollapsible(False)
        splitter.setSizes([1, 1])

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(splitter)

    def _apply_palette_colors(self):
        """
        Sets diff colors from palette according to accessibility mode.
        Default (red/green), Colorblind-friendly (orange/blue).
        """
        if not self._colorblind_friendly:
            # Dark theme-aligned reds/greens (more contrast, deeper tones)
            self.diff_delete_bg = QColor("#3A2022")       # line bg for deletions
            self.diff_insert_bg = QColor("#1E3A2E")       # line bg for insertions
            self.diff_delete_word_bg = QColor("#6A2A2C")  # intra-line deletion
            self.diff_insert_word_bg = QColor("#235E3F")  # intra-line insertion
        else:
            # Colorblind-friendly scheme: orange/blue
            self.diff_delete_bg = QColor("#4A2F17")       # dark orange-brown
            self.diff_insert_bg = QColor("#1B314D")       # deep navy
            self.diff_delete_word_bg = QColor("#7A4926")  # brighter orange
            self.diff_insert_word_bg = QColor("#284F7A")  # brighter blue

    def set_colorblind_friendly(self, enabled: bool):
        """
        Public API to switch the diff palette to a colorblind-friendly mode.
        Call before set_content() for best effect.
        """
        self._colorblind_friendly = bool(enabled)
        self._apply_palette_colors()
        # Re-render current content to reflect new palette (if any text exists)
        self.set_content(
            self.old_text_edit.toPlainText(), self.new_text_edit.toPlainText()
        )

    def _create_text_edit(self, font: QFont) -> QTextEdit:
        text_edit = QTextEdit()
        text_edit.setReadOnly(True)
        text_edit.setFont(font)
        text_edit.setLineWrapMode(QTextEdit.LineWrapMode.NoWrap)
        text_edit.setStyleSheet("padding: 2px;")
        # Ensure strong focus visibility (QSS provides the visual focus ring)
        text_edit.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        return text_edit

    def set_content(
        self,
        old_content: str | None,
        new_content: str | None,
        file_path: Optional[str] = None,
    ):
        """Calculates and displays the diff with alignment and syntax highlighting."""
        old_content = old_content or ""
        new_content = new_content or ""

        # Disable scroll sync during update to prevent weird jumps
        self.v_scroll_manager.set_enabled(False)
        self.h_scroll_manager.set_enabled(False)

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

        self._ensure_final_newline(self.old_text_edit)
        self._ensure_final_newline(self.new_text_edit)

        self.old_text_edit.moveCursor(QTextCursor.MoveOperation.Start)
        self.new_text_edit.moveCursor(QTextCursor.MoveOperation.Start)

        # Re-enable scroll sync
        self.v_scroll_manager.set_enabled(True)
        self.h_scroll_manager.set_enabled(True)

    def _get_aligned_lines(
        self, text1: str, text2: str
    ) -> list[tuple[str | None, str | None]]:
        """Uses diff-match-patch to create a list of aligned line pairs."""
        lines1_raw, lines2_raw, line_array = self.dmp.diff_linesToChars(text1, text2)
        diffs = self.dmp.diff_main(lines1_raw, lines2_raw, False)
        self.dmp.diff_cleanupSemantic(diffs)
        self.dmp.diff_charsToLines(diffs, line_array)

        aligned = []
        i = 0
        while i < len(diffs):
            op1, data1 = diffs[i]

            # Check for a modification (delete followed by insert)
            if (
                op1 == self.dmp.DIFF_DELETE
                and i + 1 < len(diffs)
                and diffs[i + 1][0] == self.dmp.DIFF_INSERT
            ):
                _, data2 = diffs[i + 1]
                del_lines = data1.splitlines(True)
                ins_lines = data2.splitlines(True)
                for k in range(max(len(del_lines), len(ins_lines))):
                    old_line = del_lines[k] if k < len(del_lines) else None
                    new_line = ins_lines[k] if k < len(ins_lines) else None
                    aligned.append((old_line, new_line))
                i += 2
            else:
                chunk_lines = data1.splitlines(True)
                for line in chunk_lines:
                    if op1 == self.dmp.DIFF_EQUAL:
                        aligned.append((line, line))
                    elif op1 == self.dmp.DIFF_INSERT:
                        aligned.append((None, line))
                    elif op1 == self.dmp.DIFF_DELETE:
                        aligned.append((line, None))
                i += 1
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

    def _ensure_final_newline(self, text_edit: QTextEdit):
        """Removes the extra blank line that insertBlock often adds at the end of the document."""
        cursor = text_edit.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        block = cursor.block()
        if not block.text() and block.length() == 1 and block.blockNumber() > 0:
            cursor.deletePreviousChar()
